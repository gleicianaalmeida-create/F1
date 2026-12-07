"""Catálogo DuckDB: uma view por endpoint sobre os arquivos Parquet."""

import logging
from collections.abc import Iterable
from pathlib import Path

import duckdb

from f1.config.endpoints import ENDPOINTS
from f1.exceptions import LoadError

logger = logging.getLogger(__name__)


def _view_sql(endpoint: str, data_dir: Path) -> str:
    """Monta o SQL que cria a view de um endpoint.

    Args:
        endpoint: Nome do endpoint (já validado contra a lista do MVP).
        data_dir: Diretório raiz dos dados.

    Returns:
        Comando `CREATE OR REPLACE VIEW` lendo os Parquet com particionamento hive.
    """
    pattern = (data_dir.resolve() / endpoint / "**" / "*.parquet").as_posix().replace("'", "''")
    return (
        f'CREATE OR REPLACE VIEW "{endpoint}" AS '
        f"SELECT * FROM read_parquet('{pattern}', hive_partitioning = true, union_by_name = true)"
    )


def refresh_views(
    db_path: Path, data_dir: Path, endpoints: Iterable[str] | None = None
) -> list[str]:
    """Cria ou recria as views dos endpoints que já têm arquivos Parquet.

    Endpoints sem nenhum arquivo são ignorados, pois o `read_parquet` falharia.

    Args:
        db_path: Caminho do arquivo DuckDB (criado se não existir).
        data_dir: Diretório raiz dos dados.
        endpoints: Endpoints a publicar. Padrão: todos os do MVP.

    Returns:
        Nomes das views criadas ou atualizadas.

    Raises:
        ValueError: Se algum endpoint não fizer parte do MVP.
        LoadError: Se o DuckDB falhar ao criar as views.
    """
    names = list(ENDPOINTS if endpoints is None else endpoints)
    unknown = [name for name in names if name not in ENDPOINTS]
    if unknown:
        raise ValueError(f"Endpoints desconhecidos: {unknown}")

    available = [name for name in names if any((data_dir / name).rglob("*.parquet"))]
    if not available:
        logger.info("Nenhum Parquet encontrado; nenhuma view criada", extra={"path": data_dir})
        return []

    try:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with duckdb.connect(str(db_path)) as con:
            for name in available:
                con.execute(_view_sql(name, data_dir))
    except (duckdb.Error, OSError) as exc:
        raise LoadError(f"Falha ao atualizar as views em {db_path}") from exc

    logger.info("Views do DuckDB atualizadas: %s", ", ".join(available), extra={"path": db_path})
    return available


def open_catalog(data_dir: Path, endpoints: Iterable[str]) -> duckdb.DuckDBPyConnection:
    """Abre um DuckDB em memória com as views dos endpoints pedidos.

    Serve para leitura (dashboard): não abre o arquivo `f1.duckdb`, então não disputa o
    lock com o pipeline. Datas com fuso são devolvidas em UTC.

    Args:
        data_dir: Diretório raiz dos dados.
        endpoints: Endpoints a publicar; os que não têm arquivos ficam sem view.

    Returns:
        Conexão aberta; quem chama deve fechá-la.

    Raises:
        ValueError: Se algum endpoint não fizer parte do MVP.
        LoadError: Se o DuckDB falhar ao criar as views.
    """
    names = list(endpoints)
    unknown = [name for name in names if name not in ENDPOINTS]
    if unknown:
        raise ValueError(f"Endpoints desconhecidos: {unknown}")

    con = duckdb.connect()
    try:
        con.execute("SET TimeZone = 'UTC'")
        for name in names:
            if any((data_dir / name).rglob("*.parquet")):
                con.execute(_view_sql(name, data_dir))
    except duckdb.Error as exc:
        con.close()
        raise LoadError(f"Falha ao ler os Parquet de {data_dir}") from exc
    return con
