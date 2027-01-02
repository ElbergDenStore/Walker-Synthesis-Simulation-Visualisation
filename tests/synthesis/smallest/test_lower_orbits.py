"""What it costs if satellites fly a little lower: against the exact check, and how much lower they fly."""

from datetime import UTC, datetime

import numpy as np
import pytest

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement, check_exactly
from walkersim.propagation import sgp4_propagator, walker_delta_orbits
from walkersim.synthesis.best_elevation.search import rate
from walkersim.synthesis.smallest.lower_orbits import (
    LOWER_BY_m,
    elevation_lost_deg,
    margin_lost_deg,
    rounded_loss,
    rounded_spare,
)


def test_a_loss_is_rounded_up_and_what_is_to_spare_down() -> None:
    """The pages rounded both down, and the command rounded the loss to the nearest hundredth."""
    above, at, below = 0.0801, 0.08, 0.0799
    assert [rounded_loss(lost, 2) for lost in (above, at, below)] == [0.09, 0.08, 0.08]
    assert [rounded_spare(spare, 2) for spare in (above, at, below)] == [0.08, 0.08, 0.07]
    assert (rounded_loss(11.01, 0), rounded_spare(11.99, 0)) == (12, 11)


PAPER = (54.58, 83.67)
DESIGNS = [
    (400, Design("delta", 400e3, 78.0, 12, 20, 5)),
    (1000, Design("delta", 1000e3, 76.92, 4, 14, 2)),
    (2000, Design("delta", 2000e3, 76.0, 4, 14, 2)),
]


@pytest.mark.parametrize(("height_km", "design"), DESIGNS)
def test_a_lower_constellation_guarantees_so_much_less(height_km: int, design: Design) -> None:
    horizon = ZoneRequirement(PAPER, 0.0)
    guaranteed_deg = []
    for lower_m in (0.0, LOWER_BY_m):
        lower = Design(
            "delta",
            height_km * 1e3 - lower_m,
            design.inclination_deg,
            design.num_planes,
            design.sats_per_plane,
            design.phasing,
        )
        margin_deg = check_exactly(lower, horizon, 1e-4).margin_lower_bound_deg
        guaranteed_deg.append(rate(lower, horizon, margin_deg).min_elevation_deg)
    before_deg, after_deg = guaranteed_deg
    lost_deg = elevation_lost_deg(height_km * 1e3, before_deg)
    # Each of the two elevations is rounded down to a hundredth, and the Earth is not a ball.
    assert before_deg - after_deg == pytest.approx(lost_deg, abs=0.015)


def test_a_footprint_shrinks_by_as_much_as_the_margin_of_the_exact_check() -> None:
    design, lower = (Design("delta", height_m, 76.92, 4, 14, 2) for height_m in (1000e3, 1000e3 - LOWER_BY_m))
    zone = ZoneRequirement(PAPER, 15.0)
    margins_deg = [check_exactly(one, zone, 1e-4).margin_lower_bound_deg for one in (design, lower)]
    assert margins_deg[0] - margins_deg[1] == pytest.approx(margin_lost_deg(1000e3, 15.0), abs=5e-3)


def test_the_loss_depends_on_the_orbit_height_and_the_elevation() -> None:
    """The numbers of a referee, who showed that no single range is true at every height."""
    everywhere = [elevation_lost_deg(400e3, elevation_deg) for elevation_deg in range(91)]
    assert max(everywhere) == pytest.approx(0.49, abs=0.005)
    high_up = [elevation_lost_deg(2000e3, elevation_deg) for elevation_deg in range(81)]
    assert min(high_up) < 0.03 and max(high_up) == pytest.approx(0.09, abs=0.005)


@pytest.mark.parametrize("height_km", [400, 1000, 2000])
def test_real_orbits_come_about_so_much_lower_at_every_height(height_km: int) -> None:
    """With the irregular field of the Earth in SGP4, for a steep orbit, over one day."""
    orbits = walker_delta_orbits(height_km * 1e3, 85.0, 1, 1, 0)
    propagator = sgp4_propagator(orbits, datetime(2025, 6, 1, 12, tzinfo=UTC))
    positions = np.asarray(propagator.positions_ecef(np.arange(0.0, 86400.0, 30.0)))
    heights_m = np.linalg.norm(positions, axis=-1) - EARTH_RADIUS_EQUATOR_m
    assert height_km * 1e3 - heights_m.min() == pytest.approx(LOWER_BY_m, abs=1.5e3)
