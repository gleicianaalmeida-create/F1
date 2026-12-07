import polars as pl

from f1.app import charts, queries
from f1.transform.standings import driver_standings


def test_points_figure_is_horizontal_and_colored_by_team(lake):
    standings = driver_standings(queries.fetch_results(lake, 2024))
    bar = charts.points_figure(standings).data[0]

    assert bar.orientation == "h"
    assert list(bar.y) == ["NOR · McLaren", "VER · Red Bull"]
    assert list(bar.x) == standings["points"].to_list()
    assert set(bar.marker.color) == {"#3671C6"}


def test_tyre_figure_groups_unknown_compounds(lake):
    results = queries.fetch_results(lake, 2024).filter(pl.col("session_key") == 21)
    fig = charts.tyre_figure(queries.fetch_stints(lake, 2024, 21), results)

    assert [trace.name for trace in fig.data] == ["Macio", "Desconhecido"]


def test_pace_figure_dashes_teammate_and_leaves_gaps():
    laps = pl.DataFrame(
        {
            "driver_number": [1, 1, 1, 2],
            "lap_number": [1, 2, 3, 1],
            "lap_duration": [80.0, 120.0, 81.0, 80.5],
            "is_pit_out_lap": [False] * 4,
        }
    )
    drivers = pl.DataFrame(
        {
            "driver_number": [1, 2, 3],
            "name_acronym": ["ANA", "BIA", "CAI"],
            "team_name": ["X", "X", "Y"],
            "team_colour": ["ff0000", "ff0000", None],
        }
    )
    fig = charts.pace_figure(laps, drivers)

    assert [(t.name, t.line.dash) for t in fig.data] == [("ANA", "solid"), ("BIA", "dash")]
    assert list(fig.data[0].y) == [80.0, None, 81.0]


def test_team_color_fallback():
    assert charts.team_color("3671C6") == "#3671C6"
    assert charts.team_color(None) == charts.FALLBACK_COLOR
