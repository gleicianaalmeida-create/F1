"""Fixtures compartilhadas: payloads de exemplo da OpenF1 e configurações isoladas."""

from pathlib import Path

import pytest

from f1.config.settings import Settings

BASE_URL = "https://api.test/v1"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        openf1_base_url=BASE_URL,
        f1_data_dir=tmp_path / "data",
        f1_duckdb_path=tmp_path / "data" / "f1.duckdb",
        http_timeout=5,
        http_max_retries=2,
        request_interval_seconds=0,
    )


@pytest.fixture
def meeting_payload() -> list[dict]:
    return [
        {
            "meeting_key": 1229,
            "meeting_name": "Bahrain Grand Prix",
            "meeting_official_name": "FORMULA 1 GULF AIR BAHRAIN GRAND PRIX 2024",
            "year": 2024,
            "date_start": "2024-02-29T11:30:00+00:00",
            "date_end": "2024-03-02T17:00:00+00:00",
            "gmt_offset": "03:00:00",
            "is_cancelled": False,
            "location": "Sakhir",
            "country_key": 36,
            "country_code": "BRN",
            "country_name": "Bahrain",
            "circuit_key": 63,
            "circuit_short_name": "Sakhir",
            "circuit_type": "Permanent",
        },
        {
            "meeting_key": 1230,
            "meeting_name": "Cancelled Grand Prix",
            "year": 2024,
            "date_start": "2024-03-07T11:30:00+00:00",
            "is_cancelled": True,
        },
    ]


@pytest.fixture
def session_payload() -> list[dict]:
    return [
        {
            "session_key": 9472,
            "meeting_key": 1229,
            "session_name": "Race",
            "session_type": "Race",
            "year": 2024,
            "date_start": "2024-03-02T15:00:00+00:00",
            "date_end": "2024-03-02T17:00:00+00:00",
            "gmt_offset": "03:00:00",
            "is_cancelled": False,
        },
        {
            "session_key": 9999,
            "meeting_key": 1229,
            "session_name": "Sprint",
            "session_type": "Race",
            "year": 2024,
            "date_start": "2024-03-01T15:00:00+00:00",
            "is_cancelled": True,
        },
    ]


@pytest.fixture
def laps_payload() -> list[dict]:
    return [
        {
            "meeting_key": 1229,
            "session_key": 9472,
            "driver_number": 1,
            "lap_number": 1,
            "date_start": "2024-03-02T15:03:46.966000+00:00",
            "lap_duration": 99.019,
            "duration_sector_1": None,
            "duration_sector_2": 41.2,
            "duration_sector_3": 22.1,
            "i1_speed": 290,
            "i2_speed": 251,
            "st_speed": 280,
            "is_pit_out_lap": False,
            "segments_sector_1": None,
            "segments_sector_2": None,
            "segments_sector_3": None,
        },
        {
            "meeting_key": 1229,
            "session_key": 9472,
            "driver_number": 1,
            "lap_number": 2,
            "date_start": "2024-03-02T15:05:26+00:00",
            "lap_duration": 97.284,
            "duration_sector_1": 32.1,
            "duration_sector_2": 42.0,
            "duration_sector_3": 23.184,
            "i1_speed": 288,
            "i2_speed": None,
            "st_speed": 300,
            "is_pit_out_lap": False,
            "segments_sector_1": [2049, 2051, 0],
            "segments_sector_2": None,
            "segments_sector_3": None,
        },
    ]


@pytest.fixture
def qualifying_result_payload() -> list[dict]:
    return [
        {
            "meeting_key": 1229,
            "session_key": 9468,
            "driver_number": 1,
            "position": 1,
            "duration": [90.031, 89.374, 89.179],
            "gap_to_leader": [0, 0, 0],
            "number_of_laps": 21,
            "dnf": False,
            "dns": False,
            "dsq": False,
        },
        {
            "meeting_key": 1229,
            "session_key": 9468,
            "driver_number": 2,
            "position": 18,
            "duration": [91.2, None, None],
            "gap_to_leader": [1.169, None, None],
            "number_of_laps": 9,
            "dnf": False,
            "dns": False,
            "dsq": False,
        },
    ]


@pytest.fixture
def race_result_payload() -> list[dict]:
    return [
        {
            "meeting_key": 1229,
            "session_key": 9472,
            "driver_number": 1,
            "position": 1,
            "duration": 5504.742,
            "gap_to_leader": 0,
            "number_of_laps": 57,
            "dnf": False,
            "dns": False,
            "dsq": False,
        },
        {
            "meeting_key": 1229,
            "session_key": 9472,
            "driver_number": 2,
            "position": 19,
            "duration": None,
            "gap_to_leader": "+1 LAP",
            "number_of_laps": 56,
            "dnf": False,
            "dns": False,
            "dsq": False,
        },
    ]
