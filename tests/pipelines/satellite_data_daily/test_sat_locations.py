import json

from pathlib import Path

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
