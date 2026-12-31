"""The stored altitude sweeps: this program's against the paper's, and what a figure records about them."""

import json
from pathlib import Path

import pytest

from walkersim.plotting.figures import delta_vs_star, star_validation
from walkersim.plotting.figures.designs import WalkerDesign, read_designs
from walkersim.plotting.figures.stored_sweeps import (
    DELTA_SWEEP,
    PAPER_SWEEP,
    STAR_SWEEP_FOLDER,
    read_deltas,
    sweep_origin,
)


def architecture(design: WalkerDesign) -> tuple[int, int, float]:
    return design.num_planes, design.sats_per_plane, design.phasing


def test_the_delta_sweep_differs_from_the_paper_where_the_paper_s_size_has_gaps_or_axes_matter() -> None:
    """At 16 heights no design of the paper's size covers. At 920 km fewer satellites are enough, because the
    inclinations count from the Earth's own equator: the 8 x 8 found here covers there, and leaves a gap at
    the southern edge in the axes of the year 2000, which the paper used (docs/certificate.md)."""
    differences = {
        paper.orbit_height_km: (paper.num_sats, ours.num_sats)
        for paper, ours in zip(read_deltas(PAPER_SWEEP), read_deltas(DELTA_SWEEP), strict=True)
        if paper.num_sats != ours.num_sats
    }
    assert differences == {
        560: (144, 147),
        570: (140, 144),
        580: (132, 138),
        640: (110, 119),
        650: (110, 119),
        660: (110, 119),
        680: (100, 110),
        690: (100, 108),
        700: (96, 100),
        750: (90, 92),
        850: (75, 76),
        890: (68, 72),
        920: (68, 64),
        980: (56, 60),
        1060: (50, 54),
        1150: (42, 48),
        1160: (42, 46),
    }


def test_the_savings_against_the_paper_s_star_reach_from_minus_5_to_19_percent() -> None:
    """The paper states -2.9 to 19.2."""
    savings_pct = [row.saving_pct for row in delta_vs_star.compare(read_deltas(DELTA_SWEEP), "linearised")]
    assert (round(min(savings_pct), 1), round(max(savings_pct), 1)) == (-5.0, 19.2)


def test_the_stars_in_the_sweep_are_those_computed_for_the_figure() -> None:
    computed = [row.star for row in delta_vs_star.compare(read_deltas(DELTA_SWEEP))]
    stored = read_designs(DELTA_SWEEP, "walker_star_analytical")
    assert [architecture(star) for star in stored] == [architecture(star) for star in computed]


def test_the_star_search_equals_the_formula_at_every_height() -> None:
    pairs = star_validation.read_star_pairs(STAR_SWEEP_FOLDER)
    assert len(pairs) == 71
    assert all(star.num_sats == numerical.num_sats for star, numerical in pairs)
    assert "at 0 of 71 orbit heights, and more at 0" in star_validation.describe_difference(pairs)


def test_the_sidecar_names_the_sweep_its_seed_and_its_commit(tmp_path: Path) -> None:
    delta_vs_star.make_figure(tmp_path)
    sidecar = json.loads((tmp_path / "Comparison_Delta_Star.json").read_text(encoding="utf-8"))
    assert sidecar["command"] == "walkersim figure delta-vs-star"
    assert sidecar["seed"] is None  # nothing in an exact search is random
    summary = json.loads((DELTA_SWEEP.parent / "summary.json").read_text(encoding="utf-8"))
    assert sidecar["config"]["sweep"] == {
        "path": "data/sweeps/regional_delta/optimal_constellations.csv",
        "seed": None,
        "commit": summary["made_with"][0]["git"]["commit"],
        "made_by": "a sweep of this program",
    }


def test_the_paper_s_sweep_can_be_shown_instead(tmp_path: Path) -> None:
    delta_vs_star.make_figure(tmp_path, PAPER_SWEEP)
    sidecar = json.loads((tmp_path / "Comparison_Delta_Star.json").read_text(encoding="utf-8"))
    assert sidecar["command"] == f"walkersim figure delta-vs-star --sweep {PAPER_SWEEP}"
    assert sidecar["seed"] is None
    assert "MATLAB sweep of 2026-05-22" in sidecar["notes"]


def test_the_origin_of_a_resumed_sweep_has_every_commit(tmp_path: Path) -> None:
    states = [{"commit": "a1", "dirty": False}, {"commit": "b2", "dirty": True}]
    summary = {"seed": 3, "made_with": [{"git": git} for git in states]}
    (tmp_path / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    origin = sweep_origin(tmp_path / "optimal_constellations.csv")
    assert (origin.seed, origin.commit) == (3, "a1, b2 with uncommitted changes")


def test_a_missing_sweep_is_reported(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="no such file.*data/sweeps/ of the repository"):
        delta_vs_star.make_figure(tmp_path, tmp_path / "missing.csv")
    with pytest.raises(SystemExit, match="not the folder of a sweep"):
        star_validation.make(tmp_path, tmp_path / "missing")
