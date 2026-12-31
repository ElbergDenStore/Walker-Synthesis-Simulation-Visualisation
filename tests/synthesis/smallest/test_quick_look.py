"""The quick look calls a layout settled only if the exact check finds a gap at every inclination."""

import numpy as np
import pytest

from walkersim.exact_coverage.exact_check import ZoneRequirement, find_gap
from walkersim.synthesis.smallest import quick_look
from walkersim.synthesis.smallest.layouts import DeltaFamily, delta_layout, layouts_of_size
from walkersim.synthesis.smallest.quick_look import has_a_gap_at_every_inclination

ZONE = ZoneRequirement((58.0, 71.2), 20.0)


def test_layouts_that_cover_are_never_settled() -> None:
    """The three smallest Deltas for Norway from 1000 km, the first with a margin of 0.07 degrees."""
    for num_planes, sats_per_plane in ((40, 1), (14, 3), (3, 15)):
        covering = [
            layout
            for layout in DeltaFamily().layouts(num_planes, sats_per_plane)
            if not has_a_gap_at_every_inclination(ZONE, 1000e3, layout)
        ]
        assert covering


def test_a_settled_layout_has_a_gap_at_random_inclinations() -> None:
    random = np.random.default_rng(3)
    settled = 0
    for layout in layouts_of_size(36, DeltaFamily())[::4]:
        if not has_a_gap_at_every_inclination(ZONE, 1000e3, layout):
            continue
        settled += 1
        for inclination_deg in random.uniform(50, 80, 5):
            assert find_gap(layout.at(1000e3, [0, 0, inclination_deg]), ZONE).has_gap
    assert settled > 15


@pytest.mark.parametrize("half_width_deg", [0.01, 0.3, 2.0])
def test_the_margin_at_a_place_changes_no_faster_than_the_rate(half_width_deg: float) -> None:
    """What the argument in quick_look.py rests on, with elevations from the simulation."""
    from walkersim.exact_coverage.margin import margin_geometry

    random = np.random.default_rng(0)
    layout = delta_layout(7, 5, 3)
    design = layout.at(1000e3, [0, 0, 70.0])
    geometry = margin_geometry(design.orbit_radius_m, ZONE.min_elevation_deg, ZONE.latitude_range_deg)
    for middle_deg in random.uniform(5, 85, 100):
        inclinations_deg = middle_deg + half_width_deg * np.array([-1, -0.4, 0, 0.7, 1])
        elevations_deg = quick_look._elevations_at_a_low_place(
            ZONE, 1000e3, layout, middle_deg, inclinations_deg, random
        )
        margins_deg = np.degrees(geometry.margin(np.sin(np.radians(elevations_deg))))
        rises_deg = margins_deg - margins_deg[2]
        assert rises_deg.max() <= geometry.rate_per_orbit_angle * half_width_deg


def test_a_margin_that_is_not_a_number_settles_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        quick_look, "_elevations_at_a_low_place", lambda *arguments: np.full(len(arguments[4]), np.nan)
    )
    with pytest.raises(ArithmeticError, match="not a finite number"):
        has_a_gap_at_every_inclination(ZONE, 1000e3, delta_layout(7, 5, 3))
