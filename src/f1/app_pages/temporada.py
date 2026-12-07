"""Página "Temporada": pontos por piloto e vencedores de cada corrida."""

import polars as pl
import streamlit as st

from f1.app import charts, queries
from f1.app.filters import current_filters
from f1.app.tables import result_table
from f1.transform.standings import (
    QUALIFYING,
    RACE,
    driver_standings,
    team_standings,
    until_meeting,
    winners,
)

filters = current_filters()
data_dir = queries.data_dir()

results = until_meeting(queries.load_results(data_dir, filters.year), filters.meeting_key)
race_winners = winners(results, RACE)
if race_winners.is_empty():
    st.info(f"Ainda não há corridas com resultado em {filters.year} neste período.")
    st.stop()

scope = f"Temporada {filters.year}"
if filters.meeting_key is not None:
    meeting = results.filter(pl.col("meeting_key") == filters.meeting_key)
    scope += f" até o {meeting['meeting_name'][0]}"
st.caption(f"{scope} · pontos calculados pela posição final de cada prova")

# Os cartões dependem do toggle, desenhado abaixo deles: reserva o lugar primeiro.
card_columns = st.columns(4)
points_col, winners_col = st.columns(2)

with points_col.container(border=True):
    st.markdown("**Pontos por piloto**")
    include_sprints = st.toggle(
        "Incluir pontos das sprints",
        value=True,
        key="include_sprints",
        persist_state="session",
        help="Desligue para somar só os pontos das corridas principais.",
    )
    standings = driver_standings(results, include_sprints=include_sprints)
    leader = standings.row(0, named=True)
    st.plotly_chart(
        charts.points_figure(standings),
        config=charts.CHART_CONFIG,
        key="points",
        alt=f"Pontos por piloto em {filters.year}; {leader['full_name']} lidera",
    )

team = team_standings(results, include_sprints=include_sprints).row(0, named=True)
race_count = queries.load_calendar(data_dir, filters.year).get(RACE, race_winners.height)
top_name, top_wins = (
    race_winners.group_by("name_acronym")
    .len("wins")
    .sort(["wins", "name_acronym"], descending=[True, False])
    .row(0)
)
cards = (
    ("Piloto líder", leader["name_acronym"], f"{leader['points']} pontos"),
    ("Equipe líder", team["team_name"], f"{team['points']} pontos"),
    (
        "Corridas com resultado",
        f"{race_winners.height} de {race_count}",
        f"Última: {race_winners['meeting_name'][-1]}",
    ),
    (
        "Vencedores diferentes",
        race_winners["full_name"].n_unique(),
        f"Mais vitórias: {top_name} ({top_wins})",
    ),
)
for column, (label, value, detail) in zip(card_columns, cards, strict=True):
    column.metric(label, value, detail, delta_color="off", delta_arrow="off", border=True)

with winners_col.container(border=True):
    is_qualifying = filters.session_name == QUALIFYING
    st.markdown("**Pole positions**" if is_qualifying else "**Vencedores por corrida**")
    st.caption(f"{filters.session_label} · selecione uma linha para ver o resultado completo")
    listed = winners(results, filters.session_name)
    if listed.is_empty():
        st.info(f"Sem resultados de {filters.session_label.lower()} neste período.")
        st.stop()
    event = st.dataframe(
        listed.select(
            pl.col("session_date").alias("Data"),
            pl.col("meeting_name").alias("Grande Prêmio"),
            pl.col("full_name").alias("Pole" if is_qualifying else "Vencedor"),
            pl.col("team_name").alias("Equipe"),
        ),
        hide_index=True,
        height=430 if listed.height > 11 else "content",
        column_config={"Data": st.column_config.DateColumn(format="DD/MM", width="small")},
        on_select="rerun",
        selection_mode="single-row",
        # A chave muda com os filtros para a seleção não passar a apontar para outra corrida.
        key=f"winners_{filters.year}_{filters.session_name}_{filters.meeting_key}",
        alt=f"Primeiro colocado de cada GP de {filters.year}",
    )
    if event.selection.rows:
        chosen = listed.row(event.selection.rows[0], named=True)
        detail = result_table(results.filter(pl.col("session_key") == chosen["session_key"]))
        st.markdown(f"**{chosen['meeting_name']}** · {filters.session_label}")
        st.dataframe(
            detail.drop("driver_number"),
            hide_index=True,
            height=250,
            placeholder="—",
            alt=f"Resultado completo do {chosen['meeting_name']}",
        )
