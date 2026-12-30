"""The candidate grid: which constellations are in it, and their order."""

from dataclasses import replace

import numpy as np

from walkersim.config.presets import load_preset
from walkersim.config.synthesis import EvenlySpaced
from walkersim.synthesis.candidates import candidate_grid, tiers

SMALL_DELTA = replace(
    load_preset("regional_delta"),
    num_planes_range=(1, 3),
    sats_per_plane_range=(2, 3),
    inclination_deg=EvenlySpaced(first=70, last=80, count=2),
)


def test_fewest_satellites_come_first_and_then_planes_phasing_inclination() -> None:
    grid = candidate_grid(SMALL_DELTA)
    columns = grid[["num_planes", "sats_per_plane", "phasing", "inclination_deg"]].tolist()
    assert columns[:8] == [
        (1, 2, 0, 70),
        (1, 2, 0, 80),
        (1, 3, 0, 70),
        (1, 3, 0, 80),
        (2, 2, 0, 70),
        (2, 2, 0, 80),
        (2, 2, 1, 70),
        (2, 2, 1, 80),
    ]
    np.testing.assert_array_equal(grid["index"], np.arange(24))
    np.testing.assert_array_equal(grid["total_sats"], grid["num_planes"] * grid["sats_per_plane"])


def test_a_star_has_one_phasing_per_number_of_planes() -> None:
    grid = candidate_grid(replace(SMALL_DELTA, kind="star"))
    assert len(grid) == 3 * 2 * 2
    np.testing.assert_array_equal(grid["phasing"], grid["num_planes"] / 2)


def test_the_paper_grid_has_the_size_stated_in_the_paper() -> None:
    assert len(candidate_grid(load_preset("regional_delta"))) == 863_136


def test_tiers_divide_the_grid_by_number_of_satellites() -> None:
    grid = candidate_grid(SMALL_DELTA)
    sizes = [np.unique(grid["total_sats"][tier]).tolist() for tier in tiers(grid)]
    assert sizes == [[2], [3], [4], [6], [9]]
    np.testing.assert_array_equal(np.concatenate([grid[tier] for tier in tiers(grid)]), grid)
    assert tiers(grid[:0]) == []
