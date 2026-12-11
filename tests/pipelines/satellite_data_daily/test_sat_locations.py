import json

from pathlib import Path

from pipe_satellite_data.pipelines.satellite_data_daily.sat_locations import split_gcs_uri


def test_split_gcs_uri():
    assert split_gcs_uri("gs://bucket/some/prefix") == ("bucket", "some/prefix")


def test_split_gcs_uri_without_prefix():
    assert split_gcs_uri("gs://bucket") == ("bucket", "")


def test_package_ships_the_satellite_location_schema():
    import pipe_satellite_data

    schema = Path(pipe_satellite_data.__file__).parent / "assets" / "sat_location.schema.json"

    fields = [field["name"] for field in json.loads(schema.read_text())]

    assert fields == ["norad_id", "lat", "lon", "timestamp", "altitude"]
