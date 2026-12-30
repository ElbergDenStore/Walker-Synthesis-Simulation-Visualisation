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


def test_the_delta_sweep_finds_the_paper_s_satellite_counts_except_at_four_heights() -> None:
    """There the paper's size rests on designs that this program has seen fail: from three start times it met
    a gap of less than 0.1 degrees, which one start time can miss."""
    differences = {
        paper.orbit_height_km: (paper.num_sats, ours.num_sats)
        for paper, ours in zip(read_deltas(PAPER_SWEEP), read_deltas(DELTA_SWEEP), strict=True)
        if paper.num_sats != ours.num_sats
    }
    assert differences == {570: (140, 144), 640: (110, 120), 1060: (50, 52), 1150: (42, 48)}


def test_the_representative_has_the_paper_s_architecture_at_60_heights() -> None:
    """From 1090 to 1120 km only the phasing differs. At 570, 640, 670, 1060 and 1150 km the paper's design
    fails here. At 770 and 940 km it passes, but not at the next inclination, so another one is shown."""
    differ = [
        paper.orbit_height_km
        for paper, ours in zip(read_deltas(PAPER_SWEEP), read_deltas(DELTA_SWEEP), strict=True)
        if architecture(paper) != architecture(ours)
    ]
    assert differ == [570, 640, 670, 770, 940, 1060, 1090, 1100, 1110, 1120, 1150]


def test_the_sweep_gives_the_savings_the_paper_states() -> None:
    savings_pct = [row.saving_pct for row in delta_vs_star.compare(read_deltas(DELTA_SWEEP), "linearised")]
    assert (round(min(savings_pct), 1), round(max(savings_pct), 1)) == (-2.9, 19.2)


def test_the_stars_in_the_sweep_are_those_computed_for_the_figure() -> None:
    computed = [row.star for row in delta_vs_star.compare(read_deltas(DELTA_SWEEP))]
    stored = read_designs(DELTA_SWEEP, "walker_star")
    assert [architecture(star) for star in stored] == [architecture(star) for star in computed]


@pytest.mark.xfail(
    strict=True,
    reason="690 km: the stored search used the old seam and the axis of the year 2000. The 102 satellites "
    "of the formula then leave a gap, and it found 108. A search about the Earth's own axis replaces it",
)
def test_the_star_search_never_needs_more_satellites_than_the_formula() -> None:
    pairs = star_validation.read_star_pairs(STAR_SWEEP_FOLDER)
    saved = [analytical.num_sats - numerical.num_sats for analytical, numerical in pairs]
    assert (len(saved), min(saved), max(saved)) == (71, 0, 6)
    assert sum(number > 0 for number in saved) == 3
    assert "at 3 of 71 orbit heights (by 1 to 6), and more at 0" in star_validation.describe_difference(pairs)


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
