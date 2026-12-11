"""CLI command that computes the satellite positions of each day."""

from types import SimpleNamespace
from typing import Any

from gfw.common.cli import Command, Option, date_range_options

from pipe_satellite_data.pipelines.satellite_data_daily import main
from pipe_satellite_data.pipelines.satellite_data_daily.config import (
    DEFAULT_SCHEMA_DIR,
    SatelliteDataDailyConfig,
)


DESCRIPTION = """\
Downloads the TLEs (Two Line Elements) of the satellites from Space-Track and computes the
position of each satellite for every second of each day in the range, uploading them to GCS
and loading them into BigQuery, into the partition of each day.

The range starts at start-date and ends before end-date. The days are processed one by one.

The Space-Track password is never passed to the command, because the CLI logs its configuration.
Give it in a file (--space-track-password-path) or in an environment variable
(--space-track-password-env). The file is tried first.

You can provide a configuration file or command-line arguments.
The latter take precedence, so if you provide both, command-line arguments
will overwrite options in the config file provided.
"""

HELP_SPACE_TRACK_USER = "The user to access the Space-Track API."
HELP_SPACE_TRACK_PASSWORD_PATH = "Path to a file with the Space-Track password."
HELP_SPACE_TRACK_PASSWORD_ENV = "Name of the environment variable with the Space-Track password."
HELP_NORAD_IDS = "NORAD IDs of the satellites to compute the positions of."
HELP_GCS_OUT_DOWNLOADS = "GCS path in which to store the downloaded files."
HELP_OUTPUT = (
    "BigQuery table, partitioned by day on the timestamp field, "
    "in which to store the satellite positions."
)
HELP_SCHEMA_DIR = "Directory with the schemas."
HELP_PROJECT = "GCP project that runs the BigQuery jobs."


class SatelliteDataDaily(Command):
    """Computes the satellite positions of each day."""

    @property
    def name(self) -> str:
        """The command's name."""
        return "satellite-data-daily"

    @property
    def description(self) -> str:
        """The command's description."""
        return DESCRIPTION

    @property
    def options(self) -> list[Option]:
        """The command's options."""
        return [
            Option("--space-track-user", type=str, required=True, help=HELP_SPACE_TRACK_USER),
            Option("--space-track-password-path", type=str, help=HELP_SPACE_TRACK_PASSWORD_PATH),
            Option("--space-track-password-env", type=str, help=HELP_SPACE_TRACK_PASSWORD_ENV),
            Option("--norad-ids", type=str, nargs="+", required=True, help=HELP_NORAD_IDS),
            Option("--gcs-out-downloads", type=str, required=True, help=HELP_GCS_OUT_DOWNLOADS),
            Option("--bq-out-satellite-positions", type=str, required=True, help=HELP_OUTPUT),
            *date_range_options(),
            Option("--schema-dir", type=str, default=DEFAULT_SCHEMA_DIR, help=HELP_SCHEMA_DIR),
            Option("--project", type=str, help=HELP_PROJECT),
        ]

    @property
    def allow_unknown(self) -> bool:
        """Rejects unknown arguments: the command has no pipeline options to forward."""
        return False

    def run(self, config: SimpleNamespace, **kwargs: Any) -> Any:
        """Runs the pipeline with the resolved configuration."""
        return main.run(SatelliteDataDailyConfig.from_namespace(config), **kwargs)
