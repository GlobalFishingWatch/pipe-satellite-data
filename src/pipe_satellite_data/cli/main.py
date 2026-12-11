"""This module implements a CLI for the satellite data pipeline."""

import sys

from gfw.common.cli import CLI, labels_option
from gfw.common.cli.formatting import default_formatter

from pipe_satellite_data.cli.commands import SatelliteDataDaily
from pipe_satellite_data.version import __version__


NAME = "pipe-satellite-data"
DESCRIPTION = "Computes the position of the satellites for every second of a day."


def run(args: list[str]) -> tuple[object, dict]:
    """Executes the CLI with the given arguments."""
    cli = CLI(
        name=NAME,
        description=DESCRIPTION,
        formatter=default_formatter(max_pos=120),
        subcommands=[SatelliteDataDaily],
        options=[labels_option()],  # Common options for all subcommands.
        version=__version__,
        examples=[
            "pipe-satellite-data satellite-data-daily "
            "--space-track-user user --space-track-password-env SPACE_TRACK_PASSWORD "
            "--norad-ids 25544 37840 "
            "--gcs-out-downloads gs://bucket/satellite "
            "--bq-out-satellite-positions project.dataset.satellite_positions_1sec "
            "--start-date 2024-01-01 --end-date 2024-01-02 "
            "--labels environment=development resource_creator=tomas-link "
            "project=ais stage=satellite_data",
        ],
        allow_unknown=False,
    )

    return cli.execute(args)


def main() -> None:
    """Entry point of the console script."""
    run(sys.argv[1:])


if __name__ == "__main__":
    main()
