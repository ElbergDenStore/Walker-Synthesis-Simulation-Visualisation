"""The smallest polar Star, and the numbers that docs/baseline.md states."""

import csv
from pathlib import Path

import numpy as np
import pytest

from walkersim.synthesis.analytical import design_walker_star
from walkersim.synthesis.plane_spacing import designed_seam_ratio

exact_check = pytest.importorskip(
    "walkersim.certification.exact_check", reason="this branch has no exact coverage check"
)
star_baseline = pytest.importorskip("walkersim.synthesis.star_baseline")

TABLE = Path(__file__).parents[2] / "data/baseline/walker_star.csv"
REGION = exact_check.ZoneRequirement((54 + 35 / 60, 83 + 40 / 60), 20.0, "sidereal_rotation")


@pytest.fixture(scope="module")
def rows() -> list[dict[str, str]]:
    with TABLE.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def column(rows: list[dict[str, str]], name: str) -> np.ndarray:
    return np.array([float(row[name]) for row in rows])


def test_which_rules_leave_gaps(rows) -> None:
    has_gap = {
        rule: column(rows, "orbit_height_km")[column(rows, f"{rule}_margin_deg") < 0].tolist()
        for rule in ("ellipsoidal", "spherical_geocentric", "linearised", "spherical")
    }
    assert has_gap == {
        "ellipsoidal": [],
        "spherical_geocentric": [],
        "linearised": [],
        "spherical": [520, 600, 720, 760, 960, 990, 1040, 1070],
    }


def test_the_smallest_star_needs_fewer_satellites_than_the_formula_at_32_heights(rows) -> None:
    saved = column(rows, "ellipsoidal_num_sats") - column(rows, "smallest_num_sats")
    assert len(saved) == 71 and saved.min() == 0
    assert np.count_nonzero(saved) == 32
    assert column(rows, "smallest_margin_deg").min() > 0


@pytest.mark.parametrize("orbit_height_km", [960, 1200])
def test_the_stored_rows_are_computed_again(rows, orbit_height_km: int) -> None:
    stored = next(row for row in rows if row["orbit_height_km"] == str(orbit_height_km))
    computed = star_baseline.row_of_height(REGION, orbit_height_km)
    for name, value in computed.items():
        # The search stops within 0.001 degrees of the lowest margin and 0.01 of the best spacing.
        assert float(value) == pytest.approx(float(stored[name]), abs=0.011), name


def test_a_wide_seam_lets_a_smaller_star_cover_at_1180_km() -> None:
    smallest = star_baseline.smallest_polar_star(1180e3, REGION)
    assert (smallest.num_planes, smallest.sats_per_plane) == (4, 12)
    assert design_walker_star(1180e3, 54 + 35 / 60, 20).num_sats == 52
    seam_ratio = 180 / smallest.node_spacing_deg - 3
    assert seam_ratio > 1.2 * designed_seam_ratio(1180e3, 90, 12, 54 + 35 / 60, 20)
    assert star_baseline.lowest_margin_deg(smallest.orbits(1180e3), 12, REGION) > 0.3
