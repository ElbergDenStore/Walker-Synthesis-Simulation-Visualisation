import math

import numpy as np
import pytest
from walkersim._core import CircularOrbit

from walkersim.exact_coverage.exact_check import Design, ZoneRequirement, check_exactly
from walkersim.exact_coverage.margin import margin_geometry
from walkersim.exact_coverage.planes_in_step import (
    ShellOfPlanes,
    margin_at_every_offset,
    matched_inclination_deg,
    plane_drift_deg_per_day,
)
from walkersim.exact_coverage.worst_point import Pattern
from walkersim.propagation import walker_delta_orbits

DENMARK_deg, MIN_ELEVATION_deg = (54.6, 57.8), 25.0


def shell(height_m, inclination_deg, num_planes, sats_per_plane, phasing, first_node_deg=0.0):
    return ShellOfPlanes(
        tuple(
            CircularOrbit(
                orbit.radius_m,
                orbit.inclination_rad,
                orbit.ascending_node_rad + math.radians(first_node_deg),
                orbit.argument_of_latitude_rad,
            )
            for orbit in walker_delta_orbits(height_m, inclination_deg, num_planes, sats_per_plane, phasing)
        ),
        sats_per_plane,
    )


def pair(num_sats_below, inclination_deg, turned_deg):
    """The pair of the referee: two planes at 900 km, and two at 1200 km that stand across them."""
    above_deg = matched_inclination_deg(900e3, inclination_deg, 1200e3)
    return (
        shell(900e3, inclination_deg, 2, num_sats_below // 2, 0),
        shell(1200e3, above_deg, 2, 13, 0, turned_deg),
    )


def test_matched_planes_turn_alike():
    above_deg = matched_inclination_deg(900e3, 61.163, 1200e3)
    assert above_deg == pytest.approx(56.25, abs=0.01)
    assert plane_drift_deg_per_day(1200e3, above_deg) == pytest.approx(plane_drift_deg_per_day(900e3, 61.163))
    assert matched_inclination_deg(500e3, 30.0, 1500e3) is None


@pytest.mark.parametrize(("num_sats_below", "inclination_deg"), [(34, 61.163), (36, 61.575)])
def test_two_shells_with_planes_in_step_cover_what_neither_covers_alone(num_sats_below, inclination_deg):
    shells = pair(num_sats_below, inclination_deg, 90.0)
    assert margin_at_every_offset(shells, DENMARK_deg, MIN_ELEVATION_deg).proven_deg >= 0
    for alone in shells:
        assert margin_at_every_offset([alone], DENMARK_deg, MIN_ELEVATION_deg).met_deg < -5
    assert margin_at_every_offset(pair(num_sats_below, inclination_deg, 80.0), DENMARK_deg, 25.0).met_deg < 0


def test_no_random_offset_leaves_a_gap():
    """Each shell at a phase of its own, which is every offset there is."""
    random = np.random.default_rng(2)
    count = 400_000
    latitude = random.uniform(*np.radians(DENMARK_deg), count)
    latitude[::3] = math.radians(DENMARK_deg[0])
    longitude = random.uniform(0, 2 * np.pi, count)
    margins = []
    for part in pair(36, 61.575, 90.0):
        pattern = Pattern(part.orbits, np.eye(3))
        points = np.stack([latitude, longitude, random.uniform(0, 2 * np.pi, count)], axis=1)
        geometry = margin_geometry(pattern.orbit_radius_m, MIN_ELEVATION_deg, DENMARK_deg)
        margins.append(geometry.margin(pattern.highest_satellite(points)))
    assert np.maximum(*margins).min() > 0


def test_one_shell_alone_is_decided_as_the_check_of_a_band_decides_it():
    for inclination_deg, is_covered in ((64.69, True), (60.0, False)):
        design = Design("delta", 1217e3, inclination_deg, 37, 1, 34)
        assert check_exactly(design, ZoneRequirement(DENMARK_deg, 25.0)).is_covered is is_covered
        margin = margin_at_every_offset([shell(1217e3, inclination_deg, 37, 1, 34)], DENMARK_deg, 25.0)
        assert (margin.proven_deg >= 0) is is_covered
        assert (margin.met_deg >= 0) is is_covered


def test_planes_that_turn_apart_are_refused():
    with pytest.raises(ValueError, match="turn apart"):
        margin_at_every_offset(
            [shell(900e3, 61.0, 2, 17, 0), shell(1200e3, 61.0, 2, 13, 0)], DENMARK_deg, 25.0
        )
