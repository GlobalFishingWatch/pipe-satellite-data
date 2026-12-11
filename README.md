# Satellite Data pipeline

We want to create a lookup table in bigquery that contains the position (x,y,z) of every orbcomm and spire satellite for every second of every day.

For achieving this goal we want to get on a daily basis the TLE (Two Line Element) of all the satellites from Orbcomm and Spire and store them in BQ. Then we want to process the TLE per day per satellite and create one record with the position of the satellite per second. We will end up having a table with the following schema:
`norad_id, timestamp, lat, lon, altitude`

# Running

## Dependencies

You just need [docker](https://www.docker.com/) and
[docker compose](https://docs.docker.com/compose/) in your machine to run the
pipeline. No other dependency is required.

## Setup

The pipeline reads its input from Space-Track and writes to Google Cloud
Storage and BigQuery, so you need to first authenticate with your Google Cloud
account inside the docker images. To do that, run:

```
make docker-gcp
```

## CLI

The pipeline includes a CLI. To see the available commands, run:

```
docker compose run --rm pipeline --help
```

To see the arguments of the daily command:

```
docker compose run --rm pipeline satellite-data-daily --help
```

The Space-Track password is never passed as an argument, because the CLI logs its configuration.
Give it in a file with `--space-track-password-path` (the secret mounted in production), or in an
environment variable with `--space-track-password-env`, which holds the name of the variable. For
example, for a local run:

```
docker compose run --rm -e SPACE_TRACK_PASSWORD pipeline satellite-data-daily \
    --space-track-user <user> --space-track-password-env SPACE_TRACK_PASSWORD \
    --norad-ids 25544 \
    --gcs-out-downloads gs://<bucket>/satellite \
    --bq-out-satellite-positions <project>.<dataset>.<table_prefix> \
    --start-date 2024-01-01 --end-date 2024-01-02 \
    --labels environment=development
```

# Development

Follow the [contributing guide] shared by the repositories created from [python-app-template]:
[preparing the development environment] (Docker setup, installing dependencies)
and the [git workflow].

[contributing guide]: https://github.com/GlobalFishingWatch/python-app-template/blob/main/CONTRIBUTING.md
[preparing the development environment]: https://github.com/GlobalFishingWatch/python-app-template/blob/main/CONTRIBUTING.md#preparing-the-development-environment
[git workflow]: https://github.com/GlobalFishingWatch/python-app-template/blob/main/CONTRIBUTING.md#git-workflow
[python-app-template]: https://github.com/GlobalFishingWatch/python-app-template

# License

Copyright 2022 Global Fishing Watch

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
