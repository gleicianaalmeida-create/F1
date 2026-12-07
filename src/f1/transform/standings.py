"""Pontos, classificação do campeonato e vencedores, calculados a partir dos resultados.

A OpenF1 não entrega pontos em `session_result`; eles são derivados da posição final.
As funções recebem uma linha por piloto e sessão, com as colunas de `RESULT_SCHEMA`.
"""

import polars as pl

RACE = "Race"
SPRINT = "Sprint"
QUALIFYING = "Qualifying"

RACE_POINTS = {1: 25, 2: 18, 3: 15, 4: 12, 5: 10, 6: 8, 7: 6, 8: 4, 9: 2, 10: 1}
SPRINT_POINTS = {1: 8, 2: 7, 3: 6, 4: 5, 5: 4, 6: 3, 7: 2, 8: 1}
LAST_FASTEST_LAP_POINT_YEAR = 2024
"""Último ano com 1 ponto extra pela volta mais rápida (só para quem termina no top 10)."""

RESULT_SCHEMA: dict[str, pl.DataType] = {
    "year": pl.Int64(),
    "session_key": pl.Int64(),
    "meeting_key": pl.Int64(),
    "session_name": pl.String(),
    "session_date": pl.Date(),
    "meeting_name": pl.String(),
    "circuit": pl.String(),
    "driver_number": pl.Int64(),
    "full_name": pl.String(),
    "name_acronym": pl.String(),
    "team_name": pl.String(),
    "team_colour": pl.String(),
    "position": pl.Int64(),
    "duration": pl.Float64(),
    "gap_to_leader": pl.Float64(),
    "laps_behind": pl.Int64(),
    "number_of_laps": pl.Int64(),
    "dnf": pl.Boolean(),
    "dns": pl.Boolean(),
    "dsq": pl.Boolean(),
    "has_fastest_lap": pl.Boolean(),
}
"""Colunas esperadas pelas funções deste módulo."""


def add_points(results: pl.DataFrame) -> pl.DataFrame:
    """Acrescenta a coluna `points` segundo a pontuação da F1 de 2023 em diante.

    Corridas interrompidas com pontuação reduzida não são tratadas.

    Args:
        results: Resultados no formato `RESULT_SCHEMA`.

    Returns:
        Os mesmos resultados com `points` (0 para classificação e quem não pontuou).
    """
    position = pl.col("position").fill_null(0)
    race = position.replace_strict(RACE_POINTS, default=0, return_dtype=pl.Int64)
    sprint = position.replace_strict(SPRINT_POINTS, default=0, return_dtype=pl.Int64)
    bonus = (
        (pl.col("year") <= LAST_FASTEST_LAP_POINT_YEAR)
        & pl.col("has_fastest_lap").fill_null(False)
        & position.is_between(1, 10)
    ).cast(pl.Int64)
    return results.with_columns(
        pl.when(pl.col("session_name") == RACE)
        .then(race + bonus)
        .when(pl.col("session_name") == SPRINT)
        .then(sprint)
        .otherwise(0)
        .alias("points")
    )


def until_meeting(results: pl.DataFrame, meeting_key: int | None) -> pl.DataFrame:
    """Mantém os resultados até o fim de um GP, inclusive.

    Args:
        results: Resultados de uma temporada.
        meeting_key: GP limite, ou None para a temporada inteira.

    Returns:
        Resultados com data até a última sessão do GP.
    """
    if meeting_key is None:
        return results
    cutoff = results.filter(pl.col("meeting_key") == meeting_key)["session_date"].max()
    return results.filter(pl.col("session_date") <= cutoff)


def _scoring(results: pl.DataFrame, include_sprints: bool) -> pl.DataFrame:
    """Resultados das sessões que valem pontos, já com `points`."""
    sessions = [RACE, SPRINT] if include_sprints else [RACE]
    return add_points(results.filter(pl.col("session_name").is_in(sessions)))


def _standings(scored: pl.DataFrame, key: str, *extra: pl.Expr) -> pl.DataFrame:
    """Soma pontos por `key`, desempatando por vitórias, segundos e terceiros lugares."""
    finishes = [
        ((pl.col("position") == place) & (pl.col("session_name") == RACE)).sum().alias(name)
        for place, name in ((1, "wins"), (2, "seconds"), (3, "thirds"))
    ]
    return (
        scored.sort("session_date", "session_key")
        .group_by(key)
        .agg(*extra, pl.col("team_colour").last(), pl.col("points").sum(), *finishes)
        .sort(
            ["points", "wins", "seconds", "thirds", key],
            descending=[True, True, True, True, False],
        )
        .drop("seconds", "thirds")
        .with_row_index("rank", offset=1)
    )


def driver_standings(results: pl.DataFrame, *, include_sprints: bool = True) -> pl.DataFrame:
    """Classificação de pilotos.

    Agrupa por nome, e não por número, porque um piloto reserva pode correr com números
    diferentes no mesmo ano. A equipe é a da última sessão disputada.

    Args:
        results: Resultados de uma temporada.
        include_sprints: Se True, soma os pontos das sprints aos das corridas.

    Returns:
        Colunas `rank`, `full_name`, `name_acronym`, `team_name`, `team_colour`, `points`
        e `wins` (vitórias em corridas), do líder ao último.
    """
    return _standings(
        _scoring(results, include_sprints),
        "full_name",
        pl.col("name_acronym").last(),
        pl.col("team_name").last(),
    )


def team_standings(results: pl.DataFrame, *, include_sprints: bool = True) -> pl.DataFrame:
    """Classificação de equipes, com os pontos de cada piloto na equipe em que correu.

    Args:
        results: Resultados de uma temporada.
        include_sprints: Se True, soma os pontos das sprints aos das corridas.

    Returns:
        Colunas `rank`, `team_name`, `team_colour`, `points` e `wins`.
    """
    return _standings(_scoring(results, include_sprints), "team_name")


def winners(results: pl.DataFrame, session_name: str) -> pl.DataFrame:
    """Primeiro colocado de cada sessão de um tipo, em ordem cronológica.

    Args:
        results: Resultados de uma temporada.
        session_name: `Race`, `Sprint` ou `Qualifying` (neste caso, os poles).

    Returns:
        Linhas de `results` com posição 1.
    """
    return results.filter(
        (pl.col("session_name") == session_name) & (pl.col("position") == 1)
    ).sort("session_date", "session_key")
