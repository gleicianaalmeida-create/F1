"""Página "Última corrida": a sessão mais recente dentro dos filtros globais."""

import polars as pl
import streamlit as st

from f1.app import charts, queries
from f1.app.filters import current_filters
from f1.app.tables import result_table
from f1.transform.standings import QUALIFYING
from f1.utils.formatting import fmt_laptime

filters = current_filters()
data_dir = queries.data_dir()

results = queries.load_results(data_dir, filters.year).filter(
    pl.col("session_name") == filters.session_name
)
if filters.meeting_key is not None:
    results = results.filter(pl.col("meeting_key") == filters.meeting_key)
if results.is_empty():
    st.info(f"Sem resultados de {filters.session_label.lower()} em {filters.year}.")
    st.stop()

# `results` vem em ordem cronológica: a última linha é da sessão mais recente.
session_key = results["session_key"][-1]
results = results.filter(pl.col("session_key") == session_key)
leader = results.row(0, named=True)
event_name = f"{leader['meeting_name']} {filters.year}"
is_qualifying = filters.session_name == QUALIFYING

st.subheader(event_name, anchor=False)
st.caption(f"{filters.session_label} · {leader['circuit']} · {leader['session_date']:%d/%m/%Y}")

laps = queries.load_laps(data_dir, filters.year, session_key)
summary = queries.load_summary(data_dir, filters.year, session_key)
if laps.is_empty():
    lap_value, lap_detail = "—", "Sem voltas"
else:
    best = laps.sort("lap_duration").row(0, named=True)
    names = dict(results.select("driver_number", "name_acronym").iter_rows())
    lap_value = fmt_laptime(best["lap_duration"])
    lap_detail = f"{names.get(best['driver_number'], '?')} · volta {best['lap_number']}"
if summary["track_temperature"] is None:
    track_value, track_detail = "—", "Sem dados de clima"
else:
    track_value = f"{summary['track_temperature']:.0f} °C"
    track_detail = "Com chuva" if summary["rainfall"] else "Sem chuva"

cards = (
    ("Pole" if is_qualifying else "Vencedor", leader["name_acronym"], leader["team_name"]),
    ("Volta mais rápida", lap_value, lap_detail),
    ("Passagens pelo box", summary["pit_stops"], f"{results.height} pilotos"),
    ("Temperatura média da pista", track_value, track_detail),
)
for column, (label, value, detail) in zip(st.columns(4), cards, strict=True):
    column.metric(label, value, detail, delta_color="off", delta_arrow="off", border=True)

table = result_table(results)
if not is_qualifying:
    grid = queries.load_grid(data_dir, filters.year, leader["meeting_key"], filters.session_name)
    table = table.join(
        grid.rename({"grid": "Grid"}), on="driver_number", how="left", maintain_order="left"
    )

result_col, tyre_col = st.columns([3, 2])
with result_col.container(border=True):
    st.markdown("**Resultado**")
    st.dataframe(
        table.drop("driver_number"),
        hide_index=True,
        height=38 + 35 * table.height,
        placeholder="—",
        column_config={
            name: st.column_config.NumberColumn(width=60) for name in ("Pos.", "Pontos", "Grid")
        },
        alt=f"Resultado do {event_name}",
    )
with tyre_col.container(border=True):
    st.markdown("**Estratégia de pneus**")
    stints = queries.load_stints(data_dir, filters.year, session_key)
    if stints.is_empty():
        st.info("Sem dados de pneus nesta sessão.")
    else:
        st.plotly_chart(
            charts.tyre_figure(stints, results),
            config=charts.CHART_CONFIG,
            key="tyres",
            alt=f"Compostos usados por cada piloto no {event_name}",
        )
