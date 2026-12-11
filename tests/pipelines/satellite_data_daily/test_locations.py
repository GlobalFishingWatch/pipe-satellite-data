from datetime import datetime

from pipe_satellite_data.pipelines.satellite_data_daily.locations import (
    SECONDS_IN_DAY,
    as_timestamp,
    satellite_locations,
)


ISS_TLE = {
    "NORAD_CAT_ID": 25544,
    "TLE_LINE0": "0 ISS (ZARYA)",
    "TLE_LINE1": "1 25544U 98067A   20076.51604214  .00016717  00000-0  10270-3 0  9050",
    "TLE_LINE2": "2 25544  51.6412  86.9962 0006063  30.9353 329.2153 15.49228202 17647",
}


def test_as_timestamp_epoch():
    assert as_timestamp(datetime(1970, 1, 1)) == 0


def test_as_timestamp_midnight_utc():
    assert as_timestamp(datetime(2020, 3, 20)) == 1584662400


def test_as_timestamp_keeps_seconds():
    assert as_timestamp(datetime(2020, 3, 20, 0, 1, 1)) == 1584662461


def test_satellite_locations_one_row_per_second_of_the_day():
    rows = list(satellite_locations([ISS_TLE], datetime(2020, 3, 20, 13, 45)))

    start = as_timestamp(datetime(2020, 3, 20))

    assert len(rows) == SECONDS_IN_DAY
    assert rows[0]["timestamp"] == start
    assert rows[-1]["timestamp"] == start + SECONDS_IN_DAY - 1
    assert {row["norad_id"] for row in rows} == {25544}
