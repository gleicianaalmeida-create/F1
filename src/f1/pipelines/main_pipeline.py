"""Pipeline principal: meetings → sessions → endpoints por sessão → Parquet → DuckDB."""

import logging
import time
from collections import Counter
from collections.abc import Sequence
from contextlib import ExitStack
from dataclasses import dataclass, field
from datetime import date

from f1.config.endpoints import MEETINGS, MIN_YEAR, SESSION_ENDPOINTS, SESSIONS
from f1.config.settings import Settings, get_settings
from f1.exceptions import ExtractionError, F1Error, LoadError, TransformError
from f1.extract.api_client import OpenF1Client, Record
from f1.extract.openf1 import fetch_by_session, fetch_meetings, fetch_sessions
from f1.load.duckdb_catalog import refresh_views
from f1.load.writer import Partition, write_parquet
from f1.transform.rules import filter_active, transform_records

logger = logging.getLogger(__name__)

PIPELINE_NAME = "main"


@dataclass
class PipelineSummary:
    """Resultado de uma execução do pipeline.

    Attributes:
        records: Registros gravados por endpoint.
        files: Quantidade de arquivos Parquet gravados.
        sessions: Quantidade de sessões processadas.
        views: Views do DuckDB criadas ou atualizadas.
        failures: Descrição de cada etapa que falhou (o pipeline segue para a próxima).
    """

    records: Counter[str] = field(default_factory=Counter)
    files: int = 0
    sessions: int = 0
    views: list[str] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Indica se a execução terminou sem falhas."""
        return not self.failures


def validate_year(year: int) -> int:
    """Valida o ano pedido.

    Args:
        year: Temporada.

    Returns:
        O próprio ano, se válido.

    Raises:
        ValueError: Se o ano for anterior a 2023, primeiro ano com dados na OpenF1.
    """
    if year < MIN_YEAR:
        raise ValueError(f"A OpenF1 só tem dados a partir de {MIN_YEAR}; recebido {year}")
    return year


def _store(
    endpoint: str,
    records: Sequence[Record],
    partition: Partition,
    settings: Settings,
    summary: PipelineSummary,
) -> None:
    """Transforma e grava um lote de registros, atualizando o resumo.

    Lotes vazios não geram arquivo.

    Args:
        endpoint: Nome do endpoint.
        records: Registros brutos.
        partition: Partição de destino.
        settings: Configurações do pipeline.
        summary: Resumo da execução, atualizado no lugar.
    """
    df = transform_records(endpoint, records)
    if df.is_empty():
        logger.info(
            "Sem dados; nenhuma partição gravada",
            extra={"endpoint": endpoint, partition.key: partition.value, "records": 0},
        )
        return
    write_parquet(df, endpoint, partition, settings.f1_data_dir)
    summary.records[endpoint] += df.height
    summary.files += 1


def _process_session(
    client: OpenF1Client,
    session_key: int,
    year: int,
    endpoints: Sequence[str],
    settings: Settings,
    summary: PipelineSummary,
) -> None:
    """Extrai, transforma e grava cada endpoint de uma sessão.

    A falha de um endpoint é registrada no resumo e não interrompe os demais.

    Args:
        client: Cliente da API.
        session_key: Sessão a processar.
        year: Temporada (partição).
        endpoints: Endpoints por sessão a extrair.
        settings: Configurações do pipeline.
        summary: Resumo da execução, atualizado no lugar.
    """
    partition = Partition(year=year, key="session_key", value=session_key)
    for endpoint in endpoints:
        context = {"pipeline": PIPELINE_NAME, "endpoint": endpoint, "session_key": session_key}
        started = time.perf_counter()
        try:
            records = fetch_by_session(client, endpoint, session_key)
            _store(endpoint, records, partition, settings, summary)
        except (ExtractionError, TransformError, LoadError) as exc:
            logger.exception("Falha ao processar endpoint", extra=context)
            summary.failures.append(f"{endpoint} session_key={session_key}: {exc}")
            continue
        logger.info(
            "Endpoint processado",
            extra={
                **context,
                "records": len(records),
                "duration_s": round(time.perf_counter() - started, 2),
            },
        )


def _select_meetings(meetings: list[Record], meeting_key: int | None) -> list[Record]:
    """Filtra os eventos ativos e, se pedido, um evento específico.

    Args:
        meetings: Eventos do ano.
        meeting_key: Evento pedido, ou None para todos.

    Returns:
        Eventos a processar.

    Raises:
        ValueError: Se o evento pedido não existir no ano.
    """
    if meeting_key is not None:
        meetings = [m for m in meetings if m.get("meeting_key") == meeting_key]
        if not meetings:
            raise ValueError(f"meeting_key {meeting_key} não encontrado no ano pedido")
    active = filter_active(meetings)
    skipped = len(meetings) - len(active)
    if skipped:
        logger.warning("%d evento(s) cancelado(s) ignorado(s)", skipped)
    return active


def _process_year(
    client: OpenF1Client,
    year: int,
    meetings: list[Record],
    meeting_key: int | None,
    endpoints: Sequence[str],
    settings: Settings,
    summary: PipelineSummary,
) -> None:
    """Processa os eventos de uma temporada: meetings, sessions e endpoints por sessão.

    A falha de um evento é registrada no resumo e não interrompe os demais.

    Args:
        client: Cliente da API.
        year: Temporada (partição).
        meetings: Eventos da temporada.
        meeting_key: Processa só este evento, se informado.
        endpoints: Endpoints por sessão a extrair.
        settings: Configurações do pipeline.
        summary: Resumo da execução, atualizado no lugar.
    """
    for meeting in _select_meetings(meetings, meeting_key):
        key = int(meeting["meeting_key"])
        meeting_partition = Partition(year=year, key="meeting_key", value=key)
        try:
            _store(MEETINGS.name, [meeting], meeting_partition, settings, summary)
            sessions = filter_active(fetch_sessions(client, key))
            _store(SESSIONS.name, sessions, meeting_partition, settings, summary)
        except F1Error as exc:
            logger.exception(
                "Falha ao processar evento",
                extra={"pipeline": PIPELINE_NAME, "meeting_key": key},
            )
            summary.failures.append(f"meeting_key={key}: {exc}")
            continue

        for session in sessions:
            _process_session(
                client, int(session["session_key"]), year, endpoints, settings, summary
            )
            summary.sessions += 1


def _group_by_year(meetings: list[Record], last_year: int) -> dict[int, list[Record]]:
    """Agrupa os eventos de todas as temporadas por ano.

    Mantém só os anos entre `MIN_YEAR` e `last_year`: a OpenF1 já publica o calendário
    de temporadas futuras, que ainda não têm dados de sessão.

    Args:
        meetings: Eventos de todos os anos.
        last_year: Último ano a processar (normalmente o ano corrente).

    Returns:
        Eventos por ano, em ordem crescente de ano.
    """
    by_year: dict[int, list[Record]] = {}
    for meeting in meetings:
        year = meeting.get("year")
        if isinstance(year, int) and MIN_YEAR <= year <= last_year:
            by_year.setdefault(year, []).append(meeting)
    skipped = sorted({m.get("year") for m in meetings} - by_year.keys(), key=str)
    if skipped:
        logger.info("Temporada(s) ignorada(s) por estarem fora do intervalo: %s", skipped)
    return dict(sorted(by_year.items()))


def run(
    year: int | None = None,
    meeting_key: int | None = None,
    endpoints: Sequence[str] = SESSION_ENDPOINTS,
    *,
    settings: Settings | None = None,
    client: OpenF1Client | None = None,
) -> PipelineSummary:
    """Executa o pipeline completo para todas as temporadas, um ano ou um evento.

    Fluxo: busca os eventos, depois as sessões de cada evento, depois cada endpoint
    de cada sessão; grava tudo em Parquet e atualiza as views do DuckDB.
    `meetings` e `sessions` são sempre gravados. Reprocessar substitui as partições.

    Sem `year`, processa todas as temporadas disponíveis na API, de 2023 até o ano
    corrente (temporadas futuras só têm calendário e são ignoradas).

    Args:
        year: Temporada (2023 em diante). None processa todas as temporadas.
        meeting_key: Processa só este evento, se informado. Exige `year`.
        endpoints: Endpoints por sessão a extrair. Padrão: todos os do MVP.
        settings: Configurações. Padrão: lidas do ambiente.
        client: Cliente da API. Padrão: criado a partir das configurações.

    Returns:
        Resumo da execução, com as falhas parciais (se houver).

    Raises:
        ValueError: Se o ano, o evento ou algum endpoint for inválido.
        ExtractionError: Se não for possível buscar os eventos.
        LoadError: Se a atualização das views do DuckDB falhar.
    """
    if year is None:
        if meeting_key is not None:
            raise ValueError("meeting_key exige que o ano seja informado")
    else:
        validate_year(year)
    invalid = [e for e in endpoints if e not in SESSION_ENDPOINTS]
    if invalid:
        raise ValueError(f"Endpoints inválidos: {invalid}. Válidos: {list(SESSION_ENDPOINTS)}")

    settings = settings or get_settings()
    summary = PipelineSummary()
    started = time.perf_counter()
    logger.info(
        "Pipeline iniciado",
        extra={"pipeline": PIPELINE_NAME, "year": year, "meeting_key": meeting_key},
    )

    with ExitStack() as stack:
        if client is None:
            client = stack.enter_context(
                OpenF1Client(
                    settings.openf1_base_url,
                    timeout=settings.http_timeout,
                    max_retries=settings.http_max_retries,
                    request_interval=settings.request_interval_seconds,
                )
            )

        if year is None:
            seasons = _group_by_year(fetch_meetings(client), date.today().year)
        else:
            seasons = {year: fetch_meetings(client, year)}
        logger.info("Temporada(s) a processar: %s", list(seasons))

        for season, season_meetings in seasons.items():
            _process_year(
                client, season, season_meetings, meeting_key, endpoints, settings, summary
            )

    summary.views = refresh_views(settings.f1_duckdb_path, settings.f1_data_dir)
    logger.info(
        "Pipeline concluído com %d falha(s)",
        len(summary.failures),
        extra={
            "pipeline": PIPELINE_NAME,
            "year": year if year is not None else list(seasons),
            "records": sum(summary.records.values()),
            "duration_s": round(time.perf_counter() - started, 2),
        },
    )
    return summary
