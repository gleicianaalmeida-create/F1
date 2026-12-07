"""Filtros globais da barra lateral, compartilhados por todas as páginas."""

from dataclasses import dataclass

import polars as pl
import streamlit as st

from f1.app import queries
from f1.transform.standings import QUALIFYING, RACE, SPRINT

SESSION_LABELS = {RACE: "Corrida", SPRINT: "Sprint", QUALIFYING: "Classificação"}
ALL_MEETINGS = 0
"""Valor da opção "Todos" no filtro de Grande Prêmio."""
_STATE_KEY = "global_filters"


@dataclass(frozen=True)
class Filters:
    """Seleção atual da barra lateral.

    Attributes:
        year: Temporada.
        session_name: Tipo de sessão, com o valor usado na API (`Race`, `Sprint`...).
        meeting_key: GP escolhido, ou None para todos.
    """

    year: int
    session_name: str
    meeting_key: int | None

    @property
    def session_label(self) -> str:
        """Nome do tipo de sessão em português."""
        return SESSION_LABELS[self.session_name]


def meeting_options(results: pl.DataFrame, session_name: str) -> dict[int, str]:
    """GPs que têm resultado no tipo de sessão, em ordem cronológica.

    Args:
        results: Resultados da temporada.
        session_name: Tipo de sessão escolhido.

    Returns:
        Mapa `meeting_key` → nome, começando pela opção "Todos".
    """
    meetings = (
        results.filter(pl.col("session_name") == session_name)
        .unique("meeting_key")
        .sort("session_date")
        .select("meeting_key", "meeting_name")
    )
    return {ALL_MEETINGS: "Todos", **dict(meetings.iter_rows())}


def render_sidebar(years: list[int]) -> Filters:
    """Desenha os filtros na barra lateral e guarda a seleção para as páginas.

    Args:
        years: Temporadas disponíveis, da mais recente à mais antiga.

    Returns:
        Seleção atual.
    """
    with st.sidebar:
        st.subheader("Filtros", anchor=False)
        year = st.selectbox("Temporada", years, key="filter_year", persist_state="session")
        session_name = st.selectbox(
            "Tipo de sessão",
            list(SESSION_LABELS),
            format_func=SESSION_LABELS.__getitem__,
            key="filter_session",
            persist_state="session",
        )
        options = meeting_options(queries.load_results(queries.data_dir(), year), session_name)
        # O GP escolhido pode não existir na nova temporada ou no novo tipo de sessão.
        if st.session_state.get("filter_meeting") not in options:
            st.session_state["filter_meeting"] = ALL_MEETINGS
        meeting_key = st.selectbox(
            "Grande Prêmio",
            list(options),
            format_func=lambda key: options.get(key, "Todos"),
            key="filter_meeting",
            persist_state="session",
        )
        st.caption("Fonte: [OpenF1](https://openf1.org), projeto não oficial.")
    filters = Filters(year, session_name, meeting_key or None)
    st.session_state[_STATE_KEY] = filters
    return filters


def current_filters() -> Filters:
    """Seleção feita na barra lateral, lida pelas páginas."""
    return st.session_state[_STATE_KEY]
