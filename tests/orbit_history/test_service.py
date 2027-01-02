"""Positions on ellipses and high orbits, against the `sgp4` package; and what users see of them."""

import numpy as np
import pytest
from sgp4.api import WGS72, Satrec
from walkersim._core import UtcEpoch

from tests.orbit_history.made_up_shells import DAYS_1949_TO_1970
from tests.sgp4_mean_elements import teme_to_ecef
from walkersim.geodesy import ecef_to_geodetic
from walkersim.geometry.orbit_drift import geostationary_elevation_deg
from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.ground_tracks import JULIAN_DATE_1970
from walkersim.orbit_history.service import (
    places_served,
    positions_ecef,
    service_over,
    share_of_earth,
    unevenness,
)
from walkersim.orbit_history.service_tables import longitude_edges_deg
from walkersim.orbit_history.track_hold import longitude_of_apogee_deg, sidereal_angle_deg

DAY = 20800.3
ORBITS = {
    "twelve hours, long ellipse": (2.0057, 0.69, 63.3, 120.0, 270.0, 10.0),
    "sixteen hours, long ellipse": (1.5041, 0.57, 63.0, 40.0, 270.0, 200.0),
    "a day, inclined": (1.0027, 0.075, 40.0, 200.0, 270.0, 90.0),
    "medium height": (2.1310, 0.001, 64.8, 10.0, 30.0, 300.0),
    "low": (14.571, 0.0001, 98.2, 80.0, 90.0, 270.0),
}


def one_set(turns, eccentricity, inclination, node, perigee, anomaly) -> ElementSets:
    values = (1, DAY, turns, eccentricity, inclination, node, perigee, anomaly)
    return ElementSets(*(np.array([value], dtype=float) for value in values))


@pytest.mark.parametrize("orbit", ORBITS.values(), ids=ORBITS.keys())
def test_positions_are_those_of_the_public_sgp4(orbit):
    """Over ten days. Both come from Vallado's code, but the elements reach it on different ways."""
    minutes = np.arange(0, 14400, 97.0)
    turns, eccentricity, *angles = orbit
    inclination, node, perigee, anomaly = np.radians(angles)
    record = Satrec()
    epoch = DAY + DAYS_1949_TO_1970
    rate = turns * 2 * np.pi / 1440
    record.sgp4init(
        WGS72, "i", 1, epoch, 0.0, 0.0, 0.0, eccentricity, perigee, inclination, anomaly, rate, node
    )
    teme_m = 1000 * np.array([record.sgp4_tsince(minute)[1] for minute in minutes])
    turned = teme_to_ecef(UtcEpoch(np.floor(DAY) + JULIAN_DATE_1970, DAY % 1), minutes * 60)
    expected_m = np.einsum("txy,ty->tx", turned, teme_m)
    positions_m = positions_ecef(one_set(*orbit), DAY + minutes / 1440)[:, 0]
    # A day number of 20 800 holds the time to 0.3 microseconds, in which a satellite moves 2 mm
    np.testing.assert_allclose(positions_m, expected_m, atol=0.05)


def test_the_satellite_is_highest_where_its_apogee_is_said_to_be():
    sets = one_set(*ORBITS["twelve hours, long ellipse"])
    days = DAY + np.arange(0, 0.5, 1 / 1440)
    _, longitude_deg, height_m = ecef_to_geodetic(positions_ecef(sets, days)[:, 0])
    highest_deg = longitude_deg[height_m.argmax()] % 360
    # Within a turn the Earth's shape and the Moon move the satellite by some tenths of a degree
    assert longitude_of_apogee_deg(sets)[0] == pytest.approx(highest_deg, abs=0.5)


@pytest.fixture(scope="module")
def over_the_equator():
    """A satellite that stands over 30 degrees east for a day."""
    place_deg = float(sidereal_angle_deg(np.array([DAY]))[0] + 30)
    sets = one_set(1.0027, 0.0, 0.01, place_deg % 360, 0.0, 0.0)
    return service_over(positions_ecef(sets, DAY + np.arange(0, 1, 0.1)), num_needed=1)


def test_a_geostationary_satellite_serves_one_side_of_the_earth(over_the_equator):
    service = over_the_equator
    below = service.longitude_deg.tolist().index(30)
    north = service.latitude_deg.tolist().index(50)
    assert service.lowest_elevation_deg[north, below] == pytest.approx(
        geostationary_elevation_deg(50), abs=0.2
    )
    served = places_served(service, 10.0)
    west_deg, east_deg = longitude_edges_deg(service.longitude_deg[served.any(axis=0)])
    assert (west_deg, east_deg) == (-40, 100)
    # A cap of 71.4 degrees around the place below the satellite
    assert share_of_earth(served, service.latitude_deg) == pytest.approx(0.34, abs=0.01)
    uneven = unevenness(service.mean_in_view)
    assert uneven[north] == 0
    assert np.isnan(uneven[0])  # nobody at the pole sees it


def test_unevenness_is_the_fewest_by_the_most_of_each_latitude():
    mean_in_view = np.array([[1.0, 2.0, 4.0], [3.0, 3.0, 3.0], [0.0, 1.0, 2.0], [0.0, 0.0, 0.0]])
    np.testing.assert_allclose(unevenness(mean_in_view), [0.25, 1, 0, np.nan])


def test_the_number_needed_picks_the_satellite_that_counts(over_the_equator):
    place_deg = float(sidereal_angle_deg(np.array([DAY]))[0])
    sets = [one_set(1.0027, 0.0, 0.01, (place_deg + east) % 360, 0.0, 0.0) for east in (30, 70)]
    positions_m = np.concatenate([positions_ecef(one, DAY + np.arange(0, 1, 0.1)) for one in sets], axis=1)
    second = service_over(positions_m, num_needed=2)
    alone_further_east = service_over(positions_m[:, 1:], num_needed=1)
    west = second.longitude_deg.tolist().index(0)
    np.testing.assert_allclose(
        second.lowest_elevation_deg[:, west], alone_further_east.lowest_elevation_deg[:, west], atol=1e-6
    )
    assert second.lowest_elevation_deg[18, west] < over_the_equator.lowest_elevation_deg[18, west]


def test_the_farthest_moment_is_no_nearer_than_the_middle_one():
    sets = one_set(*ORBITS["twelve hours, long ellipse"])
    service = service_over(positions_ecef(sets, DAY + np.arange(0, 1, 0.02)), num_needed=1)
    assert (service.farthest_range_m >= service.middle_range_m).all()
    assert service.farthest_range_m.max() > 40e6


def test_edges_of_longitudes_go_around():
    assert longitude_edges_deg(np.arange(-180.0, 180, 5)) == (-180, 180)
    assert longitude_edges_deg(np.array([-180.0, -175, 170, 175])) == (170, -175)
