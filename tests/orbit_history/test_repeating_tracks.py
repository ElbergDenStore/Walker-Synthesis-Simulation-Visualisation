"""How long a satellite on a repeating track is in view, by longitude, against two calculations that share no
code with it, and the numbers of satellites that follow."""

import numpy as np
import pytest

from walkersim.config import SmallestSearchConfig
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.coverage import simulate_coverage, time_grid
from walkersim.geodesy import geodetic_to_ecef
from walkersim.geometry.orbit_drift import day_under_plane_s
from walkersim.orbit_history.daily import DailyElements
from walkersim.orbit_history.element_sets import day_number
from walkersim.orbit_history.ground_tracks import first_crossing_of_day_deg, sgp4_from_midnight
from walkersim.orbit_history.region_tables import BAND_COUNTS, region_rows
from walkersim.orbit_history.repeating_tracks import (
    RepeatingTrack,
    longest_mean_over_width,
    longitudes_between_tracks_deg,
    time_in_view,
    turns_per_day,
)
from walkersim.synthesis.smallest.command import find_smallest

LATITUDES_deg = np.array([0.0, 30.0, 55.0, 70.0])


def test_the_height_makes_the_track_repeat():
    for turns, days in ((15, 1), (29, 2), (41, 3)):
        height_m = RepeatingTrack(turns, days, 53.0).orbit_height_m
        assert turns_per_day(height_m, 53.0) == pytest.approx(turns / days, abs=1e-9)
    # Measured: the shell at 489.95 km and 43 degrees made 15.00116 turns a day.
    assert turns_per_day(489.95e3, 43.0) == pytest.approx(15.00116, abs=1e-3)


@pytest.mark.parametrize(("turns", "days", "min_elevation_deg"), [(15, 1, 30), (14, 1, 10), (29, 2, 0)])
def test_the_time_in_view_is_that_of_positions_followed_all_along_the_track(turns, days, min_elevation_deg):
    """Every moment of every turn, and the elevation from the line of sight itself."""
    track = RepeatingTrack(turns, days, 62.0)
    longitudes = longitudes_between_tracks_deg(track, 8)
    along = np.radians(np.arange(0, 360 * turns, 0.25))
    inclination = np.radians(track.inclination_deg)
    in_plane = np.stack([np.cos(along), np.sin(along)])
    x, y = in_plane[0], in_plane[1] * np.cos(inclination)
    turned = along * days / turns
    satellite_m = (EARTH_RADIUS_EQUATOR_m + track.orbit_height_m) * np.stack(
        [
            x * np.cos(turned) + y * np.sin(turned),
            y * np.cos(turned) - x * np.sin(turned),
            in_plane[1] * np.sin(inclination),
        ],
        axis=-1,
    )
    share = time_in_view(track, LATITUDES_deg, longitudes, min_elevation_deg)
    for row, latitude in enumerate(LATITUDES_deg):
        for column, longitude in enumerate(longitudes):
            place_m = geodetic_to_ecef(latitude, longitude)
            up = geodetic_to_ecef(latitude, longitude, 1e6) - place_m
            sight_m = satellite_m - place_m
            elevation_deg = np.degrees(
                np.arcsin(np.clip(sight_m @ up / np.linalg.norm(sight_m, axis=1) / np.linalg.norm(up), -1, 1))
            )
            assert share[row, column] == pytest.approx((elevation_deg >= min_elevation_deg).mean(), abs=5e-4)


def test_the_time_in_view_is_that_of_sgp4_and_the_coverage_simulation():
    """One satellite, 14 turns a day, 60 degrees, flown until its track closes. SGP4's satellite swings by
    some kilometres about its mean height, and is lower in the north, so the times differ by up to 3
    percent."""
    track = RepeatingTrack(14, 1, 60.0)
    orbit = (track.orbit_height_m, track.inclination_deg, 20.0, 0.0)
    daily = DailyElements(
        np.array([day_number("2024-05-01")]), np.array([1]), *(np.array([[number]]) for number in orbit)
    )
    longitudes = longitudes_between_tracks_deg(track, 12)
    latitude, east = (grid.ravel() for grid in np.meshgrid(LATITUDES_deg, longitudes, indexing="ij"))
    crossing_deg = first_crossing_of_day_deg(daily)[0, 0]
    until_it_closes = time_grid(day_under_plane_s(track.orbit_height_m, track.inclination_deg), 2)
    flown = simulate_coverage(
        sgp4_from_midnight(daily, 0), latitude, (crossing_deg + east + 180) % 360 - 180, until_it_closes, 20.0
    )
    calculated = time_in_view(track, LATITUDES_deg, longitudes, 20.0)
    simulated = flown.mean_visible_satellites.reshape(calculated.shape)
    assert simulated.mean(axis=1) == pytest.approx(calculated.mean(axis=1), rel=0.03)
    assert simulated.max(axis=1) == pytest.approx(calculated.max(axis=1), rel=0.04)
    shape, calculated_shape = (seen / seen.mean(axis=1, keepdims=True) for seen in (simulated, calculated))
    assert shape[:3] == pytest.approx(calculated_shape[:3], abs=0.02)
    # At 70 degrees passes are short, and a satellite a few kilometres lower misses more of them.
    assert shape[3] == pytest.approx(calculated_shape[3], abs=0.05)


def test_a_region_as_wide_as_the_distance_between_tracks_gains_nothing():
    track = RepeatingTrack(15, 1, 53.0)
    share = time_in_view(track, LATITUDES_deg, longitudes_between_tracks_deg(track), 20.0)
    place, half, whole = (longest_mean_over_width(share, width) for width in (0, 0.5, 1))
    assert (place >= half).all() and (half >= whole).all()
    assert place == pytest.approx(share.max(axis=1))
    assert whole == pytest.approx(share.mean(axis=1))


def test_what_a_region_needs_at_least():
    (place, denmark, greenland) = region_rows(13)
    assert place["satellites_at_least_for_region"] == 23
    assert denmark["satellites_at_least_for_region"] == 24
    assert greenland["satellites_at_least_for_region"] == 23
    for row in (place, denmark, greenland):
        assert row["satellites_at_least_for_region"] < row["satellites_for_band"]


@pytest.mark.parametrize("turns", [13, 12])
def test_the_satellites_for_a_band_are_what_the_search_proves(turns, tmp_path):
    """15 and 14 turns a day were found in the same way; they take longer."""
    for row in region_rows(turns):
        south_deg, north_deg = row["south_deg"], row["north_deg"]
        if south_deg == north_deg:
            south_deg, north_deg = south_deg - 0.1, north_deg + 0.1
        config = SmallestSearchConfig(
            kind="both",
            orbit_heights_km=(row["orbit_height_km"],),
            latitude_range_deg=(south_deg, north_deg),
            min_elevation_deg=row["min_elevation_deg"],
        )
        search = find_smallest(config, tmp_path / row["region"])
        assert search.is_finished
        assert search.smallest.num_sats == BAND_COUNTS[row["region"]][turns]
