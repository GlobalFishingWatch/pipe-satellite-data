from datetime import date
from pathlib import Path

import pytest

from pipe_satellite_data.pipelines.satellite_data_daily import main
from pipe_satellite_data.pipelines.satellite_data_daily.config import SatelliteDataDailyConfig


@pytest.fixture
def config():
    return SatelliteDataDailyConfig(
        space_track_user="user",
        space_track_password_env="PASSWORD",
        norad_ids=["25544"],
        gcs_out_downloads="gs://bucket/satellite",
        bq_out_satellite_positions="project.dataset.table",
        start_date=date(2024, 1, 30),
        end_date=date(2024, 2, 2),
        project="project",
        labels={"environment": "test"},
    )


@pytest.fixture
def sat_locations(mocker):
    return mocker.patch.object(main, "SatLocations").return_value


def test_days_are_the_ones_in_the_range_with_the_end_excluded():
    assert main.days(date(2024, 1, 30), date(2024, 2, 2)) == [
        date(2024, 1, 30),
        date(2024, 1, 31),
        date(2024, 2, 1),
    ]


def test_run_processes_each_day_on_its_own(config, sat_locations, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PASSWORD", "secret")

    main.run(config)

    assert [call.args for call in sat_locations.process.call_args_list] == [
        ("2024-01-30", ["25544"]),
        ("2024-01-31", ["25544"]),
        ("2024-02-01", ["25544"]),
    ]


def test_run_creates_the_download_folder_for_each_day_and_removes_it(
    config, sat_locations, monkeypatch, tmp_path
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PASSWORD", "secret")
    existed = []
    sat_locations.process.side_effect = lambda *args: existed.append(Path("download").is_dir())

    main.run(config)

    assert existed == [True, True, True]
    assert not Path("download").exists()


def test_run_gives_the_password_and_labels_to_the_process(config, mocker, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PASSWORD", "secret")
    sat_locations = mocker.patch.object(main, "SatLocations")

    main.run(config)

    kwargs = sat_locations.call_args.kwargs
    assert kwargs["space_track_password"] == "secret"
    assert kwargs["labels"] == {"environment": "test"}
    assert kwargs["bq_project"] == "project"
    assert kwargs["destination_bucket"] == "gs://bucket/satellite"
    assert kwargs["destination_sat_locations"] == "project.dataset.table"


def test_run_fails_before_processing_if_there_is_no_password(
    config, sat_locations, monkeypatch, tmp_path
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("PASSWORD", raising=False)

    with pytest.raises(ValueError, match="'PASSWORD' is not set"):
        main.run(config)

    sat_locations.process.assert_not_called()
