"""Configuration of the satellite-data-daily pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from gfw.common.config import DatePipelineConfig


DEFAULT_SCHEMA_DIR = str(Path(__file__).resolve().parents[2] / "assets")
"""Directory with the schemas, shipped as package data."""


@dataclass(frozen=True, kw_only=True)
class SatelliteDataDailyConfig(DatePipelineConfig):
    """Configuration of the satellite-data-daily pipeline.

    Processes the days in [start_date, end_date).
    """

    space_track_user: str
    """The user to access the Space-Track API."""

    norad_ids: list[str]
    """NORAD IDs of the satellites to compute the positions of."""

    gcs_out_downloads: str
    """GCS path in which to store the downloaded files."""

    bq_out_satellite_positions: str
    """BigQuery table, partitioned by day, in which to store the satellite positions."""

    space_track_password_path: str | None = None
    """Path to a file with the Space-Track password."""

    space_track_password_env: str | None = None
    """Name of the environment variable with the Space-Track password."""

    schema_dir: str = DEFAULT_SCHEMA_DIR
    """Directory with the schemas."""

    project: str | None = None
    """GCP project that runs the BigQuery jobs."""
