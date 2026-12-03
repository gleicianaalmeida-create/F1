"""Escrita idempotente dos DataFrames em Parquet particionado."""

import logging
import os
from dataclasses import dataclass
from pathlib import Path

import polars as pl

from f1.config.endpoints import ENDPOINTS
from f1.exceptions import LoadError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Partition:
    """Identifica o arquivo Parquet de um lote de dados.

    Attributes:
        year: Temporada; vira o diretório `year=<ano>`.
        key: Coluna que nomeia o arquivo (`session_key` ou `meeting_key`).
        value: Valor da chave; o arquivo se chama `<key>=<value>.parquet`.
    """

    year: int
    key: str
    value: int


def partition_path(data_dir: Path, endpoint: str, partition: Partition) -> Path:
    """Calcula o caminho do arquivo de uma partição.

    Args:
        data_dir: Diretório raiz dos dados.
        endpoint: Nome do endpoint (vira o diretório da tabela).
        partition: Partição do lote.

    Returns:
        Caminho `data_dir/<endpoint>/year=<ano>/<key>=<valor>.parquet`.

    Raises:
        ValueError: Se o endpoint não fizer parte do MVP.
    """
    if endpoint not in ENDPOINTS:
        raise ValueError(f"Endpoint desconhecido: {endpoint!r}")
    return (
        data_dir
        / endpoint
        / f"year={partition.year}"
        / f"{partition.key}={partition.value}.parquet"
    )


def write_parquet(df: pl.DataFrame, endpoint: str, partition: Partition, data_dir: Path) -> Path:
    """Grava o DataFrame na partição, substituindo o arquivo anterior.

    A escrita vai para um arquivo temporário e depois substitui o destino em uma só
    operação, então reprocessar a mesma partição é idempotente e não deixa arquivos
    pela metade.

    Args:
        df: Dados tipados do endpoint.
        endpoint: Nome do endpoint.
        partition: Partição de destino.
        data_dir: Diretório raiz dos dados.

    Returns:
        Caminho do arquivo gravado.

    Raises:
        LoadError: Se a escrita falhar.
    """
    target = partition_path(data_dir, endpoint, partition)
    tmp = target.with_name(f".{target.name}.tmp")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        df.write_parquet(tmp)
        os.replace(tmp, target)
    except (OSError, pl.exceptions.PolarsError) as exc:
        tmp.unlink(missing_ok=True)
        raise LoadError(f"Falha ao gravar {target}") from exc
    logger.debug(
        "Parquet gravado", extra={"endpoint": endpoint, "records": df.height, "path": target}
    )
    return target
