"""Tests for the satellite-data-daily CLI command."""

import argparse
import sys

from datetime import date
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from pytest_mock import MockerFixture

from pipe_satellite_data.cli import main
from pipe_satellite_data.pipelines.satellite_data_daily.config import (
    DEFAULT_SCHEMA_DIR,
    SatelliteDataDailyConfig,
)


BASE_ARGS = [
    "satellite-data-daily",
    "--space-track-user",
    "user",
    "--space-track-password-env",
    "SPACE_TRACK_PASSWORD",
    "--norad-ids",
    "25544",
    "37840",
    "--gcs-out-downloads",
    "gs://bucket/satellite",
    "--bq-out-satellite-positions",
    "project.dataset.satellite_positions_1sec",
    "--start-date",
    "2024-01-01",
    "--end-date",
    "2024-01-02",
    "--labels",
    "environment=test",
]


@pytest.fixture
def run(mocker: MockerFixture) -> MagicMock:
    """Mocks the pipeline run that the CLI calls."""
    return mocker.patch("pipe_satellite_data.cli.commands.satellite_data_daily.main.run")


def test_cli_executes_run_with_the_config(run: MagicMock) -> None:
    main.run(BASE_ARGS)

    config = run.call_args.args[0]

    assert isinstance(config, SatelliteDataDailyConfig)
    assert config.space_track_user == "user"
    assert config.space_track_password_env == "SPACE_TRACK_PASSWORD"
    assert config.space_track_password_path is None
    assert config.norad_ids == ["25544", "37840"]
    assert config.gcs_out_downloads == "gs://bucket/satellite"
    assert config.bq_out_satellite_positions == "project.dataset.satellite_positions_1sec"
    assert config.start_date == date(2024, 1, 1)
    assert config.end_date == date(2024, 1, 2)
    assert config.schema_dir == DEFAULT_SCHEMA_DIR
    assert config.project is None
    assert config.labels == {"environment": "test"}


def test_cli_logs_the_name_of_the_password_variable_but_not_its_value(
    run: MagicMock, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SPACE_TRACK_PASSWORD", "a-secret-value")

    main.run([*BASE_ARGS, "--no-rich-logging"])

    logs = capsys.readouterr().err
    assert "SPACE_TRACK_PASSWORD" in logs
    assert "a-secret-value" not in logs


def test_cli_does_not_have_an_option_with_the_password() -> None:
    with pytest.raises(SystemExit):
        main.run([*BASE_ARGS, "--space-track-password", "a-secret-value"])


@pytest.mark.parametrize("missing", ["--space-track-user", "--norad-ids", "--start-date"])
def test_cli_requires_the_options(run: MagicMock, missing: str) -> None:
    index = BASE_ARGS.index(missing)
    end = index + (3 if missing == "--norad-ids" else 2)
    args = BASE_ARGS[:index] + BASE_ARGS[end:]

    with pytest.raises(argparse.ArgumentTypeError, match="Missing required arguments"):
        main.run(args)

    run.assert_not_called()


def test_cli_accepts_the_example_config_file(run: MagicMock) -> None:
    example = Path(__file__).parents[2] / "config" / "satellite-data-daily" / "example.yaml"

    main.run(["satellite-data-daily", "-c", str(example)])

    config = run.call_args.args[0]

    assert config.space_track_user == "<user>"
    assert config.space_track_password_env == "SPACE_TRACK_PASSWORD"
    assert [str(norad_id) for norad_id in config.norad_ids] == ["25544"]
    assert config.bq_out_satellite_positions == "<project>.<dataset>.satellite_positions_1sec"
    assert config.start_date == date(2024, 1, 1)
    assert config.end_date == date(2024, 1, 2)
    assert config.labels == {"environment": "development"}


def test_cli_flags_take_precedence_over_the_config_file(run: MagicMock) -> None:
    example = Path(__file__).parents[2] / "config" / "satellite-data-daily" / "example.yaml"

    main.run(
        [
            "satellite-data-daily",
            "-c",
            str(example),
            "--start-date",
            "2024-03-01",
            "--end-date",
            "2024-03-03",
        ]
    )

    config = run.call_args.args[0]

    assert config.start_date == date(2024, 3, 1)
    assert config.end_date == date(2024, 3, 3)


def test_entry_point_runs_the_command_line_arguments(
    run: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "argv", ["pipe-satellite-data", *BASE_ARGS])

    main.main()

    run.assert_called_once()
