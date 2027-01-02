import math

import numpy as np
from walkersim._core import CircularOrbit, KeplerCpu, UniformRotation

from walkersim.coverage import simulate_coverage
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


def test_no_sample_is_below_the_lowest_elevation():
    """Against the kernel of the simulation, at other places and moments of the same day."""
    lowest_deg = sgp4_flight.lowest_elevation_deg(DESIGN, REGION, day=0)
    random = np.random.default_rng(3)
    orbits = sgp4_flight._from_greenwich(DESIGN.orbits)
    assert all(isinstance(orbit, CircularOrbit) for orbit in orbits)
    propagator = sgp4_propagator(orbits, sgp4_flight.START)
    latitude_deg, longitude_deg = random.uniform(40, 50, 60), random.uniform(0, 20, 60)
    moments_s = np.sort(random.uniform(0, 86400, 4000))
    for limit_deg, sees_gap in ((lowest_deg - 1e-3, False), (lowest_deg + 1.0, True)):
        coverage = simulate_coverage(
            propagator, latitude_deg, longitude_deg, moments_s, limit_deg, num_threads=1
        )
        assert bool(coverage.num_uncovered_steps.sum()) is sees_gap


def test_the_south_has_more_to_spare_than_the_north():
    north_deg, south_deg = (
        sgp4_flight.lowest_elevation_deg(DESIGN, REGION, 0, in_other_hemisphere)
        for in_other_hemisphere in (False, True)
    )
    assert south_deg > north_deg
    assert math.isclose(south_deg, north_deg, abs_tol=3.0)
