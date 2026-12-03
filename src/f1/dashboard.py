"""Dashboard executivo (Dash + Plotly) sobre os Parquet gerados pelo pipeline.

Uso: `poetry run python -m f1.dashboard` e abra http://127.0.0.1:8050 no navegador.
"""

import argparse
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import plotly.graph_objects as go
import polars as pl
from dash import Dash, Input, Output, State, dcc, html

from f1.config.settings import get_settings

logger = logging.getLogger(__name__)

# --- Paleta (instância de referência da skill de dataviz, modo claro) -----------------
SERIES = [
    "#257de0",  # azul
    "#f47230",  # laranja
    "#00b894",  # aqua
    "#f2a600",  # amarelo
    "#ee7fac",  # magenta
    "#008a17",  # verde
    "#6a4ce2",  # violeta
    "#ec4647",  # vermelho
]
"""Cores categóricas em ordem fixa; nunca recicladas (máximo de 8 pilotos)."""

SURFACE = "#ffffff"
PAGE = "#f9f9f9"
INK = "#191919"
INK_2 = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
BORDER = "rgba(11,11,11,0.10)"
FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'

COMPOUND_COLORS = {
    "SOFT": "#ec4647",
    "MEDIUM": "#f2a600",
    "HARD": "#8a8a8a",
    "INTERMEDIATE": "#008a17",
    "WET": "#257de0",
}
"""Cores dos compostos, seguindo a convenção da F1 (macio vermelho, médio amarelo)."""
COMPOUND_ORDER = ["SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET", "UNKNOWN"]

MAX_DRIVERS = len(SERIES)
DEFAULT_DRIVERS = 3
SLOW_LAP_FACTOR = 1.07
"""Voltas acima de 107% da melhor (safety car, resfriamento) ficam fora do gráfico."""
TABLES = ["meetings", "sessions", "drivers", "laps", "pit", "stints", "session_result"]
ALL_YEARS = "all"
"""Valor da opção "Todos os anos" no filtro de ano."""


# --- Dados ----------------------------------------------------------------------------
@dataclass(frozen=True)
class F1Data:
    """Tabelas carregadas dos Parquet, uma por endpoint."""

    meetings: pl.DataFrame
    sessions: pl.DataFrame
    drivers: pl.DataFrame
    laps: pl.DataFrame
    pit: pl.DataFrame
    stints: pl.DataFrame
    session_result: pl.DataFrame


def _partition_year(path: Path) -> int | None:
    """Ano da partição `year=<ano>` no caminho do arquivo, se houver."""
    for part in path.parts:
        name, sep, value = part.partition("=")
        if sep and name == "year" and value.isdigit():
            return int(value)
    return None


def _read_file(path: Path) -> pl.DataFrame:
    """Lê um Parquet e garante a coluna `year`, vinda da partição se faltar no arquivo."""
    df = pl.read_parquet(path, hive_partitioning=False)
    if "year" not in df.columns:
        df = df.with_columns(pl.lit(_partition_year(path), dtype=pl.Int64).alias("year"))
    return df.with_columns(pl.col("year").cast(pl.Int64))


def _read_endpoint(data_dir: Path, endpoint: str) -> pl.DataFrame:
    """Lê os Parquet de todos os anos de um endpoint (`<endpoint>/year=<ano>/*.parquet`).

    Args:
        data_dir: Diretório raiz dos dados.
        endpoint: Nome do endpoint (subpasta de `data_dir`).

    Returns:
        DataFrame com todas as partições e a coluna `year`, ou vazio se não houver arquivos.
    """
    files = sorted((data_dir / endpoint).rglob("*.parquet"))
    if not files:
        return pl.DataFrame()
    return pl.concat([_read_file(f) for f in files], how="diagonal_relaxed")


def available_years(data: F1Data) -> list[int]:
    """Anos presentes nos dados carregados, do mais recente ao mais antigo."""
    if data.meetings.is_empty():
        return []
    return sorted(data.meetings["year"].drop_nulls().unique().to_list(), reverse=True)


def meeting_options(data: F1Data, year: int | str | None) -> list[dict[str, Any]]:
    """Eventos do ano escolhido (ou de todos), do mais recente ao mais antigo.

    Args:
        data: Tabelas carregadas.
        year: Ano escolhido, ou `ALL_YEARS`/None para todos.

    Returns:
        Opções do dropdown de eventos.
    """
    meetings = data.meetings
    if year not in (None, ALL_YEARS):
        meetings = meetings.filter(pl.col("year") == int(year))
    return [
        {"label": f"{m['meeting_name']} {m['year']}", "value": m["meeting_key"]}
        for m in meetings.sort("date_start", descending=True).iter_rows(named=True)
    ]


def load_data(data_dir: Path) -> F1Data:
    """Carrega os endpoints usados pelo dashboard.

    Args:
        data_dir: Diretório raiz dos dados gerados pelo pipeline.

    Returns:
        As tabelas de cada endpoint.
    """
    frames = {name: _read_endpoint(data_dir, name) for name in TABLES}
    logger.info(
        "Dados carregados: %s",
        ", ".join(f"{k}={v.height}" for k, v in frames.items()),
        extra={"path": data_dir},
    )
    return F1Data(**frames)


def _for_session(df: pl.DataFrame, session_key: int | None) -> pl.DataFrame:
    """Filtra uma tabela pela sessão, tolerando tabelas vazias."""
    if session_key is None or df.is_empty():
        return df.clear()
    return df.filter(pl.col("session_key") == session_key)


def session_drivers(data: F1Data, session_key: int | None) -> pl.DataFrame:
    """Pilotos da sessão com a melhor posição no resultado, ordenados por ela.

    Args:
        data: Tabelas carregadas.
        session_key: Sessão escolhida.

    Returns:
        Colunas `driver_number`, `name_acronym`, `full_name`, `team_name`, `position`.
    """
    drivers = _for_session(data.drivers, session_key)
    if drivers.is_empty():
        return pl.DataFrame(
            schema={
                "driver_number": pl.Int64,
                "name_acronym": pl.String,
                "full_name": pl.String,
                "team_name": pl.String,
                "position": pl.Int64,
            }
        )
    result = _for_session(data.session_result, session_key)
    positions = (
        result.group_by("driver_number").agg(pl.col("position").min())
        if not result.is_empty()
        else pl.DataFrame(schema={"driver_number": pl.Int64, "position": pl.Int64})
    )
    return (
        drivers.select("driver_number", "name_acronym", "full_name", "team_name")
        .unique("driver_number")
        .join(positions, on="driver_number", how="left")
        .sort(["position", "driver_number"], nulls_last=True)
    )


def _acronyms(data: F1Data, session_key: int | None) -> dict[int, str]:
    """Mapa `driver_number` → sigla do piloto na sessão."""
    return dict(
        session_drivers(data, session_key).select("driver_number", "name_acronym").iter_rows()
    )


# --- Formatação -----------------------------------------------------------------------
def fmt_laptime(seconds: float | None) -> str:
    """Formata segundos como `m:ss.sss` (ou `h:mm:ss.sss` acima de uma hora).

    Args:
        seconds: Duração em segundos.

    Returns:
        Texto formatado, ou `—` quando não há valor.
    """
    if seconds is None:
        return "—"
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{int(hours)}:{int(minutes):02d}:{secs:06.3f}"
    return f"{int(minutes)}:{secs:06.3f}"


def assign_slots(selected: list[int], previous: dict[str, int] | None) -> dict[str, int]:
    """Atribui a cada piloto um slot de cor estável.

    Pilotos que continuam selecionados mantêm o slot; novos recebem o menor livre.
    Assim, a cor segue o piloto e não a sua ordem na seleção.

    Args:
        selected: Números dos pilotos selecionados.
        previous: Atribuição anterior (chaves em texto, como guardado no `dcc.Store`).

    Returns:
        Mapa `driver_number` (texto) → índice em `SERIES`.
    """
    previous = previous or {}
    keep = {str(d): previous[str(d)] for d in selected if str(d) in previous}
    free = [i for i in range(MAX_DRIVERS) if i not in keep.values()]
    for driver in selected:
        if str(driver) not in keep and free:
            keep[str(driver)] = free.pop(0)
    return keep


# --- Figuras --------------------------------------------------------------------------
def _base_layout(fig: go.Figure, *, legend: bool = True) -> go.Figure:
    """Estilo comum: superfície branca, grade discreta, margens curtas, altura do cartão."""
    fig.update_layout(
        autosize=True,
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font={"family": FONT, "color": INK_2, "size": 12},
        margin={"l": 48, "r": 16, "t": 8, "b": 36},
        showlegend=legend,
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.0, "x": 0, "title": None},
        hoverlabel={
            "bgcolor": SURFACE,
            "bordercolor": AXIS,
            "font": {"color": INK, "family": FONT},
        },
    )
    axis = {"gridcolor": GRID, "linecolor": AXIS, "zeroline": False, "ticks": ""}
    fig.update_xaxes(**axis)
    fig.update_yaxes(**axis)
    return fig


def _empty(message: str) -> go.Figure:
    """Figura vazia com uma mensagem curta centralizada."""
    fig = go.Figure()
    fig.add_annotation(text=message, showarrow=False, font={"color": INK_2, "size": 13})
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _base_layout(fig, legend=False)


def lap_time_figure(
    data: F1Data, session_key: int | None, drivers: list[int], slots: dict[str, int]
) -> go.Figure:
    """Ritmo: tempo de volta por volta, uma linha por piloto selecionado.

    Voltas de saída do box e acima de 107% da melhor volta ficam de fora e viram
    lacunas na linha, não ligações enganosas.
    """
    laps = _for_session(data.laps, session_key).filter(
        pl.col("lap_duration").is_not_null() & ~pl.col("is_pit_out_lap").fill_null(False)
    )
    if laps.is_empty() or not drivers:
        return _empty("Sem voltas")
    laps = laps.filter(pl.col("lap_duration") <= laps["lap_duration"].min() * SLOW_LAP_FACTOR)

    names = _acronyms(data, session_key)
    x = list(range(1, int(laps["lap_number"].max() or 1) + 1))
    fig = go.Figure()
    for driver in drivers:
        d = laps.filter(pl.col("driver_number") == driver).sort("lap_number")
        if d.is_empty():
            continue
        by_lap = dict(zip(d["lap_number"].to_list(), d["lap_duration"].to_list(), strict=True))
        y = [by_lap.get(lap) for lap in x]
        color = SERIES[slots.get(str(driver), 0)]
        name = names.get(driver, str(driver))
        fig.add_trace(
            go.Scatter(
                x=x,
                y=y,
                name=name,
                mode="lines+markers" if d.height < 25 else "lines",
                line={"color": color, "width": 2},
                marker={"size": 8, "color": color, "line": {"color": SURFACE, "width": 2}},
                connectgaps=False,
                customdata=[fmt_laptime(v) for v in y],
                hovertemplate=f"{name} %{{customdata}}<extra></extra>",
            )
        )

    fig = _base_layout(fig)
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(title="Volta", showspikes=True, spikecolor=AXIS, spikethickness=1)
    fig.update_yaxes(title="Segundos")
    return fig


def tyre_figure(data: F1Data, session_key: int | None) -> go.Figure:
    """Pneus: uma barra por stint, pilotos na ordem do resultado."""
    stints = _for_session(data.stints, session_key).filter(
        pl.col("lap_start").is_not_null() & pl.col("lap_end").is_not_null()
    )
    if stints.is_empty():
        return _empty("Sem stints")

    order = session_drivers(data, session_key)
    names = _acronyms(data, session_key)
    y_order = [names.get(d, str(d)) for d in order["driver_number"].to_list()]
    stints = stints.join(
        order.select("driver_number", pl.col("name_acronym").alias("name")),
        on="driver_number",
        how="left",
    ).with_columns(
        pl.col("compound").fill_null("UNKNOWN").str.to_uppercase(),
        pl.col("name").fill_null(pl.col("driver_number").cast(pl.String)),
        (pl.col("lap_end") - pl.col("lap_start") + 1).alias("laps"),
    )

    fig = go.Figure()
    for compound in COMPOUND_ORDER:
        c = stints.filter(pl.col("compound") == compound)
        if c.is_empty():
            continue
        label = compound.capitalize()
        fig.add_trace(
            go.Bar(
                y=c["name"].to_list(),
                x=c["laps"].to_list(),
                base=(c["lap_start"] - 1).to_list(),
                orientation="h",
                name=label,
                marker={
                    "color": COMPOUND_COLORS.get(compound, AXIS),
                    "line": {"color": SURFACE, "width": 2},
                    "cornerradius": 4,
                },
                customdata=list(zip(c["lap_start"].to_list(), c["lap_end"].to_list(), strict=True)),
                hovertemplate=(
                    f"%{{y}} · {label}<br>Voltas %{{customdata[0]}}–%{{customdata[1]}}"
                    "<extra></extra>"
                ),
            )
        )
    fig = _base_layout(fig)
    fig.update_layout(barmode="overlay", bargap=0.3)
    fig.update_xaxes(title="Volta", rangemode="tozero")
    fig.update_yaxes(
        categoryorder="array",
        categoryarray=y_order,
        autorange="reversed",
        showgrid=False,
        tickfont={"color": INK, "size": 11},
    )
    return fig


# --- KPIs -----------------------------------------------------------------------------
def _tile(label: str, value: str, detail: str) -> html.Div:
    """Cartão de KPI: rótulo, valor em destaque e uma linha de contexto."""
    return html.Div(
        [
            html.Div(label, style={"color": INK_2, "fontSize": "12px"}),
            html.Div(
                value,
                style={"color": INK, "fontSize": "24px", "fontWeight": 600, "lineHeight": 1.3},
            ),
            html.Div(detail, style={"color": INK_2, "fontSize": "12px"}),
        ],
        style={**CARD, "padding": "12px 16px"},
    )


def kpi_tiles(data: F1Data, session_key: int | None) -> list[html.Div]:
    """Três KPIs da sessão: líder, volta mais rápida e pit stops."""
    session = _for_session(data.sessions, session_key)
    session_type = session["session_type"][0] if not session.is_empty() else ""
    drivers = session_drivers(data, session_key)
    names = dict(drivers.select("driver_number", "name_acronym").iter_rows())

    leader_label = {"Race": "Vencedor", "Qualifying": "Pole"}.get(session_type, "Líder")
    leader = drivers.filter(pl.col("position") == 1)
    if leader.is_empty():
        leader_tile = _tile(leader_label, "—", "sem resultado")
    else:
        row = leader.row(0, named=True)
        leader_tile = _tile(leader_label, row["name_acronym"], row["team_name"] or "")

    laps = _for_session(data.laps, session_key).filter(pl.col("lap_duration").is_not_null())
    if laps.is_empty():
        fastest_tile = _tile("Volta mais rápida", "—", "sem voltas")
    else:
        best = laps.sort("lap_duration").row(0, named=True)
        fastest_tile = _tile(
            "Volta mais rápida",
            fmt_laptime(best["lap_duration"]),
            f"{names.get(best['driver_number'], '?')} · volta {best['lap_number']}",
        )

    pit = _for_session(data.pit, session_key)
    pit_tile = _tile(
        "Pit stops",
        str(pit.height),
        f"{pit['driver_number'].n_unique()} pilotos" if not pit.is_empty() else "nenhuma parada",
    )
    return [leader_tile, fastest_tile, pit_tile]


# --- Layout ---------------------------------------------------------------------------
CARD = {
    "background": SURFACE,
    "border": f"1px solid {BORDER}",
    "borderRadius": "10px",
    "boxSizing": "border-box",
}
GRAPH_CONFIG = {"displayModeBar": False, "responsive": True}


def _chart_card(title: str, graph_id: str) -> html.Div:
    """Cartão com título curto e um gráfico que ocupa o espaço restante."""
    return html.Div(
        [
            html.Div(title, style={"fontSize": "14px", "fontWeight": 600, "color": INK}),
            dcc.Graph(id=graph_id, config=GRAPH_CONFIG, style={"flex": "1 1 auto", "minHeight": 0}),
        ],
        style={
            **CARD,
            "padding": "12px 16px",
            "display": "flex",
            "flexDirection": "column",
            "minHeight": 0,
        },
    )


def _filter(control: Any, width: str) -> html.Div:  # noqa: ANN401
    """Filtro sem rótulo, com largura fixa (o placeholder diz o que é)."""
    return html.Div(control, style={"width": width, "fontSize": "13px"})


def build_layout(data: F1Data) -> html.Div:
    """Monta a tela única: barra com filtros, 3 KPIs e 2 gráficos lado a lado."""
    year_options = [{"label": "Todos os anos", "value": ALL_YEARS}] + [
        {"label": str(y), "value": y} for y in available_years(data)
    ]
    top_bar = html.Div(
        [
            html.H1("Fórmula 1", style={"margin": 0, "fontSize": "20px", "color": INK}),
            html.Div(
                [
                    _filter(
                        dcc.Dropdown(
                            id="year",
                            options=year_options,
                            value=ALL_YEARS,
                            clearable=False,
                            placeholder="Ano",
                        ),
                        "140px",
                    ),
                    _filter(
                        dcc.Dropdown(id="meeting", clearable=False, placeholder="Evento"),
                        "240px",
                    ),
                    _filter(
                        dcc.Dropdown(id="session", clearable=False, placeholder="Sessão"),
                        "160px",
                    ),
                    _filter(
                        dcc.Dropdown(id="drivers", multi=True, placeholder="Pilotos"),
                        "340px",
                    ),
                ],
                style={"display": "flex", "gap": "8px"},
            ),
        ],
        style={
            "display": "flex",
            "justifyContent": "space-between",
            "alignItems": "center",
            "gap": "16px",
            "flexWrap": "wrap",
        },
    )
    kpis = html.Div(
        id="kpis",
        style={"display": "grid", "gridTemplateColumns": "repeat(3, 1fr)", "gap": "12px"},
    )
    charts = html.Div(
        [_chart_card("Ritmo por volta", "laps-chart"), _chart_card("Pneus", "tyre-chart")],
        style={
            "display": "grid",
            "gridTemplateColumns": "3fr 2fr",
            "gap": "12px",
            "flex": "1 1 auto",
            "minHeight": "360px",
        },
    )
    return html.Div(
        [top_bar, kpis, charts, dcc.Store(id="slots", data={})],
        style={
            "fontFamily": FONT,
            "background": PAGE,
            "height": "100vh",
            "padding": "16px 24px",
            "boxSizing": "border-box",
            "display": "flex",
            "flexDirection": "column",
            "gap": "12px",
            "overflow": "hidden",
        },
    )


# --- App ------------------------------------------------------------------------------
def create_app(data_dir: Path | None = None) -> Dash:
    """Cria o app Dash com os dados de `data_dir`.

    Args:
        data_dir: Diretório dos Parquet. Padrão: `F1_DATA_DIR` das configurações.

    Returns:
        App pronto para `run()`.
    """
    data_dir = data_dir or get_settings().f1_data_dir
    data = load_data(data_dir)
    app = Dash(__name__, title="F1 · Dashboard")
    app.index_string = app.index_string.replace("<body>", '<body style="margin:0">')

    if data.meetings.is_empty() or data.sessions.is_empty():
        app.layout = html.Div(
            f"Nenhum dado em {data_dir.resolve()}. Rode antes: poetry run python -m f1",
            style={"fontFamily": FONT, "padding": "32px", "color": INK},
        )
        return app

    app.layout = build_layout(data)

    @app.callback(
        Output("meeting", "options"),
        Output("meeting", "value"),
        Input("year", "value"),
        State("meeting", "value"),
    )
    def update_meetings(
        year: int | str | None, current: int | None
    ) -> tuple[list[dict[str, Any]], int | None]:
        options = meeting_options(data, year)
        keys = [o["value"] for o in options]
        # Mantém o evento escolhido se ele ainda pertence ao ano; senão, o mais recente.
        return options, current if current in keys else (keys[0] if keys else None)

    @app.callback(
        Output("session", "options"),
        Output("session", "value"),
        Input("meeting", "value"),
    )
    def update_sessions(meeting_key: int) -> tuple[list[dict], int | None]:
        sessions = data.sessions.filter(pl.col("meeting_key") == meeting_key).sort("date_start")
        if sessions.is_empty():
            return [], None
        options = [
            {"label": s["session_name"], "value": s["session_key"]}
            for s in sessions.iter_rows(named=True)
        ]
        races = sessions.filter(pl.col("session_type") == "Race")
        return options, (races if not races.is_empty() else sessions)["session_key"][-1]

    @app.callback(
        Output("drivers", "options"),
        Output("drivers", "value"),
        Input("session", "value"),
    )
    def update_drivers(session_key: int | None) -> tuple[list[dict], list[int]]:
        drivers = session_drivers(data, session_key)
        options = [
            {"label": f"{d['name_acronym']} · {d['team_name']}", "value": d["driver_number"]}
            for d in drivers.iter_rows(named=True)
        ]
        return options, drivers["driver_number"].head(DEFAULT_DRIVERS).to_list()

    @app.callback(
        Output("slots", "data"),
        Input("drivers", "value"),
        State("slots", "data"),
    )
    def update_slots(selected: list[int] | None, previous: dict[str, int]) -> dict[str, int]:
        return assign_slots((selected or [])[:MAX_DRIVERS], previous)

    @app.callback(
        Output("kpis", "children"),
        Output("tyre-chart", "figure"),
        Input("session", "value"),
    )
    def update_session_views(session_key: int | None) -> tuple[list[html.Div], go.Figure]:
        return kpi_tiles(data, session_key), tyre_figure(data, session_key)

    @app.callback(
        Output("laps-chart", "figure"),
        Input("session", "value"),
        Input("slots", "data"),
        State("drivers", "value"),
    )
    def update_laps(
        session_key: int | None, slots: dict[str, int], drivers: list[int] | None
    ) -> go.Figure:
        # Só os pilotos com slot (no máximo 8) entram no gráfico.
        drivers = [d for d in (drivers or []) if str(d) in (slots or {})]
        return lap_time_figure(data, session_key, drivers, slots or {})

    return app


def main(argv: list[str] | None = None) -> None:
    """Sobe o servidor do dashboard.

    Args:
        argv: Argumentos de linha de comando (padrão: `sys.argv`).
    """
    parser = argparse.ArgumentParser(prog="python -m f1.dashboard")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8050)
    parser.add_argument("--data-dir", type=Path, default=None)
    parser.add_argument("--debug", action="store_true", help="Recarrega ao editar o código.")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s"
    )
    app = create_app(args.data_dir)
    logger.info("Dashboard em http://%s:%s", args.host, args.port)
    app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == "__main__":
    main()
