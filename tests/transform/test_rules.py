from datetime import UTC, datetime

import polars as pl
import pytest

from f1.exceptions import TransformError
from f1.transform.rules import (
    deduplicate,
    drop_deprecated_fields,
    filter_active,
    normalize_session_result,
    parse_gap,
    to_dataframe,
    transform_records,
)
from f1.transform.schemas import LAPS_SCHEMA, SCHEMAS, UTC_DATETIME


def test_filter_active_drops_cancelled(meeting_payload):
    assert [m["meeting_key"] for m in filter_active(meeting_payload)] == [1229]


def test_drop_deprecated_fields_returns_copies():
    records = [{"driver_number": 1, "country_code": "NED"}]

    assert drop_deprecated_fields(records, ["country_code"]) == [{"driver_number": 1}]
    assert records == [{"driver_number": 1, "country_code": "NED"}]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, (None, None)),
        (0, (0.0, 0)),
        (12.345, (12.345, 0)),
        ("+1.5", (1.5, 0)),
        ("+1 LAP", (None, 1)),
        ("+2 LAPS", (None, 2)),
        (" +3 laps ", (None, 3)),
    ],
)
def test_parse_gap(value, expected):
    assert parse_gap(value) == expected


@pytest.mark.parametrize("value", ["DNF", True, [1.0]])
def test_parse_gap_rejects_unknown_formats(value):
    with pytest.raises(TransformError, match="gap_to_leader"):
        parse_gap(value)


def test_normalize_session_result_explodes_qualifying(qualifying_result_payload):
    rows = normalize_session_result(qualifying_result_payload)

    assert len(rows) == 6
    assert [(r["driver_number"], r["qualifying_phase"]) for r in rows[:4]] == [
        (1, 1),
        (1, 2),
        (1, 3),
        (2, 1),
    ]
    assert rows[1]["duration"] == 89.374
    assert rows[3]["gap_to_leader"] == 1.169
    assert rows[4]["duration"] is None
    assert rows[4]["laps_behind"] is None


def test_normalize_session_result_keeps_race_scalars(race_result_payload):
    rows = normalize_session_result(race_result_payload)

    assert [r["qualifying_phase"] for r in rows] == [None, None]
    assert (rows[0]["gap_to_leader"], rows[0]["laps_behind"]) == (0.0, 0)
    assert (rows[1]["gap_to_leader"], rows[1]["laps_behind"]) == (None, 1)


def test_normalize_session_result_pads_arrays_of_different_sizes():
    rows = normalize_session_result(
        [{"driver_number": 1, "duration": [90.0], "gap_to_leader": None}]
    )

    assert rows == [
        {
            "driver_number": 1,
            "qualifying_phase": 1,
            "duration": 90.0,
            "gap_to_leader": None,
            "laps_behind": None,
        }
    ]


def test_to_dataframe_empty_list_returns_typed_empty_frame():
    df = to_dataframe([], LAPS_SCHEMA)

    assert df.is_empty()
    assert df.schema == pl.Schema(LAPS_SCHEMA)


def test_to_dataframe_applies_schema(laps_payload):
    df = to_dataframe(laps_payload, LAPS_SCHEMA)

    assert df.schema == pl.Schema(LAPS_SCHEMA)
    assert df["date_start"].to_list() == [
        datetime(2024, 3, 2, 15, 3, 46, 966000, tzinfo=UTC),
        datetime(2024, 3, 2, 15, 5, 26, tzinfo=UTC),
    ]
    assert df["segments_sector_1"].to_list() == [None, [2049, 2051, 0]]
    assert df["duration_sector_1"].to_list() == [None, 32.1]


def test_to_dataframe_fills_missing_and_drops_unknown_columns():
    df = to_dataframe(
        [{"driver_number": 1, "novo_campo": "x"}],
        {"driver_number": pl.Int64(), "date": UTC_DATETIME},
    )

    assert df.columns == ["driver_number", "date"]
    assert df["date"].to_list() == [None]


def test_to_dataframe_converts_timezone_offsets_to_utc():
    df = to_dataframe([{"date": "2024-03-02T18:00:00+03:00"}], {"date": UTC_DATETIME})

    assert df["date"][0] == datetime(2024, 3, 2, 15, 0, tzinfo=UTC)


def test_to_dataframe_raises_transform_error_on_bad_values():
    with pytest.raises(TransformError):
        to_dataframe([{"lap_number": "primeira"}], {"lap_number": pl.Int64()})


def test_deduplicate_keeps_last_occurrence():
    df = pl.DataFrame({"k": [1, 2, 1], "v": ["a", "b", "c"]})

    assert deduplicate(df, ["k"]).rows() == [(2, "b"), (1, "c")]


def test_transform_records_session_result_qualifying(qualifying_result_payload):
    df = transform_records("session_result", qualifying_result_payload)

    assert df.schema == pl.Schema(SCHEMAS["session_result"])
    assert df.height == 6
    assert df.filter(pl.col("driver_number") == 1)["duration"].to_list() == [90.031, 89.374, 89.179]


def test_transform_records_drops_deprecated_and_duplicates():
    records = [
        {
            "session_key": 1,
            "driver_number": 44,
            "lap_number": 3,
            "date": "2024-03-02T15:00:00+00:00",
            "pit_duration": 22.0,
            "lane_duration": 22.0,
        },
        {
            "session_key": 1,
            "driver_number": 44,
            "lap_number": 3,
            "date": "2024-03-02T15:00:00+00:00",
            "pit_duration": 22.0,
            "lane_duration": 21.9,
        },
    ]

    df = transform_records("pit", records)

    assert "pit_duration" not in df.columns
    assert df["lane_duration"].to_list() == [21.9]
    assert df["stop_duration"].to_list() == [None]


def test_transform_records_weather_casts_rainfall_to_bool():
    df = transform_records(
        "weather", [{"session_key": 1, "date": "2024-03-02T15:00:00+00:00", "rainfall": 1}]
    )

    assert df["rainfall"].to_list() == [True]


def test_transform_records_rejects_unknown_endpoint():
    with pytest.raises(ValueError, match="car_data"):
        transform_records("car_data", [])
