import json

from datetime import datetime, timezone

import pytest
import spacetrack.operators as op

from pipe_satellite_data.pipelines.satellite_data_daily import locations
from pipe_satellite_data.pipelines.satellite_data_daily.locations import (
    SECONDS_IN_DAY,
    as_timestamp,
    fetch_TLE,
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


@pytest.fixture(scope="module")
def iss_rows():
    """The positions of the ISS for a day, computed once for all the tests that need them."""
    return list(satellite_locations([ISS_TLE], datetime(2020, 3, 20, 13, 45)))


def test_satellite_locations_one_row_per_second_of_the_day(iss_rows):
    start = as_timestamp(datetime(2020, 3, 20))

    assert len(iss_rows) == SECONDS_IN_DAY
    assert iss_rows[0]["timestamp"] == start
    assert iss_rows[-1]["timestamp"] == start + SECONDS_IN_DAY - 1
    assert {row["norad_id"] for row in iss_rows} == {25544}


def test_satellite_locations_timestamps_are_consecutive_seconds(iss_rows):
    timestamps = [row["timestamp"] for row in iss_rows]

    assert timestamps == list(range(timestamps[0], timestamps[0] + SECONDS_IN_DAY))


def test_satellite_locations_follow_the_orbit_of_the_iss(iss_rows):
    # The ISS orbits at an inclination of 51.6 degrees, at about 400 km above sea level.
    assert max(abs(row["lat"]) for row in iss_rows) == pytest.approx(51.6, abs=0.2)
    assert all(-180 <= row["lon"] <= 180 for row in iss_rows)
    assert all(380_000 < row["altitude"] < 450_000 for row in iss_rows)


def test_satellite_locations_log_the_satellite_and_raise_when_the_orbit_fails(mocker, caplog):
    orbit = mocker.MagicMock()
    orbit.compute.side_effect = RuntimeError("satellite has decayed")
    mocker.patch.object(locations.ephem, "readtle", return_value=orbit)

    with pytest.raises(RuntimeError, match="satellite has decayed"):
        list(satellite_locations([ISS_TLE], datetime(2020, 3, 20)))

    assert "satellite has decayed" in caplog.text
    assert "https://www.n2yo.com/satellite/?s=25544" in caplog.text


def tle_record(norad_id, epoch, decay_date=None):
    return {
        "NORAD_CAT_ID": str(norad_id),
        "EPOCH": epoch,
        "DECAY_DATE": decay_date,
        "TLE_LINE0": f"0 SAT {norad_id}",
        "TLE_LINE1": f"1 {norad_id}",
        "TLE_LINE2": f"2 {norad_id}",
    }


@pytest.fixture
def space_track(mocker):
    """The Space-Track client, whose gp_history answers with the records of the test."""
    client_class = mocker.patch.object(locations, "SpaceTrackClient")

    def respond(records):
        client_class.return_value.gp_history.return_value = json.dumps(records)
        return client_class

    return respond


AUTH = {"user": "user", "password": "password"}
DAY = datetime(2020, 3, 20)


def epochs(records):
    return [record["EPOCH"] for record in records]


def test_fetch_tle_picks_the_latest_record_before_the_end_of_the_day(space_track):
    space_track(
        [
            tle_record(25544, "2020-03-21T05:00:00.000000"),
            tle_record(25544, "2020-03-20T22:00:00.000000"),
            tle_record(25544, "2020-03-20T10:00:00.000000"),
            tle_record(25544, "2020-03-19T10:00:00.000000"),
        ]
    )

    selected = list(fetch_TLE(AUTH, ["25544"], DAY))

    assert epochs(selected) == ["2020-03-20T22:00:00.000000"]


def test_fetch_tle_picks_the_earliest_record_after_the_day_if_there_is_none_before(space_track):
    space_track(
        [
            tle_record(25544, "2020-03-23T01:00:00.000000"),
            tle_record(25544, "2020-03-21T05:00:00.000000"),
        ]
    )

    selected = list(fetch_TLE(AUTH, ["25544"], DAY))

    assert epochs(selected) == ["2020-03-21T05:00:00.000000"]


def test_fetch_tle_ignores_the_records_without_epoch(space_track):
    space_track(
        [
            tle_record(25544, None),
            tle_record(25544, "2020-03-19T10:00:00.000000"),
        ]
    )

    selected = list(fetch_TLE(AUTH, ["25544"], DAY))

    assert epochs(selected) == ["2020-03-19T10:00:00.000000"]


def test_fetch_tle_selects_one_record_for_each_satellite(space_track):
    space_track(
        [
            tle_record(25544, "2020-03-20T10:00:00.000000"),
            tle_record(25544, "2020-03-19T10:00:00.000000"),
            tle_record(37840, "2020-03-20T11:00:00.000000"),
            tle_record(37840, "2020-03-18T11:00:00.000000"),
        ]
    )

    selected = list(fetch_TLE(AUTH, ["25544", "37840"], DAY))

    assert [(r["NORAD_CAT_ID"], r["EPOCH"]) for r in selected] == [
        ("25544", "2020-03-20T10:00:00.000000"),
        ("37840", "2020-03-20T11:00:00.000000"),
    ]


def test_fetch_tle_skips_the_satellites_that_decayed(space_track):
    space_track(
        [
            tle_record(25544, "2020-03-20T10:00:00.000000", decay_date="2020-03-20"),
            tle_record(37840, "2020-03-20T11:00:00.000000"),
        ]
    )

    selected = list(fetch_TLE(AUTH, ["25544", "37840"], DAY))

    assert [r["NORAD_CAT_ID"] for r in selected] == ["37840"]


def test_fetch_tle_without_records_selects_nothing(space_track):
    space_track([])

    assert list(fetch_TLE(AUTH, ["25544"], DAY)) == []


def test_fetch_tle_authenticates_and_asks_for_the_window_around_the_day(space_track):
    client_class = space_track([])

    list(fetch_TLE(AUTH, ["25544", "37840"], DAY))

    client_class.assert_called_once_with(identity="user", password="password")
    kwargs = client_class.return_value.gp_history.call_args.kwargs
    assert kwargs["norad_cat_id"] == ["25544", "37840"]
    assert kwargs["epoch"] == op.inclusive_range(datetime(2020, 3, 13), datetime(2020, 3, 23))
    assert kwargs["format"] == "json"


def test_fetch_tle_ignores_the_timezone_of_the_day(space_track):
    client_class = space_track([])

    list(fetch_TLE(AUTH, ["25544"], DAY.replace(tzinfo=timezone.utc)))

    kwargs = client_class.return_value.gp_history.call_args.kwargs
    assert kwargs["epoch"] == op.inclusive_range(datetime(2020, 3, 13), datetime(2020, 3, 23))
