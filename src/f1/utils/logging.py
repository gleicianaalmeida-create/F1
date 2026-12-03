"""Configuração de logging estruturado no formato `chave=valor`."""

import logging
import sys
from typing import TextIO

CONTEXT_FIELDS: tuple[str, ...] = (
    "pipeline",
    "endpoint",
    "year",
    "meeting_key",
    "session_key",
    "records",
    "duration_s",
    "attempt",
    "status_code",
    "path",
)
"""Campos de contexto (passados via `extra=`) que entram em cada linha de log."""

_FORMAT = "%(asctime)s %(levelname)s %(name)s - %(message)s"


class ContextFormatter(logging.Formatter):
    """Formatter que acrescenta os campos de contexto como pares `chave=valor`."""

    def format(self, record: logging.LogRecord) -> str:
        """Formata o registro e acrescenta o contexto estruturado presente nele.

        Args:
            record: Registro de log a formatar.

        Returns:
            Linha de log com o contexto ao final, por exemplo `... endpoint=laps records=1200`.
        """
        message = super().format(record)
        context = " ".join(
            f"{field}={getattr(record, field)}"
            for field in CONTEXT_FIELDS
            if getattr(record, field, None) is not None
        )
        return f"{message} | {context}" if context else message


def configure_logging(level: str = "INFO", stream: TextIO | None = None) -> None:
    """Configura o logger raiz com o formatter estruturado.

    Chamadas repetidas substituem o handler anterior em vez de duplicar a saída.

    Args:
        level: Nível de log (`DEBUG`, `INFO`, `WARNING`, `ERROR`).
        stream: Destino das mensagens. Padrão: `sys.stderr`.

    Raises:
        ValueError: Se o nível de log não for reconhecido.
    """
    numeric_level = logging.getLevelNamesMapping().get(level.upper())
    if numeric_level is None:
        raise ValueError(f"Nível de log inválido: {level!r}")

    handler = logging.StreamHandler(stream or sys.stderr)
    handler.setFormatter(ContextFormatter(_FORMAT))

    root = logging.getLogger()
    for existing in list(root.handlers):
        root.removeHandler(existing)
    root.addHandler(handler)
    root.setLevel(numeric_level)
    # O httpx registra cada requisição em INFO; o nosso cliente já faz isso com contexto.
    logging.getLogger("httpx").setLevel(max(numeric_level, logging.WARNING))
