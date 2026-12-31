"""The size of the gaps when a place needs more than one satellite at once."""

import signal
from collections.abc import Iterator
from contextlib import contextmanager

import numpy as np
import pytest

from walkersim.certification.gap_size import measure_gaps
from walkersim.coverage import simulate_service
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement
from walkersim.propagation import kepler_propagator

LATITUDES_deg = (54 + 35 / 60, 83 + 40 / 60)
COVERS_ONCE = Design("delta", 1000e3, 76.92394, 4, 14, 2)


@contextmanager
def at_most(seconds: int) -> Iterator[None]:
    """Fail when what is inside takes longer, where it would otherwise never end."""

    def stop(*_: object) -> None:
        raise TimeoutError(f"not finished after {seconds} seconds")

    before = signal.signal(signal.SIGALRM, stop)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, before)


@pytest.mark.parametrize("needed", [2, 3])
def test_a_design_that_covers_once_but_not_k_times_is_measured(needed: int) -> None:
    zone = ZoneRequirement(LATITUDES_deg, 20.0, min_satellites_in_view=needed)
    with at_most(60):
        gaps = measure_gaps(COVERS_ONCE, zone)

    random = np.random.default_rng(0)
    south, north = np.sin(np.radians(LATITUDES_deg))
    num_visible = simulate_service(
        kepler_propagator(COVERS_ONCE.orbits(zone), zone.start_time_utc),
        np.degrees(np.arcsin(random.uniform(south, north, 3000))),
        random.uniform(-180, 180, 3000),
        random.uniform(0, 3e6, 1000),
        zone.min_elevation_deg,
        num_threads=2,
    ).num_visible
    assert gaps.area_time_share == pytest.approx((num_visible < needed).mean(), rel=0.05)
    assert gaps.area_time_share < gaps.time_share <= 1


def test_a_design_that_covers_as_often_as_needed_has_no_gaps() -> None:
    once = ZoneRequirement(LATITUDES_deg, 20.0)
    assert measure_gaps(COVERS_ONCE, once).area_time_share == 0
