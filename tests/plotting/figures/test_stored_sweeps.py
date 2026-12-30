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


def test_the_delta_sweep_finds_the_paper_s_satellite_counts_except_at_1060_km() -> None:
    differences = {
        paper.orbit_height_km: (paper.total_sats, ours.total_sats)
        for paper, ours in zip(read_deltas(PAPER_SWEEP), read_deltas(DELTA_SWEEP), strict=True)
        if paper.total_sats != ours.total_sats
    }
    assert differences == {1060: (50, 52)}


def test_the_representative_has_the_paper_s_architecture_at_54_heights() -> None:
    """At the others several architectures pass, and MATLAB stored the one that was finished first."""
    differ = [
        paper.orbit_height_km
        for paper, ours in zip(read_deltas(PAPER_SWEEP), read_deltas(DELTA_SWEEP), strict=True)
        if architecture(paper) != architecture(ours)
    ]
    # fmt: off
    assert differ == [
        670, 770, 780, 830, 910, 920, 940, 950, 960, 970, 1060, 1090, 1100, 1110, 1120, 1130, 1140,
    ]
    # fmt: on


def test_the_sweep_gives_the_savings_the_paper_states() -> None:
    savings_pct = [row.saving_pct for row in delta_vs_star.compare(read_deltas(DELTA_SWEEP))]
    assert (round(min(savings_pct), 1), round(max(savings_pct), 1)) == (-2.9, 19.2)


def test_the_stars_in_the_sweep_are_those_computed_for_the_figure() -> None:
    computed = [row.star for row in delta_vs_star.compare(read_deltas(DELTA_SWEEP))]
    stored = read_designs(DELTA_SWEEP, "walker_star")
    assert [architecture(star) for star in stored] == [architecture(star) for star in computed]


def test_the_star_search_never_needs_more_satellites_than_the_formula() -> None:
    pairs = star_validation.read_star_pairs(STAR_SWEEP_FOLDER)
    saved = [analytical.total_sats - numerical.total_sats for analytical, numerical in pairs]
    assert (len(saved), min(saved), max(saved)) == (71, 0, 6)
    assert sum(number > 0 for number in saved) == 17
    assert "at 17 of 71 orbit heights (by 1 to 6), and more at 0" in star_validation.describe_difference(
        pairs
    )


def test_the_sidecar_names_the_sweep_its_seed_and_its_commit(tmp_path: Path) -> None:
    delta_vs_star.make_figure(tmp_path)
    sidecar = json.loads((tmp_path / "Comparison_Delta_Star.json").read_text(encoding="utf-8"))
    assert sidecar["command"] == "walkersim figure delta-vs-star"
    assert sidecar["seed"] == 0
    summary = json.loads((DELTA_SWEEP.parent / "summary.json").read_text(encoding="utf-8"))
    assert sidecar["config"]["sweep"] == {
        "path": "data/sweeps/regional_delta/optimal_constellations.csv",
        "seed": 0,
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
