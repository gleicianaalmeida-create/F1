"""Página "Voltas": voltas mais rápidas por circuito e ritmo em um GP."""

import polars as pl
import streamlit as st

from f1.app import charts, queries
from f1.app.filters import current_filters

DEFAULT_LAPS = 7
MAX_LAPS = 20
DEFAULT_DRIVERS = 3
MAX_DRIVERS = 6

filters = current_filters()
data_dir = queries.data_dir()
st.caption(f"{filters.session_label} · {filters.year}")

if filters.meeting_key is None:
    st.info("Escolha um Grande Prêmio na barra lateral para ver também o ritmo volta a volta.")
else:
    session = queries.load_results(data_dir, filters.year).filter(
        (pl.col("meeting_key") == filters.meeting_key)
        & (pl.col("session_name") == filters.session_name)
    )
    session_key = session["session_key"][0]
    names = dict(session.select("driver_number", "full_name").iter_rows())
    with st.container(border=True):
        st.markdown(f"**Ritmo por volta** · {session['meeting_name'][0]}")
        chosen = st.multiselect(
            "Pilotos",
            list(names),
            default=list(names)[:DEFAULT_DRIVERS],
            format_func=lambda number: names.get(number, str(number)),
            max_selections=MAX_DRIVERS,
            key=f"pace_drivers_{session_key}",
        )
        laps = queries.load_laps(data_dir, filters.year, session_key)
        if laps.is_empty():
            st.info("Sem voltas cronometradas nesta sessão.")
        elif not chosen:
            st.info("Escolha ao menos um piloto.")
        else:
            st.plotly_chart(
                charts.pace_figure(laps, session.filter(pl.col("driver_number").is_in(chosen))),
                config=charts.CHART_CONFIG,
                key="pace",
                alt=f"Tempo por volta de {', '.join(names[n] for n in chosen)}",
            )
            st.caption("Sem voltas de saída do box nem acima de 107% da melhor volta.")

with st.container(border=True):
    st.markdown("**Voltas mais rápidas por circuito**")
    limit = st.slider(
        "Voltas por circuito",
        min_value=1,
        max_value=MAX_LAPS,
        value=DEFAULT_LAPS,
        key="laps_limit",
        persist_state="session",
    )
    fastest = queries.load_fastest_laps(
        data_dir, filters.year, filters.session_name, MAX_LAPS
    ).filter(pl.col("lap_rank") <= limit)
    if filters.meeting_key is not None:
        fastest = fastest.filter(pl.col("meeting_key") == filters.meeting_key)
    if fastest.is_empty():
        st.info("Sem voltas cronometradas para estes filtros.")
    else:
        st.dataframe(
            fastest.select(
                pl.format("{} — {}", "circuit", "country").alias("Circuito"),
                pl.col("lap_rank").alias("Posição"),
                pl.col("full_name").alias("Piloto"),
                pl.col("team_name").alias("Equipe"),
                pl.col("lap_number").alias("Volta"),
                pl.col("lap_duration").alias("Tempo (s)"),
            ),
            hide_index=True,
            height=520 if fastest.height > MAX_LAPS else "content",
            column_config={"Tempo (s)": st.column_config.NumberColumn(format="%.3f")},
            alt=f"Voltas mais rápidas de cada circuito em {filters.year}",
        )
