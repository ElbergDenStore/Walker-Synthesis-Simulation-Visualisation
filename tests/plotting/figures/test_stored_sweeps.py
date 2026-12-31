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


def test_the_delta_sweep_finds_the_paper_s_satellite_counts_except_at_seven_heights() -> None:
    """At 920 km because the inclinations count from the Earth's own equator: the 8 x 8 found here covers
    there, and leaves a gap at the southern edge in the axes of the year 2000, which the paper used. At the
    other six the size found here is too small. The one or two designs that pass have a gap at latitudes
    between the rows of users (data/sweeps/README.md)."""
    differences = {
        paper.orbit_height_km: (paper.num_sats, ours.num_sats)
        for paper, ours in zip(read_deltas(PAPER_SWEEP), read_deltas(DELTA_SWEEP), strict=True)
        if paper.num_sats != ours.num_sats
    }
    assert differences == {
        520: (161, 153),
        740: (92, 90),
        780: (90, 80),
        840: (76, 75),
        920: (68, 64),
        1050: (54, 52),
        1120: (50, 48),
    }


def test_the_representative_has_the_paper_s_architecture_at_59_heights() -> None:
    """Of the others, seven have another size. At 670 and 940 km the paper's design passes, but only in
    bands of two neighbouring inclinations, so another one is shown. From 1090 to 1110 km only the phasing
    differs."""
    differ = [
        paper.orbit_height_km
        for paper, ours in zip(read_deltas(PAPER_SWEEP), read_deltas(DELTA_SWEEP), strict=True)
        if architecture(paper) != architecture(ours)
    ]
    assert differ == [520, 670, 740, 780, 840, 920, 940, 1050, 1090, 1100, 1110, 1120]


def test_the_sweep_gives_the_savings_the_paper_states() -> None:
    savings_pct = [row.saving_pct for row in delta_vs_star.compare(read_deltas(DELTA_SWEEP), "linearised")]
    assert (round(min(savings_pct), 1), round(max(savings_pct), 1)) == (-2.9, 19.2)


def test_the_stars_in_the_sweep_are_those_computed_for_the_figure() -> None:
    computed = [row.star for row in delta_vs_star.compare(read_deltas(DELTA_SWEEP))]
    stored = read_designs(DELTA_SWEEP, "walker_star_analytical")
    assert [architecture(star) for star in stored] == [architecture(star) for star in computed]


def test_the_star_search_equals_the_formula_except_at_two_heights() -> None:
    """At 520 and 720 km the best satellite of the design it accepts is 0.0006 and 0.002 degrees too low for
    a user at the southern edge at the worst moment, which the samples miss."""
    pairs = star_validation.read_star_pairs(STAR_SWEEP_FOLDER)
    saved = {numerical.orbit_height_km: star.num_sats - numerical.num_sats for star, numerical in pairs}
    assert len(saved) == 71
    assert {height_km: number for height_km, number in saved.items() if number != 0} == {520: 6, 720: 2}
    assert "at 2 of 71 orbit heights (by 2 to 6), and more at 0" in star_validation.describe_difference(pairs)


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
