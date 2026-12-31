"""Deciding all inclinations of a layout together gives what an exact check of each one gives."""

from dataclasses import replace

import numpy as np
import pytest

from walkersim.config import EvenlySpaced, load_preset
from walkersim.synthesis import layout_evaluation
from walkersim.synthesis.candidates import candidate_grid
from walkersim.synthesis.exact_evaluation import MARGIN_TOLERANCE_deg, evaluate_exactly
from walkersim.synthesis.layout_evaluation import evaluate_layout, layouts_of
from walkersim.synthesis.outcomes import outcomes_of
from walkersim.synthesis.rejections import NOT_REJECTED

ARCTIC = replace(
    load_preset("regional_delta"), inclination_deg=EvenlySpaced(first=60, last=90, count=31), min_num_sats=0
)
EQUATORIAL = replace(
    load_preset("global_delta"), inclination_deg=EvenlySpaced(first=0, last=60, count=31), min_num_sats=0
)


@pytest.mark.parametrize(
    ("config", "orbit_height_m", "planes", "sats_per_plane"),
    [(ARCTIC, 1200e3, 7, 6), (ARCTIC, 1000e3, 4, 14), (EQUATORIAL, 1500e3, 6, 9)],
)
def test_the_verdicts_and_margins_equal_a_check_of_each_candidate(
    config, orbit_height_m: float, planes: int, sats_per_plane: int
) -> None:
    config = replace(
        config, num_planes_range=(planes, planes), sats_per_plane_range=(sats_per_plane, sats_per_plane)
    )
    layouts = layouts_of(config, candidate_grid(config))
    assert [len(layout) for layout in layouts] == [31] * planes
    num_covering = 0
    for layout in layouts:
        together = evaluate_layout(config, orbit_height_m, layout)
        each = outcomes_of([evaluate_exactly(config, orbit_height_m, candidate) for candidate in layout])
        np.testing.assert_array_equal(together.rejections["stage"], each.rejections["stage"])
        np.testing.assert_allclose(together.margin_deg, each.margin_deg, atol=MARGIN_TOLERANCE_deg)
        is_rejected = together.rejections["stage"] == 0
        assert (together.rejections["best_elevation_deg"][is_rejected] < config.min_elevation_deg).all()
        assert (together.num_samples > 0).all()
        num_covering += np.count_nonzero(together.rejections["stage"] == NOT_REJECTED)
    assert 0 < num_covering < 31 * planes


def test_a_gap_too_shallow_to_be_certain_does_not_reject_the_others(monkeypatch) -> None:
    """Every other inclination must then get a check of its own."""
    config = replace(ARCTIC, num_planes_range=(2, 2), sats_per_plane_range=(3, 3))
    layout = layouts_of(config, candidate_grid(config))[0]
    checked = []

    def check(config, orbit_height_m, candidate):
        checked.append(float(candidate["inclination_deg"]))
        return evaluate_exactly(config, orbit_height_m, candidate)

    monkeypatch.setattr(layout_evaluation, "evaluate_exactly", check)
    evaluate_layout(config, 800e3, layout)
    assert len(checked) == 1
    checked.clear()
    just_below = config.min_elevation_deg - 1e-7
    monkeypatch.setattr(
        layout_evaluation._core,
        "best_elevations_deg",
        lambda orbits, inclinations, *place: np.full(len(inclinations), just_below),
    )
    evaluate_layout(config, 800e3, layout)
    assert sorted(checked) == layout["inclination_deg"].tolist()


def test_each_inclination_of_a_star_is_a_layout_of_its_own() -> None:
    config = replace(
        load_preset("star"),
        num_planes_range=(6, 7),
        sats_per_plane_range=(8, 8),
        inclination_deg=EvenlySpaced(first=85, last=90, count=3),
    )
    grid = candidate_grid(config)
    assert [len(layout) for layout in layouts_of(config, grid)] == [1] * len(grid)
