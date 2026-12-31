"""Numbers of satellites and planes that are never enough: never above a design that covers."""

import csv
from pathlib import Path

import numpy as np
import pytest

from walkersim.exact_coverage.exact_check import Design, ZoneRequirement
from walkersim.exact_coverage.worst_point import Pattern
from walkersim.synthesis.smallest.best_angles import best_design
from walkersim.synthesis.smallest.layouts import STAR_FAMILIES, DeltaFamily
from walkersim.synthesis.smallest.size_bound import fewest_satellites, planes_never_cover

EXPERIMENTS = Path(__file__).parents[3] / "data/reviewer_experiments"
REGION_deg = (54.583333333333336, 83.66666666666667)
HALF_STAGGER = STAR_FAMILIES["half-stagger"]


@pytest.mark.parametrize("limit_deg", [10, 20, 30])
@pytest.mark.parametrize(
    ("name", "inclinations_deg"), [("every_delta", (0.0, 90.0)), ("smallest_star", (90.0, 90.0))]
)
def test_the_bound_is_below_the_smallest_design_at_every_stored_height(
    name: str, inclinations_deg: tuple[float, float], limit_deg: int
) -> None:
    zone = ZoneRequirement(REGION_deg, float(limit_deg))
    with open(EXPERIMENTS / f"elevation_limits/{name}_{limit_deg}deg.csv", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 71
    for row in rows[::7]:
        bound = fewest_satellites(zone, float(row["orbit_height_km"]) * 1e3, inclinations_deg)
        assert 0.5 * int(row["smallest_num_sats"]) < bound <= int(row["smallest_num_sats"])


@pytest.mark.parametrize(
    ("zone", "inclination_deg"),
    [
        (ZoneRequirement((0.0, 5.5), 20.0), 0.0),
        (ZoneRequirement((58.0, 71.2), 20.0), 66.0),
        (ZoneRequirement((-33.8, 5.3), 10.0), 40.0),
        (ZoneRequirement((60.0, 90.0), 30.0), 87.0),
    ],
)
def test_no_latitude_sees_more_of_a_constellation_on_average_than_the_bound_allows(
    zone: ZoneRequirement, inclination_deg: float
) -> None:
    """The share of the time that one satellite is in view, counted at random longitudes and phases."""
    random = np.random.default_rng(1)
    pattern = Pattern(Design("delta", 800e3, inclination_deg, 1, 1, 0).orbits(zone), np.eye(3))
    shares = []
    for latitude in np.radians(np.linspace(*zone.latitude_range_deg, 9)):
        places = np.column_stack([np.full(400_000, latitude), *(2 * np.pi * random.random((2, 400_000)))])
        in_view = pattern.highest_satellite(places) >= np.sin(np.radians(zone.min_elevation_deg))
        shares.append(in_view.mean())
    needed = 1 / min(shares)
    bound = fewest_satellites(zone, 800e3, (inclination_deg, inclination_deg))
    assert 0.9 * needed - 1 < bound <= needed * 1.02 + 1  # 2 %: the noise of the count


def test_twice_as_many_in_view_take_twice_as_many_satellites() -> None:
    once, twice = (
        fewest_satellites(
            ZoneRequirement(REGION_deg, 20.0, min_satellites_in_view=number), 1000e3, (0.0, 90.0)
        )
        for number in (1, 2)
    )
    assert 2 * once - 2 < twice <= 2 * once


def test_orbits_that_never_come_near_a_latitude_have_no_number_that_is_enough() -> None:
    assert fewest_satellites(ZoneRequirement((0.0, 90.0), 30.0), 550e3, (10.0, 40.0)) == float("inf")


def test_planes_that_never_cover_do_not_cover_with_many_satellites() -> None:
    zone = ZoneRequirement(REGION_deg, 20.0)
    assert planes_never_cover(zone, 1000e3, DeltaFamily(), 2)
    for sats_per_plane in (30, 100, 250):
        for layout in DeltaFamily().layouts(2, sats_per_plane):
            assert best_design(zone, 1000e3, layout).best is None


def test_planes_that_cover_are_never_said_not_to() -> None:
    """At 1000 km, 3 planes of 19 cover Greenland with a margin of 0.02 degrees, 2 of 34 with 0.0004, and one
    plane over the poles covers a cap of 15 degrees around them."""
    greenland, cap = ZoneRequirement((59.8, 83.6), 20.0), ZoneRequirement((75.0, 90.0), 20.0)
    assert not planes_never_cover(greenland, 1000e3, DeltaFamily(), 3)
    assert not planes_never_cover(greenland, 1000e3, DeltaFamily(), 2)
    assert planes_never_cover(greenland, 1000e3, DeltaFamily(), 1)
    for family in (DeltaFamily(), HALF_STAGGER):
        assert not planes_never_cover(cap, 1000e3, family, 1)
