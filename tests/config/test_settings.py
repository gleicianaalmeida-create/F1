from pathlib import Path

import pytest
from pydantic import ValidationError

from f1.config.settings import get_settings

ENV_KEYS = (
    "OPENF1_BASE_URL",
    "F1_DATA_DIR",
    "F1_DUCKDB_PATH",
    "HTTP_TIMEOUT",
    "HTTP_MAX_RETRIES",
    "REQUEST_INTERVAL_SECONDS",
)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch, tmp_path):
    # Isola os testes de variáveis reais e de um .env no diretório do projeto.
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(tmp_path)


def test_get_settings_uses_defaults_without_env():
    settings = get_settings()

    assert settings.openf1_base_url == "https://api.openf1.org/v1"
    assert settings.f1_data_dir == Path("data")
    assert settings.f1_duckdb_path == Path("data/f1.duckdb")
    assert settings.http_max_retries == 3


def test_get_settings_reads_environment(monkeypatch):
    monkeypatch.setenv("OPENF1_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("F1_DATA_DIR", "/tmp/f1")
    monkeypatch.setenv("HTTP_TIMEOUT", "12.5")
    monkeypatch.setenv("HTTP_MAX_RETRIES", "0")
    monkeypatch.setenv("REQUEST_INTERVAL_SECONDS", "1")

    settings = get_settings()

    assert settings.openf1_base_url == "https://example.test/v1"
    assert settings.f1_data_dir == Path("/tmp/f1")
    assert settings.http_timeout == 12.5
    assert settings.http_max_retries == 0
    assert settings.request_interval_seconds == 1.0


def test_get_settings_reads_dotenv_file(tmp_path):
    (tmp_path / ".env").write_text("HTTP_MAX_RETRIES=7\n", encoding="utf-8")

    assert get_settings().http_max_retries == 7


@pytest.mark.parametrize(
    ("key", "value"),
    [("HTTP_TIMEOUT", "0"), ("HTTP_MAX_RETRIES", "-1"), ("REQUEST_INTERVAL_SECONDS", "abc")],
)
def test_get_settings_rejects_invalid_values(monkeypatch, key, value):
    monkeypatch.setenv(key, value)

    with pytest.raises(ValidationError):
        get_settings()
