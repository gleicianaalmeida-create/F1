"""Schemas polars de cada endpoint do MVP, com tipos explícitos.

Colunas `Datetime` são convertidas de texto ISO 8601 para UTC. Campos que a API não
envia viram colunas nulas; campos que o schema não lista são descartados.
"""

import polars as pl

type Schema = dict[str, pl.DataType]

UTC_DATETIME = pl.Datetime(time_unit="us", time_zone="UTC")
"""Tipo usado em todas as colunas de data e hora."""

MEETINGS_SCHEMA: Schema = {
    "meeting_key": pl.Int64(),
    "meeting_name": pl.String(),
    "meeting_official_name": pl.String(),
    "year": pl.Int64(),
    "date_start": UTC_DATETIME,
    "date_end": UTC_DATETIME,
    "gmt_offset": pl.String(),
    "is_cancelled": pl.Boolean(),
    "location": pl.String(),
    "country_key": pl.Int64(),
    "country_code": pl.String(),
    "country_name": pl.String(),
    "country_flag": pl.String(),
    "circuit_key": pl.Int64(),
    "circuit_short_name": pl.String(),
    "circuit_type": pl.String(),
    "circuit_image": pl.String(),
    "circuit_info_url": pl.String(),
}

SESSIONS_SCHEMA: Schema = {
    "session_key": pl.Int64(),
    "meeting_key": pl.Int64(),
    "session_name": pl.String(),
    "session_type": pl.String(),
    "year": pl.Int64(),
    "date_start": UTC_DATETIME,
    "date_end": UTC_DATETIME,
    "gmt_offset": pl.String(),
    "is_cancelled": pl.Boolean(),
    "location": pl.String(),
    "country_key": pl.Int64(),
    "country_code": pl.String(),
    "country_name": pl.String(),
    "circuit_key": pl.Int64(),
    "circuit_short_name": pl.String(),
}

DRIVERS_SCHEMA: Schema = {
    "meeting_key": pl.Int64(),
    "session_key": pl.Int64(),
    "driver_number": pl.Int64(),
    "first_name": pl.String(),
    "last_name": pl.String(),
    "full_name": pl.String(),
    "broadcast_name": pl.String(),
    "name_acronym": pl.String(),
    "team_name": pl.String(),
    "team_colour": pl.String(),
    "headshot_url": pl.String(),
}

LAPS_SCHEMA: Schema = {
    "meeting_key": pl.Int64(),
    "session_key": pl.Int64(),
    "driver_number": pl.Int64(),
    "lap_number": pl.Int64(),
    "date_start": UTC_DATETIME,
    "lap_duration": pl.Float64(),
    "duration_sector_1": pl.Float64(),
    "duration_sector_2": pl.Float64(),
    "duration_sector_3": pl.Float64(),
    "i1_speed": pl.Int64(),
    "i2_speed": pl.Int64(),
    "st_speed": pl.Int64(),
    "is_pit_out_lap": pl.Boolean(),
    "segments_sector_1": pl.List(pl.Int64()),
    "segments_sector_2": pl.List(pl.Int64()),
    "segments_sector_3": pl.List(pl.Int64()),
}

PIT_SCHEMA: Schema = {
    "meeting_key": pl.Int64(),
    "session_key": pl.Int64(),
    "driver_number": pl.Int64(),
    "date": UTC_DATETIME,
    "lap_number": pl.Int64(),
    "lane_duration": pl.Float64(),
    "stop_duration": pl.Float64(),
}

STINTS_SCHEMA: Schema = {
    "meeting_key": pl.Int64(),
    "session_key": pl.Int64(),
    "driver_number": pl.Int64(),
    "stint_number": pl.Int64(),
    "compound": pl.String(),
    "lap_start": pl.Int64(),
    "lap_end": pl.Int64(),
    "tyre_age_at_start": pl.Int64(),
}

SESSION_RESULT_SCHEMA: Schema = {
    "meeting_key": pl.Int64(),
    "session_key": pl.Int64(),
    "driver_number": pl.Int64(),
    "position": pl.Int64(),
    "qualifying_phase": pl.Int64(),
    "duration": pl.Float64(),
    "gap_to_leader": pl.Float64(),
    "laps_behind": pl.Int64(),
    "number_of_laps": pl.Int64(),
    "dnf": pl.Boolean(),
    "dns": pl.Boolean(),
    "dsq": pl.Boolean(),
}

STARTING_GRID_SCHEMA: Schema = {
    "meeting_key": pl.Int64(),
    "session_key": pl.Int64(),
    "driver_number": pl.Int64(),
    "position": pl.Int64(),
    "lap_duration": pl.Float64(),
}

WEATHER_SCHEMA: Schema = {
    "meeting_key": pl.Int64(),
    "session_key": pl.Int64(),
    "date": UTC_DATETIME,
    "air_temperature": pl.Float64(),
    "track_temperature": pl.Float64(),
    "humidity": pl.Float64(),
    "pressure": pl.Float64(),
    "rainfall": pl.Boolean(),
    "wind_speed": pl.Float64(),
    "wind_direction": pl.Int64(),
}

SCHEMAS: dict[str, Schema] = {
    "meetings": MEETINGS_SCHEMA,
    "sessions": SESSIONS_SCHEMA,
    "drivers": DRIVERS_SCHEMA,
    "laps": LAPS_SCHEMA,
    "pit": PIT_SCHEMA,
    "stints": STINTS_SCHEMA,
    "session_result": SESSION_RESULT_SCHEMA,
    "starting_grid": STARTING_GRID_SCHEMA,
    "weather": WEATHER_SCHEMA,
}
"""Schema de cada endpoint do MVP, indexado pelo nome do endpoint."""
