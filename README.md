<h1 align="center" style="border-bottom: none;"> pipe-satellite-data </h1>

<p align="center">
  <a href="https://github.com/GlobalFishingWatch/pipe-satellite-data/actions/workflows/ci.yaml">
    <img alt="CI" src="https://github.com/GlobalFishingWatch/pipe-satellite-data/actions/workflows/ci.yaml/badge.svg">
  </a>
  <a href="https://codecov.io/gh/GlobalFishingWatch/pipe-satellite-data">
    <img alt="Coverage" src="https://codecov.io/gh/GlobalFishingWatch/pipe-satellite-data/branch/main/graph/badge.svg?token=9JIY0WZOZ3">
  </a>
  <a>
    <img alt="Python versions" src="https://img.shields.io/badge/python-3.13%20%7C%203.14-blue">
  </a>
  <a>
    <img alt="Last release" src="https://img.shields.io/github/v/release/GlobalFishingWatch/pipe-satellite-data">
  </a>
</p>

Computes the position of the Orbcomm and Spire satellites for every second of a day,
from the orbital elements (TLEs) published by Space-Track.

[contributing guide]: https://github.com/GlobalFishingWatch/python-app-template/blob/main/CONTRIBUTING.md
[preparing the development environment]: https://github.com/GlobalFishingWatch/python-app-template/blob/main/CONTRIBUTING.md#preparing-the-development-environment
[git workflow]: https://github.com/GlobalFishingWatch/python-app-template/blob/main/CONTRIBUTING.md#git-workflow
[python-app-template]: https://github.com/GlobalFishingWatch/python-app-template
[gfw-common]: https://github.com/GlobalFishingWatch/gfw-common
[pipe-segment]: https://github.com/GlobalFishingWatch/pipe-segment
[Space-Track]: https://www.space-track.org
[Makefile]: Makefile

**Table of contents**:
- [Introduction](#introduction)
- [How it works](#how-it-works)
- [Limitations](#limitations)
- [Development](#development)
- [Usage](#usage)
  * [Using the CLI](#using-the-cli)
  * [Config files](#config-files)
- [References](#references)

## Introduction

<div align="justify">

Part of the messages that vessels broadcast reach Global Fishing Watch through satellites.
To work with the time those satellites stamp the messages with, the pipelines need to know where
each satellite was, second by second. The `satellite-timing-offsets` command of [pipe-segment],
which computes how far the clock of each satellite is from the others, reads these positions.
What [Space-Track] publishes, instead, are the *two-line elements* (TLE), the orbital parameters
of each satellite at a given moment (the *epoch*), from which its position can be computed
at any other moment. [[1]](#1)

`pipe-satellite-data` does that computation.
For each day, it gets the TLE of each satellite from [Space-Track], computes the position of the
satellite for each one of the 86,400 seconds of the day, and loads the result in BigQuery
as a lookup table with one row per satellite and second, partitioned by day.
The satellites are identified by their NORAD id, the number that the US Space Force
assigns when an object is cataloged.

The command runs in production *daily*, for the satellites that Global Fishing Watch uses.

</div>

## How it works

<div align="justify">

The pipeline is one command, `satellite-data-daily`, that processes the days of a range one by one.
For each day:

1. **It gets the TLEs.** It asks the `gp_history` endpoint of [Space-Track] for the
   records of the satellites with an epoch from 7 days before the day to 3 days after it,
   and picks one record per satellite: the latest one whose epoch is before the end of the day,
   or the earliest one after it if there is none. The look-ahead covers the case where
   a satellite has no record before the day.
   If the record says that the satellite decayed, the satellite is skipped.
2. **It computes the positions.** For every second of the day (UTC), it propagates the TLE
   with [PyEphem](https://rhodesmill.org/pyephem/) to get the point of the Earth
   right below the satellite (latitude and longitude, positive north and east),
   and the altitude of the satellite above sea level, in meters.
3. **It stores the result.** The TLEs and the positions are written as newline-delimited
   JSON to a local `download` folder, uploaded to a bucket (`--gcs-out-downloads`),
   and the positions are loaded into the BigQuery table, with the schema
   of [sat_location.schema.json](src/pipe_satellite_data/assets/sat_location.schema.json).
   The local files are deleted afterwards.

The table has these columns:

| Column | Type | Description |
|---|---|---|
| `norad_id` | `INTEGER` | NORAD id of the satellite. |
| `timestamp` | `TIMESTAMP` | The second the position is for. |
| `lat` | `FLOAT` | Latitude below the satellite, in degrees. |
| `lon` | `FLOAT` | Longitude below the satellite, in degrees. |
| `altitude` | `FLOAT` | Height above sea level, in meters. |

The table is partitioned by day on `timestamp`. Each day is loaded into its own partition
(`<table>$YYYYMMDD`), so loading a day again replaces only that day.

</div>

## Limitations

<div align="justify">

- **A TLE that cannot be propagated stops the run.** If `ephem` rejects the record of a satellite,
  the command logs a link to check the status of the satellite and fails, and the days
  after it are not processed.
- **The positions are approximate.** They come from one TLE per day and satellite,
  so a satellite is not corrected for an orbit change that happens during the day.
  The conversion of the angles to degrees also uses 3.1416 for pi, which moves a
  position by up to about 0.0004 degrees.
- **A satellite without a record around the day has no rows.** If Space-Track has no record
  for it from 7 days before to 3 days after the day, the satellite is not in the output
  for that day.

</div>

## Development

<div align="justify">

First, clone the repository:

</div>

```shell
git clone https://github.com/GlobalFishingWatch/pipe-satellite-data.git
cd pipe-satellite-data
```

<div align="justify">

Then, from the cloned repository, follow the [contributing guide]
shared by the repositories created from [python-app-template]:
[preparing the development environment] (Docker setup, installing dependencies)
and the [git workflow].

This repository's CLI is built on [gfw-common].

Once your environment is set up, the [Makefile] in this repository exposes the usual targets:
`make docker-build`, `make docker-gcp`, `make docker-shell` and `make test`, among others --
run `make help` for the full list.
No repository-specific system dependency is required.

</div>

## Usage

### Using the CLI

<div align="justify">

`pipe-satellite-data`'s CLI has one command.
Run `pipe-satellite-data -h` for the up-to-date list,
or `pipe-satellite-data <command> -h` for the parameters of a command.
The pipeline reads from [Space-Track] and writes to Cloud Storage and BigQuery, so
authenticate with your Google Cloud account inside the Docker images first, with `make docker-gcp`.

</div>

<table>
<tr>
<th width="1%" nowrap>Command</th>
<th>Description</th>
</tr>
<tr>
<td width="1%" nowrap><code>satellite&#8209;data&#8209;daily</code></td>
<td>Computes the position of the satellites for every second of each day of a range,
from their Space-Track TLEs, and loads it into BigQuery.</td>
</tr>
</table>

<div align="justify">

The Space-Track password is never passed as an argument, because the CLI logs its configuration.
Give it in a file with `--space-track-password-path` (the secret mounted in production),
or in an environment variable with `--space-track-password-env`, which holds the name of the
variable. The end date is excluded.

Example, with a config file (see [Config files](#config-files)):

</div>

```shell
docker compose run --rm -e SPACE_TRACK_PASSWORD pipeline satellite-data-daily \
    -c config/satellite-data-daily/example.yaml
```

### Config files

<div align="justify">

Besides plain CLI flags, the command also accepts a config file via the built-in
`-c`/`--config-file` flag (YAML or JSON), with CLI flags taking precedence over
the keys of the file. The keys are the names of the flags, with underscores.
A runnable example lives under `config/satellite-data-daily/`:
[config/satellite-data-daily/example.yaml](config/satellite-data-daily/example.yaml) --
use it as a starting point rather than hand-writing one from scratch.
The password still has to come from a file or an environment variable.

</div>

## References

<a id="1">[1]</a> Vallado, D. A., Crawford, P., Hujsak, R., Kelso, T. S. (2006).
Revisiting Spacetrack Report #3. AIAA/AAS Astrodynamics Specialist Conference, AIAA 2006-6753.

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
