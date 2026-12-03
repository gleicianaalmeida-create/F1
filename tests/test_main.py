import logging

import pytest

from f1.__main__ import build_parser, main
from f1.config.endpoints import SESSION_ENDPOINTS
from f1.exceptions import ExtractionError
from f1.pipelines.main_pipeline import PipelineSummary


@pytest.fixture(autouse=True)
def restore_root_logger():
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)


@pytest.fixture
def run_mock(mocker):
    return mocker.patch("f1.__main__.run", return_value=PipelineSummary())


def test_parser_defaults():
    args = build_parser().parse_args(["--year", "2024"])

    assert args.year == 2024
    assert args.meeting_key is None
    assert args.endpoint is None
    assert args.log_level == "INFO"


def test_main_runs_all_seasons_without_year(run_mock):
    assert main([]) == 0

    run_mock.assert_called_once_with(None, None, SESSION_ENDPOINTS)


def test_main_rejects_meeting_key_without_year(run_mock):
    with pytest.raises(SystemExit) as info:
        main(["--meeting-key", "1229"])

    assert info.value.code == 2
    run_mock.assert_not_called()


@pytest.mark.parametrize("year", ["2022", "abc"])
def test_parser_rejects_invalid_year(year, capsys):
    with pytest.raises(SystemExit) as info:
        build_parser().parse_args(["--year", year])

    assert info.value.code == 2
    assert "--year" in capsys.readouterr().err


def test_parser_rejects_unknown_endpoint():
    with pytest.raises(SystemExit):
        build_parser().parse_args(["--year", "2024", "--endpoint", "car_data"])


def test_main_runs_pipeline_with_all_endpoints_by_default(run_mock):
    assert main(["--year", "2024"]) == 0

    run_mock.assert_called_once_with(2024, None, SESSION_ENDPOINTS)


def test_main_passes_selected_endpoints_without_duplicates(run_mock):
    argv = [
        "--year",
        "2024",
        "--meeting-key",
        "1229",
        "--endpoint",
        "laps",
        "--endpoint",
        "pit",
        "--endpoint",
        "laps",
        "--log-level",
        "debug",
    ]

    assert main(argv) == 0

    run_mock.assert_called_once_with(2024, 1229, ("laps", "pit"))
    assert logging.getLogger().level == logging.DEBUG


def test_main_returns_1_when_there_are_partial_failures(run_mock):
    run_mock.return_value = PipelineSummary(failures=["laps session_key=1: erro"])

    assert main(["--year", "2024"]) == 1


@pytest.mark.parametrize("error", [ExtractionError("fora do ar"), ValueError("meeting_key")])
def test_main_returns_1_when_pipeline_fails(run_mock, error):
    run_mock.side_effect = error

    assert main(["--year", "2024"]) == 1
