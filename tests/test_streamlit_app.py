import polars as pl

from f1.streamlit_app import COLUMNS, circuit_label, driver_names, fastest_laps


def test_circuit_label():
    session = {"circuit_short_name": "Sakhir", "country_name": "Bahrain"}
    assert circuit_label(session) == "Sakhir — Bahrain"
    assert circuit_label({}) == "? — ?"


def test_driver_names_fallbacks():
    drivers = [
        {"driver_number": 1, "full_name": "Max VERSTAPPEN", "name_acronym": "VER"},
        {"driver_number": 44, "full_name": None, "name_acronym": "HAM"},
        {"driver_number": 99},
        {"full_name": "sem número"},
    ]
    assert driver_names(drivers) == {1: "Max VERSTAPPEN", 44: "HAM", 99: "#99"}


def test_fastest_laps_orders_limits_and_skips_untimed():
    laps = [
        {"driver_number": 1, "lap_number": 1, "lap_duration": None},
        {"driver_number": 1, "lap_number": 2, "lap_duration": 95.1234},
        {"driver_number": 44, "lap_number": 3, "lap_duration": 94.5},
        {"driver_number": 16, "lap_number": 4, "lap_duration": 96.0},
    ]
    table = fastest_laps(laps, {1: "Max", 44: "Lewis"}, limit=2)

    assert tuple(table.columns) == COLUMNS
    assert table.rows() == [(1, "Lewis", 3, 94.5), (2, "Max", 2, 95.123)]


def test_fastest_laps_empty_keeps_columns():
    table = fastest_laps([{"driver_number": 1, "lap_duration": None}], {}, limit=7)
    assert table.is_empty()
    assert table.schema["Tempo (s)"] == pl.Float64
