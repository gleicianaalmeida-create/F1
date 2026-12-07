import duckdb
import polars as pl
import pytest

from f1.exceptions import LoadError
from f1.load.duckdb_catalog import open_catalog, refresh_views
from f1.load.writer import Partition, write_parquet


@pytest.fixture
def data_dir(tmp_path):
    root = tmp_path / "data"
    write_parquet(
        pl.DataFrame({"session_key": [1, 1], "lap_number": [1, 2]}),
        "laps",
        Partition(2023, "session_key", 1),
        root,
    )
    write_parquet(
        pl.DataFrame({"session_key": [2], "lap_number": [1], "st_speed": [300]}),
        "laps",
        Partition(2024, "session_key", 2),
        root,
    )
    return root


def test_refresh_views_creates_view_per_endpoint_with_data(tmp_path, data_dir):
    db_path = tmp_path / "f1.duckdb"

    views = refresh_views(db_path, data_dir)

    assert views == ["laps"]
    with duckdb.connect(str(db_path), read_only=True) as con:
        rows = con.sql(
            "SELECT year, session_key, lap_number, st_speed FROM laps ORDER BY ALL"
        ).fetchall()
    assert rows == [(2023, 1, 1, None), (2023, 1, 2, None), (2024, 2, 1, 300)]


def test_refresh_views_is_idempotent(tmp_path, data_dir):
    db_path = tmp_path / "f1.duckdb"
    refresh_views(db_path, data_dir)

    assert refresh_views(db_path, data_dir) == ["laps"]


def test_refresh_views_without_data_returns_empty(tmp_path):
    db_path = tmp_path / "f1.duckdb"

    assert refresh_views(db_path, tmp_path / "vazio") == []
    assert not db_path.exists()


def test_refresh_views_rejects_unknown_endpoint(tmp_path):
    with pytest.raises(ValueError, match="car_data"):
        refresh_views(tmp_path / "f1.duckdb", tmp_path, ["car_data"])


def test_refresh_views_wraps_duckdb_errors(tmp_path, data_dir, mocker):
    mocker.patch("f1.load.duckdb_catalog.duckdb.connect", side_effect=duckdb.IOException("lock"))

    with pytest.raises(LoadError):
        refresh_views(tmp_path / "f1.duckdb", data_dir)


def test_open_catalog_reads_in_memory_and_skips_missing_endpoints(data_dir):
    with open_catalog(data_dir, ["laps", "pit"]) as con:
        assert con.execute("SHOW TABLES").fetchall() == [("laps",)]
        assert con.execute("SELECT count(*) FROM laps").fetchone() == (3,)


def test_open_catalog_rejects_unknown_endpoint(data_dir):
    with pytest.raises(ValueError, match="car_data"):
        open_catalog(data_dir, ["car_data"])
