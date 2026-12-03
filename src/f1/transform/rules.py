"""Regras de transformação dos registros da OpenF1. Todas as funções são puras (sem I/O)."""

import logging
import re
from collections.abc import Iterable, Sequence
from typing import Any

import polars as pl

from f1.config.endpoints import ENDPOINTS, SESSION_RESULT
from f1.exceptions import TransformError
from f1.transform.schemas import SCHEMAS, Schema

logger = logging.getLogger(__name__)

type Record = dict[str, Any]

DATETIME_FORMAT = "%Y-%m-%dT%H:%M:%S%.f%:z"
"""Formato ISO 8601 da OpenF1; a fração de segundos é opcional."""

_LAPS_BEHIND = re.compile(r"\+\s*(\d+)\s*LAPS?", re.IGNORECASE)


def filter_active(records: Iterable[Record]) -> list[Record]:
    """Remove eventos ou sessões marcados como cancelados.

    Args:
        records: Registros de `meetings` ou `sessions`.

    Returns:
        Registros cujo `is_cancelled` não é verdadeiro.
    """
    return [record for record in records if not record.get("is_cancelled")]


def drop_deprecated_fields(records: Iterable[Record], fields: Sequence[str]) -> list[Record]:
    """Remove campos descontinuados pela API.

    Args:
        records: Registros brutos.
        fields: Nomes dos campos a remover (ex.: `country_code`, `pit_duration`).

    Returns:
        Cópias dos registros sem os campos informados.
    """
    return [{k: v for k, v in record.items() if k not in fields} for record in records]


def parse_gap(value: Any) -> tuple[float | None, int | None]:  # noqa: ANN401 - valor bruto da API (número, texto ou nulo)
    """Normaliza um valor de `gap_to_leader`.

    Args:
        value: Valor bruto: número de segundos, texto `"+N LAP(S)"` ou nulo.

    Returns:
        Tupla `(gap_em_segundos, voltas_atras)`:

        - número `12.3` → `(12.3, 0)`;
        - `"+1 LAP"` → `(None, 1)`;
        - nulo → `(None, None)`.

    Raises:
        TransformError: Se o valor não estiver em nenhum dos formatos conhecidos.
    """
    if value is None:
        return None, None
    if isinstance(value, bool):
        raise TransformError(f"gap_to_leader inesperado: {value!r}")
    if isinstance(value, int | float):
        return float(value), 0
    if isinstance(value, str):
        match = _LAPS_BEHIND.fullmatch(value.strip())
        if match:
            return None, int(match.group(1))
        try:
            return float(value), 0
        except ValueError as exc:
            raise TransformError(f"gap_to_leader inesperado: {value!r}") from exc
    raise TransformError(f"gap_to_leader inesperado: {value!r}")


def normalize_session_result(records: Iterable[Record]) -> list[Record]:
    """Normaliza `session_result`: explode a classificação e trata `gap_to_leader`.

    Na classificação, `duration` e `gap_to_leader` são arrays `[Q1, Q2, Q3]`; cada
    posição vira uma linha com `qualifying_phase` igual a 1, 2 ou 3. Nas outras
    sessões os valores são escalares e `qualifying_phase` fica nulo. O
    `gap_to_leader` é separado em segundos (`gap_to_leader`) e voltas (`laps_behind`).

    Args:
        records: Registros brutos de `session_result`.

    Returns:
        Registros normalizados, um por piloto e fase.

    Raises:
        TransformError: Se algum `gap_to_leader` estiver em formato desconhecido.
    """
    normalized: list[Record] = []
    for record in records:
        duration = record.get("duration")
        gap = record.get("gap_to_leader")
        if isinstance(duration, list) or isinstance(gap, list):
            durations = duration if isinstance(duration, list) else []
            gaps = gap if isinstance(gap, list) else []
            phases: list[tuple[int | None, Any, Any]] = [
                (
                    index + 1,
                    durations[index] if index < len(durations) else None,
                    gaps[index] if index < len(gaps) else None,
                )
                for index in range(max(len(durations), len(gaps)))
            ]
        else:
            phases = [(None, duration, gap)]

        for phase, phase_duration, phase_gap in phases:
            gap_seconds, laps_behind = parse_gap(phase_gap)
            normalized.append(
                {
                    **record,
                    "qualifying_phase": phase,
                    "duration": phase_duration,
                    "gap_to_leader": gap_seconds,
                    "laps_behind": laps_behind,
                }
            )
    return normalized


def _column_expr(name: str, dtype: pl.DataType, source: pl.Schema) -> pl.Expr:
    """Monta a expressão que converte uma coluna para o tipo do schema.

    Args:
        name: Nome da coluna.
        dtype: Tipo de destino.
        source: Schema inferido dos registros brutos.

    Returns:
        Expressão polars que produz a coluna tipada.
    """
    if name not in source:
        return pl.lit(None, dtype=dtype).alias(name)
    column = pl.col(name)
    if isinstance(dtype, pl.Datetime) and source[name] == pl.String:
        return column.str.to_datetime(
            format=DATETIME_FORMAT, time_unit=dtype.time_unit, time_zone=dtype.time_zone
        )
    return column.cast(dtype)


def to_dataframe(records: Sequence[Record], schema: Schema) -> pl.DataFrame:
    """Converte registros em um DataFrame com o schema informado.

    Colunas ausentes viram nulas, colunas fora do schema são descartadas e datas ISO
    8601 são convertidas para `Datetime` em UTC.

    Args:
        records: Registros (dicionários) de um endpoint.
        schema: Colunas e tipos de destino.

    Returns:
        DataFrame com exatamente as colunas do schema, na mesma ordem.

    Raises:
        TransformError: Se algum valor não puder ser convertido para o tipo esperado.
    """
    if not records:
        return pl.DataFrame(schema=schema)
    try:
        raw = pl.from_dicts(records, infer_schema_length=None)
        extra = sorted(set(raw.columns) - set(schema))
        if extra:
            logger.debug("Colunas fora do schema descartadas: %s", ", ".join(extra))
        return raw.select([_column_expr(name, dtype, raw.schema) for name, dtype in schema.items()])
    except (pl.exceptions.PolarsError, TypeError, ValueError) as exc:
        raise TransformError(f"Falha ao converter registros para o schema: {exc}") from exc


def deduplicate(df: pl.DataFrame, natural_key: Sequence[str]) -> pl.DataFrame:
    """Remove registros repetidos pela chave natural, mantendo a última ocorrência.

    Args:
        df: DataFrame tipado.
        natural_key: Colunas que identificam um registro.

    Returns:
        DataFrame sem duplicatas, na ordem em que as linhas mantidas aparecem.
    """
    return df.unique(subset=list(natural_key), keep="last", maintain_order=True)


def transform_records(endpoint: str, records: Sequence[Record]) -> pl.DataFrame:
    """Aplica todas as regras de um endpoint aos registros brutos.

    Args:
        endpoint: Nome do endpoint do MVP.
        records: Registros brutos da API.

    Returns:
        DataFrame tipado e sem duplicatas, pronto para a carga.

    Raises:
        ValueError: Se o endpoint não fizer parte do MVP.
        TransformError: Se os registros não puderem ser normalizados.
    """
    spec = ENDPOINTS.get(endpoint)
    if spec is None:
        raise ValueError(f"Endpoint desconhecido: {endpoint!r}")
    clean = drop_deprecated_fields(records, spec.deprecated_fields)
    if endpoint == SESSION_RESULT.name:
        clean = normalize_session_result(clean)
    df = to_dataframe(clean, SCHEMAS[endpoint])
    return deduplicate(df, spec.natural_key)
