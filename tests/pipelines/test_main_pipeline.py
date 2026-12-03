import duckdb
import pytest

from f1.exceptions import ExtractionError
from f1.pipelines.main_pipeline import run, validate_year


@pytest.fixture
def api(mocker, meeting_payload, session_payload, laps_payload, race_result_payload):
    """Cliente falso: responde por endpoint, sem rede."""
    responses = {
        "meetings": meeting_payload,
        "sessions": session_payload,
        "laps": laps_payload,
        "session_result": race_result_payload,
    }
    client = mocker.Mock()
    client.get.side_effect = lambda endpoint, **_: responses.get(endpoint, [])
    return client


def test_validate_year_rejects_years_before_2023():
    with pytest.raises(ValueError, match="2023"):
        validate_year(2022)
    assert validate_year(2023) == 2023


def test_run_extracts_transforms_and_loads(api, settings):
    summary = run(2024, settings=settings, client=api)

    assert summary.ok
    assert summary.sessions == 1
    assert dict(summary.records) == {"meetings": 1, "sessions": 1, "laps": 2, "session_result": 2}
    assert summary.files == 4
    assert summary.views == ["meetings", "sessions", "laps", "session_result"]

    called = [(c.args[0], c.kwargs) for c in api.get.call_args_list]
    assert ("meetings", {"year": 2024}) in called
    assert ("sessions", {"meeting_key": 1229}) in called
    assert ("sessions", {"meeting_key": 1230}) not in called  # evento cancelado
    assert ("laps", {"session_key": 9999}) not in called  # sessão cancelada

    data = settings.f1_data_dir
    assert (data / "laps" / "year=2024" / "session_key=9472.parquet").exists()
    assert (data / "meetings" / "year=2024" / "meeting_key=1229.parquet").exists()
    assert not (data / "pit").exists()  # sem registros, sem arquivo

    with duckdb.connect(str(settings.f1_duckdb_path), read_only=True) as con:
        assert con.execute("SELECT count(*) FROM laps WHERE year = 2024").fetchone() == (2,)
        assert con.execute(
            "SELECT laps_behind FROM session_result WHERE driver_number = 2"
        ).fetchone() == (1,)


def test_run_without_year_processes_all_available_seasons(api, settings, mocker):
    mocker.patch("f1.pipelines.main_pipeline.date").today.return_value.year = 2024

    def get(endpoint, **filters):
        if endpoint == "meetings":
            assert filters == {}
            return [
                {"meeting_key": 1, "year": 2023},
                {"meeting_key": 2, "year": 2024},
                {"meeting_key": 3, "year": 2025},  # temporada futura: só calendário
            ]
        if endpoint == "sessions":
            key = filters["meeting_key"]
            return [{"session_key": key * 10, "meeting_key": key}]
        return []

    api.get.side_effect = get

    summary = run(settings=settings, client=api, endpoints=["laps"])

    assert summary.ok
    assert summary.sessions == 2
    data = settings.f1_data_dir
    assert (data / "meetings" / "year=2023" / "meeting_key=1.parquet").exists()
    assert (data / "meetings" / "year=2024" / "meeting_key=2.parquet").exists()
    assert not (data / "meetings" / "year=2025").exists()
    assert ("sessions", {"meeting_key": 3}) not in [
        (c.args[0], c.kwargs) for c in api.get.call_args_list
    ]


def test_run_rejects_meeting_key_without_year(api, settings):
    with pytest.raises(ValueError, match="meeting_key"):
        run(meeting_key=1229, settings=settings, client=api)
    api.get.assert_not_called()


def test_run_is_idempotent(api, settings):
    run(2024, settings=settings, client=api)
    run(2024, settings=settings, client=api)

    with duckdb.connect(str(settings.f1_duckdb_path), read_only=True) as con:
        assert con.execute("SELECT count(*) FROM laps").fetchone() == (2,)


def test_run_limits_to_selected_endpoints(api, settings):
    summary = run(2024, settings=settings, client=api, endpoints=["laps"])

    endpoints_called = {c.args[0] for c in api.get.call_args_list}
    assert endpoints_called == {"meetings", "sessions", "laps"}
    assert summary.records["laps"] == 2


def test_run_filters_meeting_key(api, settings):
    summary = run(2024, meeting_key=1229, settings=settings, client=api, endpoints=["laps"])

    assert summary.ok


def test_run_raises_for_unknown_meeting_key(api, settings):
    with pytest.raises(ValueError, match="4242"):
        run(2024, meeting_key=4242, settings=settings, client=api)


def test_run_rejects_invalid_endpoint(api, settings):
    with pytest.raises(ValueError, match="car_data"):
        run(2024, settings=settings, client=api, endpoints=["car_data"])
    api.get.assert_not_called()


def test_run_continues_after_endpoint_failure(api, settings, laps_payload):
    def get(endpoint, **filters):
        if endpoint == "laps":
            raise ExtractionError("falhou")
        return {
            "meetings": [{"meeting_key": 1229, "year": 2024}],
            "sessions": [{"session_key": 9472, "meeting_key": 1229}],
        }.get(endpoint, [])

    api.get.side_effect = get

    summary = run(2024, settings=settings, client=api, endpoints=["laps", "pit"])

    assert not summary.ok
    assert summary.failures == ["laps session_key=9472: falhou"]
    assert any(c.args[0] == "pit" for c in api.get.call_args_list)


def test_run_records_meeting_failure_and_continues(api, settings):
    def get(endpoint, **filters):
        if endpoint == "meetings":
            return [{"meeting_key": 1, "year": 2024}, {"meeting_key": 2, "year": 2024}]
        if endpoint == "sessions" and filters["meeting_key"] == 1:
            raise ExtractionError("indisponível")
        return []

    api.get.side_effect = get

    summary = run(2024, settings=settings, client=api)

    assert summary.failures == ["meeting_key=1: indisponível"]
    assert summary.records["meetings"] == 2


def test_run_propagates_meetings_extraction_error(api, settings):
    api.get.side_effect = ExtractionError("fora do ar")

    with pytest.raises(ExtractionError):
        run(2024, settings=settings, client=api)


def test_run_builds_client_from_settings(settings, mocker):
    client_cls = mocker.patch("f1.pipelines.main_pipeline.OpenF1Client")
    client = client_cls.return_value.__enter__.return_value
    client.get.return_value = []

    run(2024, settings=settings)

    client_cls.assert_called_once_with(
        settings.openf1_base_url, timeout=5.0, max_retries=2, request_interval=0.0
    )
    client_cls.return_value.__exit__.assert_called_once()
