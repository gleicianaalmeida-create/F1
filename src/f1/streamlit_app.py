"""App Streamlit com as voltas mais rápidas de cada circuito, buscadas na hora na OpenF1.

Uso (a partir da raiz do projeto, para carregar o tema de `.streamlit/config.toml`):
`poetry run streamlit run src/f1/streamlit_app.py`
"""

from collections.abc import Iterable
from datetime import date

import polars as pl
import streamlit as st

from f1.config.endpoints import DRIVERS, LAPS, MIN_YEAR, SESSIONS
from f1.config.settings import get_settings
from f1.exceptions import F1Error
from f1.extract.api_client import OpenF1Client, Record
from f1.extract.openf1 import fetch_by_session
from f1.transform.rules import filter_active

TITLE = "Voltas mais rápidas por circuito"
SUBTITLE = "Dados extraídos em tempo real da OpenF1 API ([https://openf1.org](https://openf1.org))."
# Comentários, não docstrings: o "magic" do Streamlit exibiria strings soltas na página.
SESSION_TYPES = ("Race", "Sprint", "Qualifying")  # valores de `session_name` na API
DEFAULT_YEAR = 2023
DEFAULT_LAPS = 7
MAX_LAPS = 20
CACHE_TTL_S = 3600  # respostas da API em cache por 1 hora, para não repetir chamadas
COLUMNS = ("Posição", "Piloto", "Volta", "Tempo (s)")


# --- Dados (funções puras) ------------------------------------------------------------
def circuit_label(session: Record) -> str:
    """Nome do circuito e do país da sessão, no formato `Sakhir — Bahrain`.

    Args:
        session: Registro do endpoint `sessions`.

    Returns:
        Rótulo do circuito; usa `?` quando algum campo falta.
    """
    circuit = session.get("circuit_short_name") or "?"
    country = session.get("country_name") or "?"
    return f"{circuit} — {country}"


def driver_names(drivers: Iterable[Record]) -> dict[int, str]:
    """Mapeia o número de cada piloto para o nome exibido.

    Args:
        drivers: Registros do endpoint `drivers` de uma sessão.

    Returns:
        Dicionário `driver_number -> nome` (nome completo, sigla ou o próprio número).
    """
    names: dict[int, str] = {}
    for driver in drivers:
        number = driver.get("driver_number")
        if number is None:
            continue
        names[int(number)] = driver.get("full_name") or driver.get("name_acronym") or f"#{number}"
    return names


def fastest_laps(laps: Iterable[Record], names: dict[int, str], limit: int) -> pl.DataFrame:
    """Seleciona as voltas mais rápidas de uma sessão.

    Voltas sem tempo (`lap_duration` nulo, como a primeira volta e voltas interrompidas)
    são descartadas. Empates mantêm a ordem do número da volta.

    Args:
        laps: Registros do endpoint `laps` de uma sessão.
        names: Nomes dos pilotos por número (ver `driver_names`).
        limit: Quantidade máxima de voltas.

    Returns:
        DataFrame com as colunas `Posição`, `Piloto`, `Volta` e `Tempo (s)`, do mais
        rápido para o mais lento. Vazio (com as colunas) se não houver voltas cronometradas.
    """
    timed = [lap for lap in laps if lap.get("lap_duration") is not None]
    timed.sort(key=lambda lap: (float(lap["lap_duration"]), lap.get("lap_number") or 0))
    rows = [
        {
            "Posição": position,
            "Piloto": names.get(int(lap["driver_number"]), f"#{lap['driver_number']}"),
            "Volta": lap.get("lap_number"),
            "Tempo (s)": round(float(lap["lap_duration"]), 3),
        }
        for position, lap in enumerate(timed[:limit], start=1)
    ]
    schema = {"Posição": pl.Int64, "Piloto": pl.String, "Volta": pl.Int64, "Tempo (s)": pl.Float64}
    return pl.DataFrame(rows, schema=schema)


# --- Acesso à API (com cache do Streamlit) --------------------------------------------
@st.cache_resource
def _client() -> OpenF1Client:
    """Cliente da API compartilhado entre as execuções do app."""
    settings = get_settings()
    return OpenF1Client(
        settings.openf1_base_url,
        timeout=settings.http_timeout,
        max_retries=settings.http_max_retries,
        request_interval=settings.request_interval_seconds,
    )


@st.cache_data(ttl=CACHE_TTL_S, show_spinner=False)
def _sessions(year: int, session_name: str) -> list[Record]:
    """Sessões não canceladas de uma temporada e tipo, em ordem cronológica."""
    sessions = filter_active(_client().get(SESSIONS.name, year=year, session_name=session_name))
    return sorted(sessions, key=lambda s: s.get("date_start") or "")


@st.cache_data(ttl=CACHE_TTL_S, show_spinner=False)
def _session_laps(session_key: int) -> tuple[list[Record], list[Record]]:
    """Voltas e pilotos de uma sessão."""
    client = _client()
    return (
        fetch_by_session(client, LAPS.name, session_key),
        fetch_by_session(client, DRIVERS.name, session_key),
    )


# --- Interface ------------------------------------------------------------------------
def _sidebar() -> tuple[int, str, int, bool]:
    """Desenha a barra lateral e devolve os filtros e se o botão foi clicado."""
    with st.sidebar:
        year = st.number_input(
            "Temporada",
            min_value=MIN_YEAR,
            max_value=date.today().year,
            value=DEFAULT_YEAR,
            step=1,
        )
        session_name = st.selectbox("Tipo de sessão", SESSION_TYPES)
        limit = st.slider(
            "Voltas por circuito", min_value=1, max_value=MAX_LAPS, value=DEFAULT_LAPS
        )
        clicked = st.button("Buscar dados", type="primary", width="stretch")
    return int(year), str(session_name), int(limit), clicked


def _render(year: int, session_name: str, limit: int) -> None:
    """Busca os dados e mostra uma tabela por circuito."""
    try:
        with st.spinner(f"Buscando sessões {session_name} de {year}…"):
            sessions = _sessions(year, session_name)
    except F1Error as exc:
        st.error(f"Não foi possível buscar as sessões na OpenF1: {exc}")
        return
    if not sessions:
        st.info(f"Nenhuma sessão {session_name} encontrada em {year}.")
        return

    progress = st.progress(0.0, text="Buscando voltas…")
    for index, session in enumerate(sessions, start=1):
        label = circuit_label(session)
        progress.progress(index / len(sessions), text=f"Buscando voltas: {label}")
        st.subheader(label)
        try:
            laps, drivers = _session_laps(int(session["session_key"]))
        except F1Error as exc:
            st.error(f"Falha ao buscar as voltas desta sessão: {exc}")
            continue
        table = fastest_laps(laps, driver_names(drivers), limit)
        if table.is_empty():
            st.info("Sem voltas cronometradas nesta sessão.")
        else:
            st.dataframe(table, hide_index=True, width="stretch")
    progress.empty()


def main() -> None:
    """Ponto de entrada do app Streamlit."""
    st.set_page_config(page_title=TITLE, page_icon="🏁", layout="wide")
    st.title(TITLE)
    st.markdown(SUBTITLE)

    year, session_name, limit, clicked = _sidebar()
    if clicked:
        st.session_state["query"] = (year, session_name, limit)
    # Mantém o resultado da última busca nas reexecuções (ex.: ao mexer em um filtro).
    if "query" in st.session_state:
        _render(*st.session_state["query"])
    else:
        st.info("Escolha os filtros na barra lateral e clique em **Buscar dados**.")


if __name__ == "__main__":
    main()
