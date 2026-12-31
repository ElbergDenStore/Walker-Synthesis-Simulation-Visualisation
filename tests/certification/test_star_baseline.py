"""The smallest half-stagger Star, and the numbers that docs/baseline.md states."""

import csv
from pathlib import Path

import numpy as np
import pytest

from walkersim.certification import star_baseline
from walkersim.exact_coverage.exact_check import ZoneRequirement, check_exactly
from walkersim.geometry.plane_spacing import designed_seam_ratio
from walkersim.synthesis.analytical import design_walker_star
from walkersim.synthesis.smallest.best_angles import best_design
from walkersim.synthesis.smallest.layouts import STAR_FAMILIES, StarLayout

TABLE = Path(__file__).parents[2] / "data/baseline/walker_star.csv"
HALF_STAGGER = STAR_FAMILIES["half-stagger"]
REGION = ZoneRequirement((54 + 35 / 60, 83 + 40 / 60), 20.0, "equator_of_date")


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
    saved = column(rows, "ellipsoidal_num_sats") - column(rows, "half_stagger_num_sats")
    assert len(saved) == 71 and saved.min() == 0
    assert np.count_nonzero(saved) == 32
    assert column(rows, "half_stagger_margin_deg").min() > 0


@pytest.mark.parametrize("orbit_height_km", [960, 1200])
def test_the_stored_rows_are_computed_again(rows, orbit_height_km: int) -> None:
    stored = next(row for row in rows if row["orbit_height_km"] == str(orbit_height_km))
    for name, value in star_baseline.formula_columns(REGION, orbit_height_km).items():
        # The search stops within 0.001 degrees of the lowest margin.
        assert float(value) == pytest.approx(float(stored[name]), abs=0.0011), name


def test_a_wide_seam_lets_a_smaller_star_cover_at_1180_km() -> None:
    smallest = best_design(REGION, 1180e3, HALF_STAGGER.layout(4, 12))
    assert design_walker_star(1180e3, 54 + 35 / 60, 20).num_sats == 52
    seam_ratio = 180 / smallest.best.plane_spacing_deg - 3
    assert seam_ratio > 1.2 * designed_seam_ratio(1180e3, 90, 12, 54 + 35 / 60, 20)
    assert smallest.margin_deg > 0.3


@pytest.mark.parametrize(
    ("orbit_height_km", "layout", "spacing_deg"),
    [(570, HALF_STAGGER.layout(7, 19), 26.6203), (720, HALF_STAGGER.layout(5, 19), 36.4009)],
)
def test_the_table_has_the_stars_that_cover_at_almost_one_spacing_only(
    rows, orbit_height_km: int, layout: StarLayout, spacing_deg: float
) -> None:
    """The spacings are those that an independent search with other code found."""
    angles_deg = (spacing_deg, 180 / layout.sats_per_plane, 90)
    assert check_exactly(layout.at(orbit_height_km * 1e3, angles_deg), REGION).is_covered
    stored = next(row for row in rows if row["orbit_height_km"] == str(orbit_height_km))
    assert int(stored["half_stagger_num_sats"]) == layout.num_planes * layout.sats_per_plane
    assert float(stored["half_stagger_node_spacing_deg"]) == pytest.approx(spacing_deg, abs=0.003)


def test_missing_stored_results_are_named_before_anything_is_computed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(FileNotFoundError, match="smallest_star_20deg.csv is missing. Run this command from"):
        star_baseline.write_baseline(tmp_path / "table.csv", 1)
