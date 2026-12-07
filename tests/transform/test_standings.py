from datetime import date

import polars as pl
import pytest

from f1.transform.standings import (
    RESULT_SCHEMA,
    add_points,
    driver_standings,
    team_standings,
    until_meeting,
    winners,
)


def make_results(*rows: dict) -> pl.DataFrame:
    base = dict.fromkeys(RESULT_SCHEMA) | {
        "year": 2025,
        "session_key": 1,
        "meeting_key": 1,
        "session_name": "Race",
        "session_date": date(2025, 3, 1),
        "has_fastest_lap": False,
    }
    return pl.DataFrame([base | row for row in rows], schema=RESULT_SCHEMA)


@pytest.mark.parametrize(
    ("row", "points"),
    [
        ({"position": 1}, 25),
        ({"position": 10}, 1),
        ({"position": 11}, 0),
        ({"position": None}, 0),
        ({"position": 1, "session_name": "Sprint"}, 8),
        ({"position": 9, "session_name": "Sprint"}, 0),
        ({"position": 1, "session_name": "Qualifying"}, 0),
        ({"position": 1, "year": 2024, "has_fastest_lap": True}, 26),
        ({"position": 11, "year": 2024, "has_fastest_lap": True}, 0),
        ({"position": 1, "year": 2025, "has_fastest_lap": True}, 25),
        ({"position": 1, "year": 2024, "has_fastest_lap": True, "session_name": "Sprint"}, 8),
    ],
)
def test_add_points(row, points):
    assert add_points(make_results(row))["points"].to_list() == [points]


@pytest.fixture
def season():
    a = {"full_name": "Ana", "name_acronym": "ANA", "driver_number": 1}
    b = {"full_name": "Bia", "name_acronym": "BIA", "driver_number": 2}
    gp2 = {"session_key": 3, "meeting_key": 2, "session_date": date(2025, 4, 1)}
    sprint = {"session_key": 2, "session_name": "Sprint", "session_date": date(2025, 2, 28)}
    return make_results(
        a | sprint | {"team_name": "X", "position": 2},
        b | sprint | {"team_name": "Y", "position": 1},
        a | {"team_name": "X", "position": 1},
        b | {"team_name": "Y", "position": 2},
        # Ana troca de equipe e de número no segundo GP.
        a | gp2 | {"team_name": "Y", "driver_number": 50, "position": 2},
        b | gp2 | {"team_name": "Y", "position": 1},
    )


def test_driver_standings_groups_by_name_and_uses_last_team(season):
    table = driver_standings(season)

    assert table.select("rank", "name_acronym", "team_name", "points", "wins").rows() == [
        (1, "BIA", "Y", 51, 1),
        (2, "ANA", "Y", 50, 1),
    ]


def test_driver_standings_without_sprints(season):
    assert driver_standings(season, include_sprints=False)["points"].to_list() == [43, 43]


def test_team_standings_credits_team_of_each_session(season):
    table = team_standings(season)

    assert table.select("team_name", "points").rows() == [("Y", 69), ("X", 32)]


def test_standings_break_ties_by_wins():
    results = make_results(
        {"full_name": "Ana", "position": 2, "session_key": 1},
        {"full_name": "Ana", "position": 6, "session_key": 2},
        {"full_name": "Ana", "position": 10, "session_key": 3},
        {"full_name": "Bia", "position": 1, "session_key": 1},
        {"full_name": "Bia", "position": 9, "session_key": 2},
    )

    assert driver_standings(results).select("full_name", "points").rows() == [
        ("Bia", 27),
        ("Ana", 27),
    ]


def test_until_meeting(season):
    assert until_meeting(season, None).height == 6
    assert until_meeting(season, 1)["meeting_key"].unique().to_list() == [1]
    assert until_meeting(season, 2).height == 6


def test_winners_by_session_type(season):
    assert winners(season, "Race")["full_name"].to_list() == ["Ana", "Bia"]
    assert winners(season, "Sprint")["full_name"].to_list() == ["Bia"]
    assert winners(season, "Qualifying").is_empty()
