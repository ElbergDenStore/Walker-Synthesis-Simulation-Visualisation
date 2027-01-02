import math

import numpy as np
import pytest
from walkersim._core import CircularOrbit

from walkersim.exact_coverage.locked_shells import (
    TrackShell,
    locked_partner_deg,
    worst_point_of_shells,
)
from walkersim.exact_coverage.region_check import Region, geometry_over_earth, worst_point_of_region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.beyond_walker.flown_check import elevations_of_highest
from walkersim.synthesis.regional.designs import RegionalWalker

LOWER = TrackShell(RepeatingTrack(13), 55.0)
HIGHER = TrackShell(RepeatingTrack(12), locked_partner_deg(LOWER, RepeatingTrack(12)))
REGION = Region((-45.0, -36.0), (166.0, 172.0), 20.0)


def some_orbits(shell: TrackShell, count: int, random: np.random.Generator) -> list[CircularOrbit]:
    return [
        CircularOrbit(shell.orbit_radius_m, math.radians(shell.inclination_deg), *angles)
        for angles in random.uniform(0, 2 * math.pi, (count, 2)).tolist()
    ]


def test_a_higher_shell_keeps_its_planes_beside_a_lower_one_with_a_smaller_inclination():
    assert HIGHER.inclination_deg < LOWER.inclination_deg - 5
    assert HIGHER.plane_drift_deg_per_day == pytest.approx(LOWER.plane_drift_deg_per_day, abs=1e-8)
    assert locked_partner_deg(LOWER, LOWER.track) == pytest.approx(55.0, abs=1e-6)
    # Over the poles no plane turns, at any height.
    polar = TrackShell(RepeatingTrack(15), 90.0)
    assert locked_partner_deg(polar, RepeatingTrack(12)) == pytest.approx(90.0, abs=1e-6)
    # Nothing at 12 turns a day turns as fast as a low orbit of 40 degrees.
    assert locked_partner_deg(TrackShell(RepeatingTrack(15), 40.0), RepeatingTrack(12)) is None


def test_two_equal_shells_give_the_answer_of_one_with_both_sets_of_satellites():
    orbits = RegionalWalker(LOWER.track, 44, 1, 13, LOWER.inclination_deg, 3.0).orbits
    together = worst_point_of_region(orbits, LOWER.track, REGION)
    apart = worst_point_of_shells([(LOWER, orbits[:15]), (LOWER, orbits[15:])], REGION)
    assert apart.margin == pytest.approx(together.margin, abs=math.radians(1e-3))
    assert apart.elevation == pytest.approx(together.elevation, abs=math.radians(2e-3))


def test_no_random_sample_is_below_the_lower_bound_of_two_shells():
    random = np.random.default_rng(3)
    for count in (6, 20, 45):
        shells = [(shell, some_orbits(shell, count, random)) for shell in (LOWER, HIGHER)]
        worst = worst_point_of_shells(shells, REGION, tolerance_deg=0.05)
        margins = [
            geometry_over_earth(shell.orbit_radius_m, REGION, shell.track).margin(
                np.sin(
                    # The moments are random parts of one repetition, the same for both shells.
                    elevations_of_highest(
                        orbits, [shell.track.days_per_turn] * count, shell.track.turns, REGION, 60, 3000
                    )
                )
            )
            for shell, orbits in shells
        ]
        lowest = np.max(margins, axis=0).min()
        assert lowest >= worst.lower_bound
        assert lowest - worst.margin < math.radians(3)  # and the samples come near to it


def test_shells_that_drift_apart_are_refused():
    other = TrackShell(RepeatingTrack(12), 55.0)
    random = np.random.default_rng(1)
    with pytest.raises(ValueError, match="turn apart"):
        worst_point_of_shells(
            [(LOWER, some_orbits(LOWER, 2, random)), (other, some_orbits(other, 2, random))], REGION
        )
    with pytest.raises(ValueError, match="height and the inclination"):
        worst_point_of_shells([(LOWER, some_orbits(other, 2, random))], REGION)
