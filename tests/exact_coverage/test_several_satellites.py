"""The exact check for at least k satellites in view at once, against a brute force of its own
(several_satellites.py) that shares no code with it."""

from dataclasses import replace

import numpy as np
import pytest

from tests.exact_coverage.several_satellites import Delta, lowest_elevation
from walkersim.exact_coverage.device_waves import PatternOnDevice
from walkersim.exact_coverage.exact_check import (
    Design,
    ZoneRequirement,
    check_exactly,
    find_gap,
    is_confirmed_by_simulation,
)
from walkersim.exact_coverage.margin import margin_geometry
from walkersim.exact_coverage.worst_point import Pattern, find_worst_point

ARCTIC_deg = (54.583333333333336, 83.66666666666667)

CASES = [
    # band, orbit height, inclination, planes, satellites per plane, phasing
    (ARCTIC_deg, 1000e3, 73.6, 25, 4, 17),
    (ARCTIC_deg, 700e3, 80.0, 9, 16, 4),
    ((-15.0, 40.0), 1400e3, 45.0, 10, 12, 3),
    ((80.0, 90.0), 1200e3, 90.0, 6, 10, 1),
    ((30.0, 30.0), 900e3, 98.0, 8, 15, 5),
]


def as_design(delta: Delta) -> Design:
    return Design("delta", *(getattr(delta, name) for name in Delta.__dataclass_fields__))


@pytest.mark.parametrize("k", [1, 2, 3, 4])
@pytest.mark.parametrize("case", CASES, ids=lambda case: f"{case[1] / 1e3:g} km")
def test_with_the_limit_just_above_or_below_the_lowest_elevation_the_verdict_is_right(case, k) -> None:
    band_deg, *design = case
    delta = Delta(*design)
    lowest_deg, _ = lowest_elevation(delta, band_deg, k)
    needed = ZoneRequirement(band_deg, lowest_deg, min_satellites_in_view=k)

    with_gap = replace(needed, min_elevation_deg=lowest_deg + 0.01)
    for verdict in (check_exactly(as_design(delta), with_gap), find_gap(as_design(delta), with_gap)):
        assert verdict.has_gap and not verdict.is_covered
        assert is_confirmed_by_simulation(as_design(delta), with_gap, verdict)

    covered = replace(needed, min_elevation_deg=lowest_deg - 0.01)
    verdict = check_exactly(as_design(delta), covered, 1e-4)
    assert verdict.is_covered and find_gap(as_design(delta), covered).is_covered
    assert not is_confirmed_by_simulation(as_design(delta), covered, verdict)
    # The check may know a lower place than the brute force, which can miss one, but not a higher one. It stops
    # within 1e-4 degrees of central angle, a few times that in elevation.
    assert lowest_deg - 0.01 <= verdict.best_elevation_deg <= lowest_deg + 5e-4


@pytest.mark.parametrize("k", [2, 3, 4])
def test_at_the_worst_point_fewer_than_k_satellites_are_above_the_limit(k) -> None:
    band_deg, *design = CASES[0]
    delta, design = Delta(*design), as_design(Delta(*design))
    zone = ZoneRequirement(band_deg, 35.0, min_satellites_in_view=k)
    worst = find_worst_point(
        Pattern(design.orbits(zone), np.eye(3)),
        margin_geometry(design.orbit_radius_m, 35.0, band_deg),
        tuple(np.radians(band_deg)),
        (0.0, 2 * np.pi / delta.num_planes),
        (0.0, 2 * np.pi / delta.sats_per_plane),
        min_satellites_in_view=k,
    )
    assert worst.margin < 0
    seen = np.degrees(delta.elevations(np.array([[worst.latitude, worst.longitude, worst.phase]]))[0])
    assert np.count_nonzero(seen >= 35.0) < k
    assert np.sort(seen)[-k] == pytest.approx(np.degrees(worst.elevation), abs=1e-9)


def test_the_margin_only_falls_with_the_number_of_satellites_needed() -> None:
    """So a design that is proven for k covers for k - 1 as well."""
    for band_deg, *design in CASES:
        verdicts = [
            check_exactly(
                as_design(Delta(*design)), ZoneRequirement(band_deg, 10.0, min_satellites_in_view=k)
            )
            for k in range(1, 6)
        ]
        for fewer, more in zip(verdicts, verdicts[1:], strict=False):
            assert more.margin_lower_bound_deg <= fewer.lowest_margin_deg
            assert more.lowest_margin_deg <= fewer.lowest_margin_deg + 1e-3
            assert fewer.is_covered or not more.is_covered


@pytest.mark.parametrize("check", [check_exactly, find_gap])
@pytest.mark.parametrize("min_elevation_deg", [-89.999, 0.0, 20.0])
def test_fewer_satellites_than_needed_never_cover_whatever_the_limit(check, min_elevation_deg) -> None:
    three = Design("delta", 20_000e3, 0.0, 1, 3, 0)
    zone = ZoneRequirement((-10.0, 10.0), min_elevation_deg, min_satellites_in_view=4)
    verdict = check(three, zone)
    assert verdict.has_gap and verdict.best_elevation_deg == -90
    assert is_confirmed_by_simulation(three, zone, verdict)


def test_a_limit_that_every_satellite_meets_is_refused_for_more_than_one() -> None:
    with pytest.raises(ValueError, match="above -90 for more than one"):
        ZoneRequirement((-10.0, 10.0), -90.0, min_satellites_in_view=2)


def test_satellites_that_share_a_place_count_as_two() -> None:
    """Above the equator, the satellites of the two planes of this design always coincide in pairs."""
    pairs = Design("delta", 8000e3, 0.0, 2, 8, 0)
    zone = ZoneRequirement((-10.0, 10.0), 10.0)
    margins_deg = [
        check_exactly(pairs, replace(zone, min_satellites_in_view=k)).lowest_margin_deg for k in (1, 2, 3)
    ]
    assert margins_deg[0] == margins_deg[1] > margins_deg[2]


@pytest.mark.parametrize("number", [0, -1, 1.0, True, 21, None])
def test_a_number_of_satellites_without_a_meaning_is_refused(number) -> None:
    with pytest.raises(ValueError, match="ZoneRequirement.min_satellites_in_view is"):
        ZoneRequirement((-10.0, 10.0), 10.0, min_satellites_in_view=number)


def test_a_device_refuses_more_than_one_satellite() -> None:
    """If it named a wrong satellite, that one could stand higher than the k-th highest, and prove coverage
    that is not there."""
    design, zone = as_design(Delta(*CASES[0][1:])), ZoneRequirement(ARCTIC_deg, 20.0)
    on_device = PatternOnDevice(None, Pattern(design.orbits(zone), np.eye(3)))
    with pytest.raises(ValueError, match="checked on the processor only"):
        find_worst_point(
            on_device,
            margin_geometry(design.orbit_radius_m, 20.0, ARCTIC_deg),
            tuple(np.radians(ARCTIC_deg)),
            (0.0, 1.0),
            (0.0, 1.0),
            min_satellites_in_view=2,
        )
