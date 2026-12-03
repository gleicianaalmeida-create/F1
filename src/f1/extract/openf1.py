"""Funções de extração dos endpoints da OpenF1 usados pelo pipeline."""

import logging

from f1.config.endpoints import MEETINGS, SESSION_ENDPOINTS, SESSIONS
from f1.extract.api_client import OpenF1Client, Record

logger = logging.getLogger(__name__)


def fetch_meetings(client: OpenF1Client, year: int | None = None) -> list[Record]:
    """Busca os eventos (GPs e testes) de um ano ou de todas as temporadas.

    Args:
        client: Cliente da API.
        year: Temporada (2023 em diante). None busca os eventos de todos os anos.

    Returns:
        Registros brutos do endpoint `meetings`.
    """
    if year is None:
        return client.get(MEETINGS.name)
    return client.get(MEETINGS.name, year=year)


def fetch_sessions(client: OpenF1Client, meeting_key: int) -> list[Record]:
    """Busca as sessões de um evento.

    Args:
        client: Cliente da API.
        meeting_key: Identificador do evento.

    Returns:
        Registros brutos do endpoint `sessions`.
    """
    return client.get(SESSIONS.name, meeting_key=meeting_key)


def fetch_by_session(client: OpenF1Client, endpoint: str, session_key: int) -> list[Record]:
    """Busca todos os registros de um endpoint para uma sessão.

    Args:
        client: Cliente da API.
        endpoint: Endpoint por sessão (ex.: `laps`, `pit`, `weather`).
        session_key: Identificador da sessão.

    Returns:
        Registros brutos do endpoint para a sessão.

    Raises:
        ValueError: Se o endpoint não for extraído por sessão no MVP.
    """
    if endpoint not in SESSION_ENDPOINTS:
        raise ValueError(f"Endpoint não suportado por sessão: {endpoint!r}")
    return client.get(endpoint, session_key=session_key)
