import io
import logging

import pytest

from f1.utils.logging import configure_logging


@pytest.fixture(autouse=True)
def restore_root_logger():
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)


def test_configure_logging_appends_context_fields():
    stream = io.StringIO()
    configure_logging("INFO", stream=stream)

    logging.getLogger("f1.test").info("carregado", extra={"endpoint": "laps", "records": 10})

    line = stream.getvalue().strip()
    assert "INFO f1.test - carregado | endpoint=laps records=10" in line


def test_configure_logging_without_context_has_no_separator():
    stream = io.StringIO()
    configure_logging("INFO", stream=stream)

    logging.getLogger("f1.test").info("sem contexto")

    assert "|" not in stream.getvalue()


def test_configure_logging_respects_level_and_does_not_duplicate_handlers():
    stream = io.StringIO()
    configure_logging("warning", stream=stream)
    configure_logging("WARNING", stream=stream)

    logger = logging.getLogger("f1.test")
    logger.info("ignorada")
    logger.warning("registrada")

    assert stream.getvalue().count("registrada") == 1
    assert "ignorada" not in stream.getvalue()


def test_configure_logging_rejects_unknown_level():
    with pytest.raises(ValueError, match="inválido"):
        configure_logging("VERBOSE")
