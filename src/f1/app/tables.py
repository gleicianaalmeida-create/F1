"""Preparação das tabelas exibidas no app."""

from typing import Any

import polars as pl

from f1.transform.standings import QUALIFYING, add_points
from f1.utils.formatting import fmt_laptime


def result_time(row: dict[str, Any]) -> str:
    """Texto da coluna de tempo de um resultado.

    Args:
        row: Linha do resultado (colunas de `RESULT_SCHEMA`).

    Returns:
        Tempo total do vencedor, diferença dos demais (`+5.123 s`, `+1 volta`) ou o motivo
        de não ter completado a prova; na classificação, o tempo da volta.
    """
    for flag, label in (
        ("dsq", "Desclassificado"),
        ("dns", "Não largou"),
        ("dnf", "Abandonou"),
    ):
        if row[flag]:
            return label
    if row["session_name"] == QUALIFYING or row["position"] == 1:
        return fmt_laptime(row["duration"])
    if row["laps_behind"]:
        return f"+{row['laps_behind']} volta{'s' if row['laps_behind'] > 1 else ''}"
    if row["gap_to_leader"] is not None:
        return f"+{row['gap_to_leader']:.3f} s"
    return "—"


def result_table(results: pl.DataFrame) -> pl.DataFrame:
    """Resultado de uma sessão, pronto para exibir.

    Args:
        results: Linhas de uma única sessão, já ordenadas.

    Returns:
        Colunas `driver_number`, `Pos.`, `Piloto`, `Equipe`, `Tempo` e, exceto na
        classificação, `Pontos`.
    """
    times = [result_time(row) for row in results.iter_rows(named=True)]
    table = add_points(results).select(
        "driver_number",
        pl.col("position").alias("Pos."),
        pl.col("full_name").alias("Piloto"),
        pl.col("team_name").alias("Equipe"),
        pl.Series("Tempo", times, dtype=pl.String),
        pl.col("points").alias("Pontos"),
    )
    is_qualifying = (results["session_name"] == QUALIFYING).any()
    return table.drop("Pontos") if is_qualifying else table
