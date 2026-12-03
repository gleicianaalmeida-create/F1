import polars as pl
import pytest

from f1.exceptions import LoadError
from f1.load.writer import Partition, partition_path, write_parquet

PARTITION = Partition(year=2024, key="session_key", value=9472)


def test_partition_path_layout(tmp_path):
    assert partition_path(tmp_path, "laps", PARTITION) == (
        tmp_path / "laps" / "year=2024" / "session_key=9472.parquet"
    )


def test_partition_path_rejects_unknown_endpoint(tmp_path):
    with pytest.raises(ValueError, match="car_data"):
        partition_path(tmp_path, "car_data", PARTITION)


def test_write_parquet_writes_readable_file(tmp_path):
    df = pl.DataFrame({"session_key": [9472], "lap_number": [1]})

    path = write_parquet(df, "laps", PARTITION, tmp_path)

    assert path.exists()
    assert pl.read_parquet(path).equals(df)


def test_write_parquet_overwrites_partition_idempotently(tmp_path):
    write_parquet(pl.DataFrame({"lap_number": [1, 2, 3]}), "laps", PARTITION, tmp_path)
    path = write_parquet(pl.DataFrame({"lap_number": [1, 2]}), "laps", PARTITION, tmp_path)

    assert pl.read_parquet(path)["lap_number"].to_list() == [1, 2]
    assert sorted(p.name for p in path.parent.iterdir()) == ["session_key=9472.parquet"]


def test_write_parquet_wraps_errors_and_cleans_temp_file(tmp_path, mocker):
    mocker.patch("f1.load.writer.os.replace", side_effect=PermissionError("bloqueado"))

    with pytest.raises(LoadError) as info:
        write_parquet(pl.DataFrame({"a": [1]}), "laps", PARTITION, tmp_path)

    assert isinstance(info.value.__cause__, PermissionError)
    assert list((tmp_path / "laps" / "year=2024").iterdir()) == []
