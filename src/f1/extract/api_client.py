"""Cliente HTTP da API OpenF1, com filtros, retry e controle de ritmo."""

import logging
import time
from collections.abc import Callable, Iterable, Sequence
from types import TracebackType
from typing import Any, Self
from urllib.parse import quote

import httpx

from f1.exceptions import ExtractionError

logger = logging.getLogger(__name__)

type Scalar = str | int | float | bool
type FilterValue = Scalar | Sequence[Scalar]
type Record = dict[str, Any]

OPERATORS: dict[str, str] = {
    "gt": "%3E",
    "gte": "%3E=",
    "lt": "%3C",
    "lte": "%3C=",
}
"""Sufixos aceitos nos filtros (`date__gte=...`) e o operador codificado na URL."""

RETRYABLE_STATUS: frozenset[int] = frozenset({429, 500, 502, 503, 504})
"""Status HTTP que disparam nova tentativa."""

NO_RESULTS_DETAIL = "No results found"
"""Trecho da mensagem que a OpenF1 devolve com 404 quando a consulta não tem resultados."""


def _format_value(value: Scalar) -> str:
    """Converte um valor de filtro para o texto usado na URL.

    Args:
        value: Valor escalar do filtro.

    Returns:
        Texto codificado para a URL (booleanos viram `true`/`false`).
    """
    text = str(value).lower() if isinstance(value, bool) else str(value)
    return quote(text, safe="")


def _split_operator(name: str) -> tuple[str, str]:
    """Separa o nome do campo e o operador de um filtro.

    Args:
        name: Nome do filtro, opcionalmente com sufixo (`date__gte`).

    Returns:
        Tupla `(campo, operador_codificado)`. Sem sufixo, o operador é `=`.

    Raises:
        ValueError: Se o sufixo não for um operador conhecido.
    """
    field, sep, suffix = name.rpartition("__")
    if not sep:
        return name, "="
    if suffix not in OPERATORS:
        raise ValueError(f"Operador de filtro desconhecido: {suffix!r} em {name!r}")
    return field, OPERATORS[suffix]


def build_query(filters: dict[str, FilterValue]) -> str:
    """Monta a query string da OpenF1 a partir dos filtros.

    Listas e tuplas viram parâmetros repetidos (`driver_number=4&driver_number=81`) e os
    sufixos `__gt`, `__gte`, `__lt` e `__lte` viram os operadores `>`, `>=`, `<` e `<=`,
    já codificados (`date%3E=2023-01-01`).

    Args:
        filters: Filtros no formato `campo[__operador] -> valor ou lista de valores`.

    Returns:
        Query string sem o `?` inicial. Vazia se não houver filtros.

    Raises:
        ValueError: Se algum filtro usar um operador desconhecido.
    """
    parts: list[str] = []
    for name, raw in filters.items():
        field, operator = _split_operator(name)
        values: Iterable[Scalar] = (
            raw if isinstance(raw, Sequence) and not isinstance(raw, str) else (raw,)
        )
        parts.extend(f"{quote(field, safe='')}{operator}{_format_value(v)}" for v in values)
    return "&".join(parts)


class OpenF1Client:
    """Cliente síncrono da API OpenF1.

    Respeita um intervalo mínimo entre chamadas e repete a requisição com backoff
    exponencial em respostas 429/5xx e em falhas de rede.

    Example:
        ```python
        with OpenF1Client("https://api.openf1.org/v1") as client:
            laps = client.get("laps", session_key=9161, driver_number=[4, 81])
        ```
    """

    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = 30.0,
        max_retries: int = 3,
        request_interval: float = 0.5,
        backoff_base: float = 1.0,
        http_client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Cria o cliente.

        Args:
            base_url: URL base da API (ex.: `https://api.openf1.org/v1`).
            timeout: Timeout de cada requisição, em segundos.
            max_retries: Quantidade de novas tentativas após a primeira falha.
            request_interval: Intervalo mínimo entre duas chamadas, em segundos.
            backoff_base: Espera da primeira nova tentativa; dobra a cada tentativa.
            http_client: Cliente `httpx` já configurado (útil em testes).
            sleep: Função de espera (injetável em testes).
            clock: Relógio monotônico (injetável em testes).
        """
        self._base_url = base_url.rstrip("/")
        self._max_retries = max_retries
        self._request_interval = request_interval
        self._backoff_base = backoff_base
        self._http = http_client or httpx.Client(timeout=timeout)
        self._owns_http = http_client is None
        self._sleep = sleep
        self._clock = clock
        self._last_request_at: float | None = None

    def __enter__(self) -> Self:
        """Abre o contexto do cliente.

        Returns:
            O próprio cliente.
        """
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        """Fecha o cliente HTTP ao sair do contexto.

        Args:
            exc_type: Tipo da exceção levantada no bloco, se houver.
            exc: Exceção levantada no bloco, se houver.
            tb: Traceback da exceção, se houver.
        """
        self.close()

    def close(self) -> None:
        """Fecha o cliente HTTP interno, se ele foi criado por esta instância."""
        if self._owns_http:
            self._http.close()

    def get(self, endpoint: str, **filters: FilterValue) -> list[Record]:
        """Consulta um endpoint e devolve os registros.

        Args:
            endpoint: Nome do endpoint (ex.: `laps`).
            **filters: Filtros da consulta. Use listas para repetir o parâmetro e os
                sufixos `__gt`, `__gte`, `__lt`, `__lte` para comparações.

        Returns:
            Lista de registros. Vazia quando a consulta não encontra resultados.

        Raises:
            ExtractionError: Se a requisição falhar após todas as tentativas ou se a
                resposta não for uma lista JSON.
        """
        query = build_query(filters)
        url = f"{self._base_url}/{endpoint}" + (f"?{query}" if query else "")
        response = self._request_with_retry(url, endpoint)

        if response.status_code == httpx.codes.NOT_FOUND and self._is_no_results(response):
            logger.info("Consulta sem resultados", extra={"endpoint": endpoint, "records": 0})
            return []
        if response.is_error:
            raise ExtractionError(
                f"OpenF1 respondeu {response.status_code} para {endpoint}: {response.text[:200]}"
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise ExtractionError(f"Resposta não é JSON válido para {endpoint}") from exc
        if not isinstance(payload, list):
            kind = type(payload).__name__
            raise ExtractionError(
                f"Resposta inesperada para {endpoint}: esperava lista, veio {kind}"
            )

        logger.debug("Consulta concluída", extra={"endpoint": endpoint, "records": len(payload)})
        return payload

    def _request_with_retry(self, url: str, endpoint: str) -> httpx.Response:
        """Executa o GET, repetindo em erros transitórios.

        Args:
            url: URL completa da requisição.
            endpoint: Nome do endpoint, usado no log.

        Returns:
            A última resposta recebida (bem-sucedida ou com erro não transitório).

        Raises:
            ExtractionError: Se todas as tentativas falharem com erro transitório.
        """
        attempts = self._max_retries + 1
        for attempt in range(1, attempts + 1):
            self._throttle()
            try:
                response = self._http.get(url)
            except httpx.TransportError as exc:
                if attempt == attempts:
                    raise ExtractionError(
                        f"Falha de rede em {endpoint} após {attempts} tentativas"
                    ) from exc
                delay = self._backoff_delay(attempt, None)
                logger.warning(
                    "Falha de rede (%s); nova tentativa em %.1fs",
                    type(exc).__name__,
                    delay,
                    extra={"endpoint": endpoint, "attempt": attempt},
                )
                self._sleep(delay)
                continue

            if response.status_code not in RETRYABLE_STATUS:
                return response
            if attempt == attempts:
                raise ExtractionError(
                    f"OpenF1 respondeu {response.status_code} em {endpoint} "
                    f"após {attempts} tentativas"
                )
            delay = self._backoff_delay(attempt, response.headers.get("Retry-After"))
            logger.warning(
                "Resposta transitória; nova tentativa em %.1fs",
                delay,
                extra={
                    "endpoint": endpoint,
                    "attempt": attempt,
                    "status_code": response.status_code,
                },
            )
            self._sleep(delay)
        raise AssertionError("inalcançável: o laço sempre retorna ou levanta exceção")

    def _throttle(self) -> None:
        """Espera o necessário para respeitar o intervalo mínimo entre chamadas."""
        now = self._clock()
        if self._last_request_at is not None:
            remaining = self._request_interval - (now - self._last_request_at)
            if remaining > 0:
                self._sleep(remaining)
                now = self._clock()
        self._last_request_at = now

    def _backoff_delay(self, attempt: int, retry_after: str | None) -> float:
        """Calcula a espera antes da próxima tentativa.

        Args:
            attempt: Número da tentativa que acabou de falhar (começa em 1).
            retry_after: Valor do cabeçalho `Retry-After`, se houver.

        Returns:
            Espera em segundos: o `Retry-After` numérico, se presente, ou o backoff exponencial.
        """
        if retry_after is not None:
            try:
                return max(float(retry_after), 0.0)
            except ValueError:
                logger.debug("Retry-After não numérico ignorado: %s", retry_after)
        return self._backoff_base * 2 ** (attempt - 1)

    @staticmethod
    def _is_no_results(response: httpx.Response) -> bool:
        """Indica se um 404 da OpenF1 significa apenas "consulta sem resultados".

        Args:
            response: Resposta com status 404.

        Returns:
            True se o corpo contém a mensagem de ausência de resultados.
        """
        try:
            detail = response.json().get("detail", "")
        except (ValueError, AttributeError):
            return False
        return isinstance(detail, str) and NO_RESULTS_DETAIL.lower() in detail.lower()
