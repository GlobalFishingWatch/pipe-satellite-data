import logging
import sys

from pipe_satellite_data.process.sat_locations import main as run_satellite_data


logging.basicConfig(level=logging.INFO)

SUBCOMMANDS = {"satellite_data_daily": run_satellite_data}


def main():
    logging.info("Running %s", sys.argv)

    if len(sys.argv) < 2:
        logging.info(
            "No subcommand specified. Run pipe-satellite-data [SUBCOMMAND], "
            "where subcommand is one of %s",
            SUBCOMMANDS.keys(),
        )
        sys.exit(1)

    subcommand = sys.argv[1]
    subcommand_args = sys.argv[2:]

    SUBCOMMANDS[subcommand](subcommand_args)


if __name__ == "__main__":
    main()
