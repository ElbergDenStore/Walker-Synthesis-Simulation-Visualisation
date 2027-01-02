import math

import numpy as np
import pytest
from walkersim._core import KeplerCpu, UniformRotation

from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.propagation import sgp4_propagator
from walkersim.synthesis.regional import sgp4_flight
from walkersim.synthesis.regional.designs import RegionalWalker

DESIGN = RegionalWalker(RepeatingTrack(12), 13, 2, 4, 70.0, 5.0)
REGION = Region((40.0, 50.0), (0.0, 20.0), 20.0)


def test_mirrored_orbits_are_at_the_opposite_latitude():
    orbits = DESIGN.orbits
    moments_s = np.array([0.0, 500.0, 4000.0])
    here, there = (
        KeplerCpu(list(some), UniformRotation(0.0, 1e-4)).positions_ecef(moments_s)
        for some in (orbits, sgp4_flight.mirrored_orbits(orbits))
    )
    np.testing.assert_allclose(there, here * (1, 1, -1), atol=1e-3)


def test_a_dip_of_some_seconds_is_found_between_the_samples():
    """198 satellites for New Zealand with 25 degrees: the highest one sinks to 0.085 degrees above the limit
    at 38.600 degrees south and 174.447 east, 5324.3 s after the start. 5 s later it stands a degree higher.
    Another program, with the package `sgp4`, gives 0.088 there."""
    design = RegionalWalker(RepeatingTrack(15), 198, 1, 183, 51.951, 9.855)
    strip = Region((-39.1, -38.6), (174.2, 177.8), 25.0)
    moments_s = sgp4_flight.SECONDS_PER_DAY * np.random.default_rng(4).random(sgp4_flight.NUM_MOMENTS)
    view = sgp4_flight._View(sgp4_propagator(sgp4_flight._from_greenwich(design.orbits), sgp4_flight.START))
    at_the_dip, later = np.degrees(
        np.arcsin(view._highest(np.array([[-38.6, 174.447]]), np.array([5324.3, 5329.3]))[:, 0])
    )
    assert at_the_dip == pytest.approx(25.085, abs=0.005)
    assert later > 25.9
    sampled, _ = view.lowest_of_each_place(sgp4_flight._places_of(strip)[0], moments_s)
    assert math.degrees(math.asin(sampled.min())) > 25.15
    assert sgp4_flight.lowest_elevation_deg(design, strip, day=0) == pytest.approx(25.085, abs=0.005)


def test_the_south_has_more_to_spare_than_the_north():
    north_deg, south_deg = (
        sgp4_flight.lowest_elevation_deg(DESIGN, REGION, 0, in_other_hemisphere)
        for in_other_hemisphere in (False, True)
    )
    assert south_deg > north_deg
    assert math.isclose(south_deg, north_deg, abs_tol=3.0)
