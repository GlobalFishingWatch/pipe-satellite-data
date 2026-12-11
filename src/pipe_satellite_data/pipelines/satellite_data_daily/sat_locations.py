import json
import logging
import os

from itertools import tee
from urllib.parse import urlparse

from dateutil.parser import parse as dateutil_parse
from google.cloud import bigquery, storage
from google.cloud.bigquery import (
    LoadJobConfig,
    SchemaField,
    SourceFormat,
    TimePartitioning,
    TimePartitioningType,
)

from .locations import fetch_TLE, satellite_locations


def split_gcs_uri(uri: str) -> tuple[str, str]:
    parsed = urlparse(uri)
    bucket = parsed.netloc
    prefix = parsed.path.lstrip("/")
    return bucket, prefix


class SatLocations:
    def __init__(
        self,
        space_track_user,
        space_track_password,
        destination_bucket,
        destination_sat_locations,
        schema_directory,
        bq_project: str | None = None,
        labels: dict[str, str] | None = None,
    ):
        self.st_auth = {"user": space_track_user, "password": space_track_password}
        self.destination_bucket = destination_bucket
        self.destination_sat_locations = destination_sat_locations
        self.schema_directory = schema_directory
        self.bq_project = bq_project
        self.labels = labels

    def process(self, date_ts, norad_ids):
        # dt = datetimeFromTimestamp(date_ts)
        dt = dateutil_parse(date_ts)
        self.str_date = dt.strftime("%Y%m%d")

        # get TLEs for norad_ids for the date
        tles = fetch_TLE(self.st_auth, norad_ids, dt)
        tles, tles_4_sats = tee(tles)

        # store in GCP
        self.store(
            records=tles,
            filename="%s/%s_%s.json" % ("download", "tles", self.str_date),
        )

        sat_locations = satellite_locations(tles_4_sats, dt)

        self.store(
            records=sat_locations,
            filename="%s/%s_%s.json" % ("download", "satellite_locations", self.str_date),
            destination_table=self.destination_sat_locations,
            schema="%s/%s" % (self.schema_directory, "sat_location.schema.json"),
        )

    def store(self, records, filename, destination_table=None, schema=None):

        logging.info("Writing to local file %s", filename)

        with open(filename, "w") as outfile:
            for message in records:
                json.dump(message, outfile)
                outfile.write("\n")

        logging.info("Uploading to GCS...")

        bucket_name, prefix = split_gcs_uri(self.destination_bucket)
        blob_name = f"{prefix}/{os.path.basename(filename)}"

        storage_client = storage.Client()
        bucket = storage_client.get_bucket(bucket_name)

        blob = bucket.blob(blob_name)
        blob.upload_from_filename(filename)

        gcsp_path_file = f"gs://{bucket_name}/{blob_name}"
        logging.info("Uploaded to %s", gcsp_path_file)

        if destination_table and schema:
            logging.info("Loading into BQ table %s", destination_table)

            with open(schema) as f:
                schema_json = json.load(f)

            bq_schema = [SchemaField.from_api_repr(field) for field in schema_json]

            # Partition decorator: the load replaces only the partition of the processed date.
            table_id = f"{destination_table}${self.str_date}"

            bq_client = bigquery.Client(project=self.bq_project)

            job_config = LoadJobConfig(
                source_format=SourceFormat.NEWLINE_DELIMITED_JSON,
                write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
                schema=bq_schema,
                time_partitioning=TimePartitioning(
                    type_=TimePartitioningType.DAY,
                    field="timestamp",
                ),
                labels=self.labels,
            )

            load_job = bq_client.load_table_from_uri(
                gcsp_path_file,
                table_id,
                job_config=job_config,
            )

            logging.info("Starting BigQuery load job %s", load_job.job_id)
            load_job.result()
            logging.info("BigQuery load finished")
