"""Leitura das configurações do pipeline a partir de variáveis de ambiente."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configurações do pipeline, lidas do ambiente ou do arquivo `.env`.

    Os nomes das variáveis de ambiente são os nomes dos campos em maiúsculas
    (ex.: `OPENF1_BASE_URL`). Nenhum campo é obrigatório.

    Attributes:
        openf1_base_url: URL base da API OpenF1, sem barra final.
        f1_data_dir: Diretório raiz dos arquivos Parquet.
        f1_duckdb_path: Caminho do arquivo DuckDB com as views.
        http_timeout: Timeout de cada requisição HTTP, em segundos.
        http_max_retries: Novas tentativas após 429, 5xx ou falha de rede.
        request_interval_seconds: Intervalo mínimo entre chamadas à API, em segundos.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    openf1_base_url: str = "https://api.openf1.org/v1"
    f1_data_dir: Path = Path("data")
    f1_duckdb_path: Path = Path("data/f1.duckdb")
    http_timeout: float = Field(default=30.0, gt=0)
    http_max_retries: int = Field(default=3, ge=0)
    request_interval_seconds: float = Field(default=0.5, ge=0)


def get_settings() -> Settings:
    """Carrega as configurações a partir do ambiente atual.

    Returns:
        Instância de `Settings` com os valores do ambiente ou os padrões.
    """
    return Settings()
