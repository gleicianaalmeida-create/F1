"""Consultas do app: o DuckDB lê os Parquet do projeto e devolve DataFrames Polars.

As funções `fetch_*` são consultas simples, testáveis sem o Streamlit em execução; as
`load_*` são as mesmas consultas com cache, usadas pelas páginas.
"""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import duckdb
import polars as pl
import streamlit as st

from f1.config.endpoints import ENDPOINTS
from f1.config.settings import get_settings
from f1.exceptions import LoadError
from f1.load.duckdb_catalog import open_catalog
from f1.transform.schemas import SCHEMAS
from f1.transform.standings import RESULT_SCHEMA, SPRINT

CACHE_TTL = "10m"
"""Tempo máximo até o app enxergar uma nova carga do pipeline."""
PREVIEW_ROWS = 200

_RESULTS_SQL = """
WITH result AS (
    -- Na classificação há uma linha por fase (Q1, Q2, Q3): vale a última com tempo.
    SELECT
        session_key,
        driver_number,
        min(position) AS position,
        arg_max(duration, coalesce(qualifying_phase, 0)) AS duration,
        arg_max(gap_to_leader, coalesce(qualifying_phase, 0)) AS gap_to_leader,
        max(laps_behind) AS laps_behind,
        max(number_of_laps) AS number_of_laps,
        bool_or(dnf) AS dnf,
        bool_or(dns) AS dns,
        bool_or(dsq) AS dsq
    FROM session_result
    WHERE year = $year
    GROUP BY session_key, driver_number
),
fastest AS (
    SELECT session_key, arg_min(driver_number, lap_duration) AS driver_number
    FROM laps
    WHERE year = $year AND lap_duration IS NOT NULL
    GROUP BY session_key
)
SELECT
    s.year,
    s.session_key,
    s.meeting_key,
    s.session_name,
    s.date_start::DATE AS session_date,
    coalesce(m.meeting_name, s.location) AS meeting_name,
    s.circuit_short_name AS circuit,
    r.driver_number,
    coalesce(d.full_name, d.name_acronym, '#' || r.driver_number) AS full_name,
    coalesce(d.name_acronym, '#' || r.driver_number) AS name_acronym,
    coalesce(d.team_name, 'Sem equipe') AS team_name,
    d.team_colour,
    r.position,
    r.duration,
    r.gap_to_leader,
    r.laps_behind,
    r.number_of_laps,
    r.dnf,
    r.dns,
    r.dsq,
    coalesce(f.driver_number = r.driver_number, false) AS has_fastest_lap
FROM sessions s
JOIN result r ON r.session_key = s.session_key
LEFT JOIN meetings m ON m.meeting_key = s.meeting_key
LEFT JOIN drivers d ON d.session_key = r.session_key AND d.driver_number = r.driver_number
LEFT JOIN fastest f ON f.session_key = r.session_key
WHERE s.year = $year
    AND s.session_name IN ('Race', 'Sprint', 'Qualifying')
    AND NOT coalesce(s.is_cancelled, false)
ORDER BY s.date_start, r.position NULLS LAST, r.number_of_laps DESC, r.driver_number
"""

_CALENDAR_SQL = """
SELECT session_name, count(*) AS sessions
FROM sessions
WHERE year = $year AND NOT coalesce(is_cancelled, false)
GROUP BY session_name
"""

_LAPS_SQL = """
SELECT driver_number, lap_number, lap_duration, coalesce(is_pit_out_lap, false) AS is_pit_out_lap
FROM laps
WHERE year = $year AND session_key = $session_key AND lap_duration IS NOT NULL
ORDER BY driver_number, lap_number
"""

_FASTEST_LAPS_SQL = """
SELECT
    s.meeting_key,
    s.circuit_short_name AS circuit,
    s.country_name AS country,
    row_number() OVER (
        PARTITION BY l.session_key ORDER BY l.lap_duration, l.lap_number, l.driver_number
    ) AS lap_rank,
    coalesce(d.full_name, d.name_acronym, '#' || l.driver_number) AS full_name,
    d.team_name,
    l.lap_number,
    l.lap_duration
FROM laps l
JOIN sessions s ON s.session_key = l.session_key
LEFT JOIN drivers d ON d.session_key = l.session_key AND d.driver_number = l.driver_number
WHERE l.year = $year
    AND s.year = $year
    AND s.session_name = $session_name
    AND NOT coalesce(s.is_cancelled, false)
    AND l.lap_duration IS NOT NULL
QUALIFY lap_rank <= $max_rank
ORDER BY s.date_start, lap_rank
"""

_STINTS_SQL = """
SELECT
    driver_number,
    stint_number,
    upper(coalesce(compound, 'UNKNOWN')) AS compound,
    lap_start,
    lap_end
FROM stints
WHERE year = $year AND session_key = $session_key
    AND lap_start IS NOT NULL AND lap_end >= lap_start
ORDER BY driver_number, stint_number
"""

_SUMMARY_SQL = """
SELECT
    (SELECT count(*) FROM pit WHERE year = $year AND session_key = $session_key) AS pit_stops,
    avg(track_temperature) AS track_temperature,
    bool_or(rainfall) AS rainfall
FROM weather
WHERE year = $year AND session_key = $session_key
"""

_GRID_SQL = """
SELECT g.driver_number, g.position AS grid
FROM starting_grid g
JOIN sessions s ON s.session_key = g.session_key
WHERE g.year = $year AND s.meeting_key = $meeting_key AND s.session_name IN $grid_sessions
"""


def _query(
    data_dir: Path, tables: tuple[str, ...], sql: str, params: dict[str, Any] | None = None
) -> pl.DataFrame:
    """Executa um SELECT sobre os Parquet; tabelas sem arquivos entram vazias.

    Args:
        data_dir: Diretório raiz dos dados.
        tables: Endpoints usados na consulta.
        sql: Consulta com parâmetros nomeados (`$nome`).
        params: Valores dos parâmetros.

    Returns:
        Resultado como DataFrame Polars.

    Raises:
        LoadError: Se o DuckDB não conseguir ler os arquivos.
    """
    with open_catalog(data_dir, tables) as con:
        try:
            published = {row[0] for row in con.execute("SHOW TABLES").fetchall()}
            for table in set(tables) - published:
                empty = pl.DataFrame(schema={**SCHEMAS[table], "year": pl.Int64()})
                con.register(table, empty.to_arrow())
            return con.sql(sql, params=params).pl()
        except duckdb.Error as exc:
            raise LoadError(f"Falha na consulta aos dados de {data_dir}") from exc


def fetch_years(data_dir: Path) -> list[int]:
    """Temporadas com resultados gravados, da mais recente à mais antiga."""
    folders = (data_dir / "session_result").glob("year=*")
    return sorted(
        (int(f.name.removeprefix("year=")) for f in folders if any(f.glob("*.parquet"))),
        reverse=True,
    )


def fetch_results(data_dir: Path, year: int) -> pl.DataFrame:
    """Resultados de corridas, sprints e classificações do ano, um por piloto e sessão."""
    tables = ("sessions", "meetings", "session_result", "drivers", "laps")
    return _query(data_dir, tables, _RESULTS_SQL, {"year": year}).cast(dict(RESULT_SCHEMA))


def fetch_calendar(data_dir: Path, year: int) -> dict[str, int]:
    """Número de sessões não canceladas no ano, por `session_name`."""
    return dict(_query(data_dir, ("sessions",), _CALENDAR_SQL, {"year": year}).iter_rows())


def fetch_laps(data_dir: Path, year: int, session_key: int) -> pl.DataFrame:
    """Voltas cronometradas de uma sessão."""
    return _query(data_dir, ("laps",), _LAPS_SQL, {"year": year, "session_key": session_key})


def fetch_fastest_laps(data_dir: Path, year: int, session_name: str, max_rank: int) -> pl.DataFrame:
    """As `max_rank` voltas mais rápidas de cada circuito, em um tipo de sessão."""
    params = {"year": year, "session_name": session_name, "max_rank": max_rank}
    return _query(data_dir, ("laps", "sessions", "drivers"), _FASTEST_LAPS_SQL, params)


def fetch_stints(data_dir: Path, year: int, session_key: int) -> pl.DataFrame:
    """Stints (composto e intervalo de voltas) de uma sessão."""
    return _query(data_dir, ("stints",), _STINTS_SQL, {"year": year, "session_key": session_key})


def fetch_summary(data_dir: Path, year: int, session_key: int) -> dict[str, Any]:
    """Passagens pelo box, temperatura média da pista e chuva em uma sessão."""
    params = {"year": year, "session_key": session_key}
    return _query(data_dir, ("pit", "weather"), _SUMMARY_SQL, params).row(0, named=True)


def fetch_grid(data_dir: Path, year: int, meeting_key: int, session_name: str) -> pl.DataFrame:
    """Grid de largada da corrida ou da sprint de um GP.

    A API associa o grid à sessão de classificação que o define, não à corrida.
    """
    # A classificação da sprint já se chamou "Sprint Shootout".
    sprint = ["Sprint Qualifying", "Sprint Shootout"]
    params = {
        "year": year,
        "meeting_key": meeting_key,
        "grid_sessions": sprint if session_name == SPRINT else ["Qualifying"],
    }
    return _query(data_dir, ("starting_grid", "sessions"), _GRID_SQL, params)


def fetch_inventory(data_dir: Path) -> pl.DataFrame:
    """Arquivos, tamanho, linhas e última gravação de cada partição `tabela/ano`.

    Args:
        data_dir: Diretório raiz dos dados.

    Returns:
        Colunas `table`, `year`, `files`, `size_bytes`, `updated_at` e `rows`.
    """
    schema = {
        "table": pl.String,
        "year": pl.Int64,
        "files": pl.Int64,
        "size_bytes": pl.Int64,
        "updated_at": pl.Datetime("us", "UTC"),
        "rows": pl.Int64,
    }
    records: list[dict[str, Any]] = []
    for table in ENDPOINTS:
        sql = f'SELECT year, count(*) FROM "{table}" GROUP BY year ORDER BY year'
        for year, rows in _query(data_dir, (table,), sql).iter_rows():
            stats = [f.stat() for f in (data_dir / table / f"year={year}").glob("*.parquet")]
            updated = max((s.st_mtime for s in stats), default=0)
            records.append(
                {
                    "table": table,
                    "year": year,
                    "files": len(stats),
                    "size_bytes": sum(s.st_size for s in stats),
                    "updated_at": datetime.fromtimestamp(updated, tz=UTC),
                    "rows": rows,
                }
            )
    return pl.DataFrame(records, schema=schema)


def fetch_preview(data_dir: Path, table: str, year: int, meeting_key: int | None) -> pl.DataFrame:
    """Primeiras linhas de uma tabela na temporada (e no GP, se houver).

    Raises:
        ValueError: Se a tabela não fizer parte do MVP.
    """
    if table not in ENDPOINTS:
        raise ValueError(f"Tabela desconhecida: {table!r}")
    sql = f'SELECT * FROM "{table}" WHERE year = $year'
    params = {"year": year}
    if meeting_key is not None:
        sql += " AND meeting_key = $meeting_key"
        params["meeting_key"] = meeting_key
    return _query(data_dir, (table,), f"{sql} LIMIT {PREVIEW_ROWS}", params)


# --- Versões com cache, usadas pelas páginas ------------------------------------------
def data_dir() -> Path:
    """Diretório dos dados configurado (`F1_DATA_DIR`), em caminho absoluto."""
    return get_settings().f1_data_dir.resolve()


load_years = st.cache_data(ttl=CACHE_TTL, show_spinner=False)(fetch_years)
load_results = st.cache_data(ttl=CACHE_TTL, show_spinner="Lendo resultados…")(fetch_results)
load_calendar = st.cache_data(ttl=CACHE_TTL, show_spinner=False)(fetch_calendar)
load_laps = st.cache_data(ttl=CACHE_TTL, max_entries=50, show_spinner="Lendo voltas…")(fetch_laps)
load_fastest_laps = st.cache_data(ttl=CACHE_TTL, max_entries=50, show_spinner="Lendo voltas…")(
    fetch_fastest_laps
)
load_stints = st.cache_data(ttl=CACHE_TTL, max_entries=50, show_spinner=False)(fetch_stints)
load_summary = st.cache_data(ttl=CACHE_TTL, max_entries=50, show_spinner=False)(fetch_summary)
load_grid = st.cache_data(ttl=CACHE_TTL, max_entries=50, show_spinner=False)(fetch_grid)
load_inventory = st.cache_data(ttl=CACHE_TTL, show_spinner="Lendo o data lake…")(fetch_inventory)
load_preview = st.cache_data(ttl=CACHE_TTL, max_entries=50, show_spinner=False)(fetch_preview)
