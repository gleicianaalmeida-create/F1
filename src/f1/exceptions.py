"""Exceções de domínio do pipeline F1."""


class F1Error(Exception):
    """Erro base de todas as exceções do pipeline."""


class ExtractionError(F1Error):
    """Falha ao extrair dados da API OpenF1."""


class TransformError(F1Error):
    """Falha ao normalizar ou validar os dados extraídos."""


class LoadError(F1Error):
    """Falha ao gravar os dados em Parquet ou ao atualizar o DuckDB."""
