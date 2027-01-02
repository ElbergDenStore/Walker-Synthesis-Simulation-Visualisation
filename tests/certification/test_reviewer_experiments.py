"""The stored experiments for the reviewers (data/reviewer_experiments): they agree with each other, and their
designs cover."""

from pathlib import Path

import pytest

from walkersim.certification.exact_search import read_rows
from walkersim.config import load_config
from walkersim.exact_coverage.exact_check import Design, find_gap
from walkersim.synthesis.candidates import zone_of
from walkersim.synthesis.smallest.layouts import FreeStar
from walkersim.synthesis.sweep_files import read_sweep

DATA = Path(__file__).parents[2] / "data"
EXPERIMENTS = DATA / "reviewer_experiments"
LIMITS, GLOBAL = EXPERIMENTS / "elevation_limits", EXPERIMENTS / "global"
GRID_SWEEPS = {10: LIMITS / "delta_10deg", 20: DATA / "sweeps/regional_delta", 30: LIMITS / "delta_30deg"}
STAR_SWEEPS = {10: LIMITS / "star_10deg", 20: DATA / "sweeps/star", 30: LIMITS / "star_30deg"}
SEARCHES = {
    **{
        f"elevation_limits/every_delta_{limit}deg": sweep / "config.toml"
        for limit, sweep in GRID_SWEEPS.items()
    },
    **{
        f"elevation_limits/smallest_star_{limit}deg": sweep / "config.toml"
        for limit, sweep in STAR_SWEEPS.items()
    },
    "elevation_limits/delta_in_ranges_10deg": LIMITS / "delta_10deg/config.toml",
    "elevation_limits/delta_in_ranges_20deg": LIMITS / "delta_20deg.toml",
    "elevation_limits/delta_in_ranges_30deg": LIMITS / "delta_30deg/config.toml",
    "global/star": GLOBAL / "star.toml",
    "global/delta_to_80deg": GLOBAL / "delta_to_80deg.toml",
    "global/delta_to_82deg": GLOBAL / "delta_to_82deg.toml",
    "global/delta_to_90deg": GLOBAL / "delta_to_90deg.toml",
    "global/every_delta": GLOBAL / "delta_to_90deg.toml",
    "global/low_latitude_in_ranges": GLOBAL / "low_latitude.toml",
    "global/every_low_latitude": GLOBAL / "low_latitude.toml",
    "global/high_latitude_in_ranges": GLOBAL / "high_latitude.toml",
    "global/every_high_latitude": GLOBAL / "high_latitude.toml",
    "grid/every_inclination": DATA / "sweeps/regional_delta/config.toml",
}
"""Each stored search and the configuration that it was made with."""


def counts(path: Path) -> dict[float, int]:
    """Return the smallest number of satellites per orbit height."""
    return {float(row["orbit_height_km"]): int(row["smallest_num_sats"]) for row in read_rows(path)}


def best_design_of(row: dict[str, str], kind: str) -> Design:
    """Return the best design of a row of a stored search."""
    height_m, inclination_deg, phasing = (
        float(row["orbit_height_km"]) * 1e3,
        float(row["best_inclination_deg"]),
        float(row["best_phasing"]),
    )
    planes, sats = int(row["best_num_planes"]), int(row["best_sats_per_plane"])
    if kind == "delta":
        return Design(kind, height_m, inclination_deg, planes, sats, phasing)
    spacing_deg = float(row["best_plane_spacing_deg"])
    return FreeStar(kind, height_m, inclination_deg, planes, sats, phasing, spacing_deg)


def grid_counts(folder: Path) -> dict[float, int]:
    return {one.orbit_height_km: one.selected.num_sats for one in read_sweep(folder).altitudes}


@pytest.mark.parametrize(("name", "config_path"), SEARCHES.items())
def test_every_best_design_covers(name: str, config_path: Path) -> None:
    config = load_config(config_path)
    rows = read_rows(EXPERIMENTS / f"{name}.csv")
    assert {float(row["orbit_height_km"]) for row in rows} == set(config.orbit_height_values_km())
    for row in rows[:: max(len(rows) // 5, 1)]:
        design = best_design_of(row, config.kind)
        assert design.num_planes * design.sats_per_plane == int(row["smallest_num_sats"])
        assert find_gap(design, zone_of(config)).is_covered


@pytest.mark.parametrize("limit_deg", GRID_SWEEPS)
def test_leaving_out_the_steps_and_the_ranges_never_costs_satellites(limit_deg: int) -> None:
    grid = grid_counts(GRID_SWEEPS[limit_deg])
    in_ranges = counts(LIMITS / f"delta_in_ranges_{limit_deg}deg.csv")
    every = counts(LIMITS / f"every_delta_{limit_deg}deg.csv")
    assert len(grid) == 71 and grid.keys() == in_ranges.keys() == every.keys()
    assert all(every[height] <= in_ranges[height] <= grid[height] for height in grid)


@pytest.mark.parametrize("limit_deg", STAR_SWEEPS)
def test_no_star_of_the_formula_is_smaller_than_the_smallest_star(limit_deg: int) -> None:
    formula, smallest = (
        grid_counts(STAR_SWEEPS[limit_deg]),
        counts(LIMITS / f"smallest_star_{limit_deg}deg.csv"),
    )
    assert all(smallest[height] <= formula[height] for height in formula)


def test_the_grid_of_inclinations_costs_satellites_at_two_heights_only() -> None:
    """Both designs that the grid misses lie between two of its steps, with margins of 0.001 and 0.006°.
    At the heights of the paper's table nothing changes, neither with every inclination nor with finer steps.
    """
    grid = grid_counts(GRID_SWEEPS[20])
    every_inclination = counts(EXPERIMENTS / "grid/every_inclination.csv")
    differences = {
        height: (grid[height], every_inclination[height])
        for height in grid
        if grid[height] != every_inclination[height]
    }
    assert differences == {890: (72, 70), 1040: (56, 54)}
    fine = grid_counts(EXPERIMENTS / "grid/fine_inclination")
    assert fine == {height: grid[height] for height in (500, 700, 1000, 1200)}
