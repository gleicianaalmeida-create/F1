import polars as pl
import pytest

from f1.app import queries
from f1.app.tables import result_table, result_time


@pytest.mark.parametrize(
    ("changes", "text"),
    [
        ({"position": 1, "duration": 5504.742}, "1:31:44.742"),
        ({"gap_to_leader": 5.1234}, "+5.123 s"),
        ({"laps_behind": 1}, "+1 volta"),
        ({"laps_behind": 2}, "+2 voltas"),
        ({"dnf": True}, "Abandonou"),
        ({"dns": True}, "Não largou"),
        ({"dsq": True, "dnf": True}, "Desclassificado"),
        ({"session_name": "Qualifying", "duration": 88.5}, "1:28.500"),
        ({}, "—"),
    ],
)
def test_result_time(changes, text):
    row = {
        "session_name": "Race",
        "position": 2,
        "duration": None,
        "gap_to_leader": None,
        "laps_behind": None,
        "dnf": False,
        "dns": False,
        "dsq": False,
    }
    assert result_time(row | changes) == text


def test_result_table_hides_points_in_qualifying(lake):
    results = queries.fetch_results(lake, 2024)

    race = result_table(results.filter(pl.col("session_key") == 21))
    qualifying = result_table(results.filter(pl.col("session_key") == 10))

    assert race["Pontos"].to_list() == [26, 18]
    assert "Pontos" not in qualifying.columns
