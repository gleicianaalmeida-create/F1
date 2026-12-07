"""Data lake mínimo em `tmp_path`: dois GPs de 2024, com sprint só no segundo."""

from datetime import UTC, datetime
from pathlib import Path

import polars as pl
import pytest

from f1.load.writer import Partition, write_parquet
from f1.transform.schemas import SCHEMAS

YEAR = 2024
MEETINGS = {1: "Bahrain Grand Prix", 2: "Miami Grand Prix"}
# session_key: (meeting_key, session_name, dia de março)
SESSIONS = {
    10: (1, "Qualifying", 1),
    11: (1, "Race", 2),
    20: (2, "Sprint", 8),
    21: (2, "Race", 9),
}
DRIVERS = {1: ("Max VERSTAPPEN", "VER", "Red Bull"), 4: ("Lando NORRIS", "NOR", "McLaren")}


def write(root: Path, endpoint: str, key: str, value: int, rows: list[dict]) -> None:
    df = pl.DataFrame(rows, schema=SCHEMAS[endpoint])
    write_parquet(df, endpoint, Partition(YEAR, key, value), root)


@pytest.fixture
def lake(tmp_path) -> Path:
    root = tmp_path / "data"
    for meeting, name in MEETINGS.items():
        start = datetime(YEAR, 3, 1 if meeting == 1 else 8, tzinfo=UTC)
        row = {"meeting_key": meeting, "meeting_name": name, "year": YEAR, "date_start": start}
        write(root, "meetings", "meeting_key", meeting, [row])
        sessions = [
            {
                "session_key": key,
                "meeting_key": meeting,
                "session_name": session_name,
                "year": YEAR,
                "date_start": datetime(YEAR, 3, day, 15, tzinfo=UTC),
                "is_cancelled": False,
                "country_name": "País",
                "circuit_short_name": f"Circuito {meeting}",
            }
            for key, (owner, session_name, day) in SESSIONS.items()
            if owner == meeting
        ]
        write(root, "sessions", "meeting_key", meeting, sessions)

    for key, (meeting, session_name, _) in SESSIONS.items():
        ids = {"meeting_key": meeting, "session_key": key}
        drivers = [
            ids
            | {
                "driver_number": number,
                "full_name": full_name,
                "name_acronym": acronym,
                "team_name": team,
                "team_colour": "3671C6",
            }
            for number, (full_name, acronym, team) in DRIVERS.items()
        ]
        write(root, "drivers", "session_key", key, drivers)

        # Verstappen vence tudo, menos a corrida do segundo GP.
        order = [4, 1] if key == 21 else [1, 4]
        phases = (1, 2, 3) if session_name == "Qualifying" else (None,)
        results = [
            ids
            | {
                "driver_number": number,
                "position": position,
                "qualifying_phase": phase,
                # Norris não marca tempo no Q3: vale o do Q2.
                "duration": None if (phase, number) == (3, 4) else 90.0 - (phase or 0),
                "gap_to_leader": float(position - 1),
                "number_of_laps": 3,
                "dnf": False,
                "dns": False,
                "dsq": False,
            }
            for position, number in enumerate(order, start=1)
            for phase in phases
        ]
        write(root, "session_result", "session_key", key, results)

        # Norris faz sempre a volta mais rápida; a primeira volta não tem tempo.
        laps = [
            ids
            | {
                "driver_number": number,
                "lap_number": lap,
                "lap_duration": None if lap == 1 else 80.0 + lap + (0 if number == 4 else 0.5),
                "is_pit_out_lap": False,
            }
            for number in DRIVERS
            for lap in (1, 2, 3)
        ]
        write(root, "laps", "session_key", key, laps)

    stint = {"driver_number": 1, "stint_number": 1, "lap_start": 1, "lap_end": 3}
    write(
        root,
        "stints",
        "session_key",
        21,
        [
            stint | {"session_key": 21, "compound": "SOFT"},
            stint | {"session_key": 21, "driver_number": 4, "compound": None},
        ],
    )
    write(
        root,
        "starting_grid",
        "session_key",
        10,
        [
            {"meeting_key": 1, "session_key": 10, "driver_number": 1, "position": 2},
            {"meeting_key": 1, "session_key": 10, "driver_number": 4, "position": 1},
        ],
    )
    # Sem arquivos de `pit` e `weather`, como em uma carga parcial do pipeline.
    return root
