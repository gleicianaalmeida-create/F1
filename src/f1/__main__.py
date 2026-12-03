"""CLI do pipeline: `poetry run python -m f1` (todas as temporadas) ou `--year 2024`."""

import argparse
import logging
from collections.abc import Sequence

from f1.config.endpoints import SESSION_ENDPOINTS
from f1.exceptions import F1Error
from f1.pipelines.main_pipeline import run, validate_year
from f1.utils.logging import configure_logging

logger = logging.getLogger(__name__)

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")


def _year(value: str) -> int:
    """Converte e valida o argumento `--year`.

    Args:
        value: Texto recebido na linha de comando.

    Returns:
        Ano válido.

    Raises:
        argparse.ArgumentTypeError: Se não for inteiro ou for anterior a 2023.
    """
    try:
        return validate_year(int(value))
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def build_parser() -> argparse.ArgumentParser:
    """Cria o parser de argumentos da CLI.

    Returns:
        Parser configurado.
    """
    parser = argparse.ArgumentParser(
        prog="python -m f1",
        description="Extrai dados históricos da OpenF1 para Parquet e DuckDB.",
    )
    parser.add_argument(
        "--year",
        type=_year,
        help="Temporada (2023 em diante). Padrão: todas as temporadas disponíveis na API.",
    )
    parser.add_argument("--meeting-key", type=int, help="Processa só este evento (exige --year).")
    parser.add_argument(
        "--endpoint",
        action="append",
        choices=SESSION_ENDPOINTS,
        help="Endpoint por sessão a extrair; repita para vários. Padrão: todos.",
    )
    parser.add_argument(
        "--log-level", default="INFO", choices=LOG_LEVELS, type=str.upper, help="Nível de log."
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Executa a CLI.

    Args:
        argv: Argumentos (sem o nome do programa). Padrão: `sys.argv[1:]`.

    Returns:
        Código de saída: 0 em sucesso, 1 se houve falhas.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.meeting_key is not None and args.year is None:
        parser.error("--meeting-key exige --year")
    configure_logging(args.log_level)
    endpoints = tuple(dict.fromkeys(args.endpoint)) if args.endpoint else SESSION_ENDPOINTS

    try:
        summary = run(args.year, args.meeting_key, endpoints)
    except ValueError as exc:
        # Erro de entrada (ex.: meeting_key inexistente): a mensagem basta, sem traceback.
        logger.error("Pipeline interrompido: %s", exc)
        return 1
    except F1Error:
        logger.exception("Pipeline interrompido")
        return 1

    logger.info(
        "Resumo: %d sessão(ões), %d arquivo(s), registros por endpoint: %s",
        summary.sessions,
        summary.files,
        dict(summary.records),
    )
    for failure in summary.failures:
        logger.error("Falha parcial: %s", failure)
    return 0 if summary.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
