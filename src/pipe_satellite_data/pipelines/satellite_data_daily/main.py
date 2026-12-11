"""Runs the satellite-data-daily pipeline."""

import logging
import os

from datetime import date, timedelta
from shutil import rmtree
from typing import Any

from pipe_satellite_data.credentials import load_space_track_password

from .config import SatelliteDataDailyConfig
from .sat_locations import SatLocations


logger = logging.getLogger(__name__)

DOWNLOAD_DIR = "download"


def days(start_date: date, end_date: date) -> list[date]:
    """Returns the days in [start_date, end_date)."""
    return [start_date + timedelta(days=i) for i in range((end_date - start_date).days)]


def run(config: SatelliteDataDailyConfig, **kwargs: Any) -> None:
    """Downloads the TLEs and computes the satellite positions of each day in the range.

    Each day is processed on its own: the positions are loaded into the partition of that day.

    Args:
        config:
            The pipeline configuration.

        **kwargs:
            Additional keyword arguments, not used.
    """
    password = load_space_track_password(
        config.space_track_password_path, config.space_track_password_env
    )

    sat_locations = SatLocations(
        space_track_user=config.space_track_user,
        space_track_password=password,
        destination_bucket=config.gcs_out_downloads,
        destination_sat_locations=config.bq_out_satellite_positions,
        schema_directory=config.schema_dir,
        bq_project=config.project,
        labels=config.labels,
    )

    for day in days(config.start_date, config.end_date):
        logger.info(f"Processing the day {day}...")
        os.makedirs(DOWNLOAD_DIR, exist_ok=True)
        sat_locations.process(day.isoformat(), config.norad_ids)
        rmtree(DOWNLOAD_DIR)
