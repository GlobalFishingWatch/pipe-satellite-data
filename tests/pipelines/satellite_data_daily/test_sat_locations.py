import json

from datetime import datetime
from pathlib import Path

import pytest

import pipe_satellite_data

from pipe_satellite_data.pipelines.satellite_data_daily import sat_locations
from pipe_satellite_data.pipelines.satellite_data_daily.config import DEFAULT_SCHEMA_DIR
from pipe_satellite_data.pipelines.satellite_data_daily.sat_locations import (
    SatLocations,
    split_gcs_uri,
)


def test_split_gcs_uri():
    assert split_gcs_uri("gs://bucket/some/prefix") == ("bucket", "some/prefix")


def test_split_gcs_uri_without_prefix():
    assert split_gcs_uri("gs://bucket") == ("bucket", "")


def test_package_ships_the_satellite_location_schema():
    import pipe_satellite_data

    schema = Path(pipe_satellite_data.__file__).parent / "assets" / "sat_location.schema.json"

    fields = [field["name"] for field in json.loads(schema.read_text())]

    assert fields == ["norad_id", "lat", "lon", "timestamp", "altitude"]


def test_store_loads_into_the_partition_of_the_processed_date(tmp_path, monkeypatch, mocker):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "download").mkdir()

    mocker.patch.object(sat_locations.storage, "Client")
    bq_client = mocker.patch.object(sat_locations.bigquery, "Client").return_value

    schema_dir = Path(pipe_satellite_data.__file__).parent / "assets"
    destination = SatLocations(
        space_track_user="user",
        space_track_password="password",
        destination_bucket="gs://bucket/prefix",
        destination_sat_locations="project.dataset.table",
        schema_directory=str(schema_dir),
        bq_project="project",
        labels={"environment": "test"},
    )
    destination.str_date = "20200320"

    destination.store(
        records=[{"norad_id": 1, "lat": 0.0, "lon": 0.0, "timestamp": 1584662400, "altitude": 1}],
        filename="download/satellite_locations_20200320.json",
        destination_table="project.dataset.table",
        schema=str(schema_dir / "sat_location.schema.json"),
    )

    uri, table_id = bq_client.load_table_from_uri.call_args.args
    job_config = bq_client.load_table_from_uri.call_args.kwargs["job_config"]

    assert uri == "gs://bucket/prefix/satellite_locations_20200320.json"
    assert table_id == "project.dataset.table$20200320"
    assert job_config.write_disposition == "WRITE_TRUNCATE"
    assert job_config.time_partitioning.type_ == "DAY"
    assert job_config.time_partitioning.field == "timestamp"


def test_schema_fields_are_required():
    schema = json.loads((Path(DEFAULT_SCHEMA_DIR) / "sat_location.schema.json").read_text())

    assert [field["name"] for field in schema] == [
        "norad_id",
        "lat",
        "lon",
        "timestamp",
        "altitude",
    ]
    assert {field["mode"] for field in schema} == {"REQUIRED"}


@pytest.fixture
def schema_dir():
    return Path(pipe_satellite_data.__file__).parent / "assets"


@pytest.fixture
def loader(schema_dir):
    return SatLocations(
        space_track_user="user",
        space_track_password="password",
        destination_bucket="gs://bucket/prefix",
        destination_sat_locations="project.dataset.table",
        schema_directory=str(schema_dir),
        bq_project="project",
        labels={"environment": "test"},
    )


def test_process_stores_the_tles_and_then_the_positions(loader, schema_dir, mocker):
    fetch_tle = mocker.patch.object(sat_locations, "fetch_TLE", return_value=iter([{"a": 1}]))
    positions = mocker.patch.object(
        sat_locations, "satellite_locations", return_value=iter([{"b": 2}])
    )
    store = mocker.patch.object(loader, "store")

    loader.process("2020-03-20", ["25544"])

    fetch_tle.assert_called_once_with(
        {"user": "user", "password": "password"}, ["25544"], datetime(2020, 3, 20)
    )
    assert positions.call_args.args[1] == datetime(2020, 3, 20)

    tles_call, positions_call = store.call_args_list
    assert tles_call.kwargs["filename"] == "download/tles_20200320.json"
    assert "destination_table" not in tles_call.kwargs
    assert positions_call.kwargs["filename"] == "download/satellite_locations_20200320.json"
    assert positions_call.kwargs["destination_table"] == "project.dataset.table"
    assert positions_call.kwargs["schema"] == f"{schema_dir}/sat_location.schema.json"


def test_process_gives_the_selected_tles_to_the_positions(loader, mocker):
    tles = [{"NORAD_CAT_ID": 1}, {"NORAD_CAT_ID": 2}]
    mocker.patch.object(sat_locations, "fetch_TLE", return_value=iter(tles))
    positions = mocker.patch.object(sat_locations, "satellite_locations", return_value=iter([]))
    mocker.patch.object(loader, "store")

    loader.process("2020-03-20", ["1", "2"])

    assert list(positions.call_args.args[0]) == tles


def test_store_writes_json_lines_and_uploads_them_without_loading(
    loader, tmp_path, monkeypatch, mocker
):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "download").mkdir()
    storage_client = mocker.patch.object(sat_locations.storage, "Client").return_value
    bq_client = mocker.patch.object(sat_locations.bigquery, "Client")
    records = [{"norad_id": 1}, {"norad_id": 2}]

    loader.store(records=records, filename="download/tles_20200320.json")

    lines = (tmp_path / "download" / "tles_20200320.json").read_text().splitlines()
    blob = storage_client.get_bucket.return_value.blob

    assert [json.loads(line) for line in lines] == records
    storage_client.get_bucket.assert_called_once_with("bucket")
    blob.assert_called_once_with("prefix/tles_20200320.json")
    blob.return_value.upload_from_filename.assert_called_once_with("download/tles_20200320.json")
    bq_client.assert_not_called()


def test_store_gives_the_project_to_the_bigquery_client(loader, tmp_path, monkeypatch, mocker):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "download").mkdir()
    mocker.patch.object(sat_locations.storage, "Client")
    bq_client = mocker.patch.object(sat_locations.bigquery, "Client")
    loader.str_date = "20200320"

    loader.store(
        records=[],
        filename="download/satellite_locations_20200320.json",
        destination_table="project.dataset.table",
        schema=str(Path(DEFAULT_SCHEMA_DIR) / "sat_location.schema.json"),
    )

    bq_client.assert_called_once_with(project="project")
    job_config = bq_client.return_value.load_table_from_uri.call_args.kwargs["job_config"]
    assert job_config.labels == {"environment": "test"}
    assert [field.name for field in job_config.schema] == [
        "norad_id",
        "lat",
        "lon",
        "timestamp",
        "altitude",
    ]
    assert {field.mode for field in job_config.schema} == {"REQUIRED"}
