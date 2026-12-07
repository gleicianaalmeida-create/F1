from datetime import date

import polars as pl
import pytest

from f1.app import queries
from f1.exceptions import LoadError
from f1.transform.standings import RESULT_SCHEMA


def test_fetch_years(lake, tmp_path):
    assert queries.fetch_years(lake) == [2024]
    assert queries.fetch_years(tmp_path / "vazio") == []


def test_fetch_results_has_one_row_per_driver_and_session(lake):
    results = queries.fetch_results(lake, 2024)

    assert dict(results.schema) == RESULT_SCHEMA
    assert results.height == 8
    assert results["session_key"].unique(maintain_order=True).to_list() == [10, 11, 20, 21]
    assert results["session_date"][0] == date(2024, 3, 1)
    assert results.filter(pl.col("has_fastest_lap"))["name_acronym"].unique().to_list() == ["NOR"]


def test_fetch_results_uses_last_timed_qualifying_phase(lake):
    qualifying = queries.fetch_results(lake, 2024).filter(pl.col("session_key") == 10)

    assert qualifying.select("name_acronym", "duration").rows() == [("VER", 87.0), ("NOR", 88.0)]


def test_fetch_results_for_year_without_data(lake):
    assert queries.fetch_results(lake, 2030).is_empty()


def test_fetch_calendar(lake):
    assert queries.fetch_calendar(lake, 2024) == {"Qualifying": 1, "Race": 2, "Sprint": 1}


def test_fetch_fastest_laps_ranks_per_circuit_and_skips_untimed(lake):
    laps = queries.fetch_fastest_laps(lake, 2024, "Race", 2)

    assert laps.select("circuit", "lap_rank", "full_name", "lap_number", "lap_duration").rows() == [
        ("Circuito 1", 1, "Lando NORRIS", 2, 82.0),
        ("Circuito 1", 2, "Max VERSTAPPEN", 2, 82.5),
        ("Circuito 2", 1, "Lando NORRIS", 2, 82.0),
        ("Circuito 2", 2, "Max VERSTAPPEN", 2, 82.5),
    ]


def test_fetch_grid_comes_from_qualifying_session(lake):
    assert dict(queries.fetch_grid(lake, 2024, 1, "Race").iter_rows()) == {1: 2, 4: 1}
    assert queries.fetch_grid(lake, 2024, 2, "Sprint").is_empty()


def test_fetch_summary_without_pit_and_weather_files(lake):
    assert queries.fetch_summary(lake, 2024, 11) == {
        "pit_stops": 0,
        "track_temperature": None,
        "rainfall": None,
    }


def test_fetch_inventory(lake):
    inventory = queries.fetch_inventory(lake)

    laps = inventory.row(by_predicate=pl.col("table") == "laps", named=True)
    assert (laps["year"], laps["files"], laps["rows"]) == (2024, 4, 24)
    assert laps["size_bytes"] > 0
    assert "pit" not in inventory["table"]


def test_fetch_preview_filters_by_meeting_and_rejects_unknown_table(lake):
    assert queries.fetch_preview(lake, "drivers", 2024, None).height == 8
    assert queries.fetch_preview(lake, "drivers", 2024, 1).height == 4
    with pytest.raises(ValueError, match="car_data"):
        queries.fetch_preview(lake, "car_data", 2024, None)


def test_corrupt_file_raises_load_error(lake):
    (lake / "laps" / "year=2024" / "session_key=99.parquet").write_bytes(b"lixo")

    with pytest.raises(LoadError):
        queries.fetch_laps(lake, 2024, 11)
