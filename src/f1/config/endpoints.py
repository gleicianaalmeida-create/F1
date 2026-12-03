"""Constantes dos endpoints da OpenF1 cobertos pelo MVP."""

from dataclasses import dataclass

MIN_YEAR = 2023
"""Primeiro ano com dados históricos na OpenF1."""


@dataclass(frozen=True)
class EndpointSpec:
    """Metadados de um endpoint da OpenF1.

    Attributes:
        name: Nome do endpoint na API (também é o nome da tabela/view).
        partition_key: Coluna que nomeia o arquivo Parquet dentro de `year=<ano>/`.
        natural_key: Colunas que identificam um registro de forma única.
        deprecated_fields: Campos descontinuados pela API, removidos na transformação.
    """

    name: str
    partition_key: str
    natural_key: tuple[str, ...]
    deprecated_fields: tuple[str, ...] = ()


MEETINGS = EndpointSpec("meetings", "meeting_key", ("meeting_key",))
SESSIONS = EndpointSpec("sessions", "meeting_key", ("session_key",))
DRIVERS = EndpointSpec(
    "drivers", "session_key", ("session_key", "driver_number"), ("country_code",)
)
LAPS = EndpointSpec("laps", "session_key", ("session_key", "driver_number", "lap_number"))
PIT = EndpointSpec(
    "pit", "session_key", ("session_key", "driver_number", "date"), ("pit_duration",)
)
STINTS = EndpointSpec("stints", "session_key", ("session_key", "driver_number", "stint_number"))
SESSION_RESULT = EndpointSpec(
    "session_result", "session_key", ("session_key", "driver_number", "qualifying_phase")
)
STARTING_GRID = EndpointSpec("starting_grid", "session_key", ("session_key", "driver_number"))
WEATHER = EndpointSpec("weather", "session_key", ("session_key", "date"))

ENDPOINTS: dict[str, EndpointSpec] = {
    spec.name: spec
    for spec in (
        MEETINGS,
        SESSIONS,
        DRIVERS,
        LAPS,
        PIT,
        STINTS,
        SESSION_RESULT,
        STARTING_GRID,
        WEATHER,
    )
}
"""Todos os endpoints do MVP, indexados pelo nome."""

SESSION_ENDPOINTS: tuple[str, ...] = (
    DRIVERS.name,
    LAPS.name,
    PIT.name,
    STINTS.name,
    SESSION_RESULT.name,
    STARTING_GRID.name,
    WEATHER.name,
)
"""Endpoints extraídos sessão a sessão (filtro por `session_key`)."""
