"""`walkersim synthesize explain` says in words what the search recorded."""

import json
import re
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from tests.synthesis.test_exact_search import SMALL_SEARCH
from tests.synthesis.test_sweep import SMALL_SWEEP
from walkersim.cli import main as walkersim_main
from walkersim.config import EvenlySpaced, SmallestSearchConfig, SynthesisConfig
from walkersim.config.presets import load_preset
from walkersim.config.toml_files import save_config
from walkersim.simulate import simulate
from walkersim.synthesis.candidates import candidate_grid
from walkersim.synthesis.explain import constellation_of, find_candidate, simulation_of
from walkersim.synthesis.explanation import explain_design
from walkersim.synthesis.gridsearch import gridsearch


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    save_config(SMALL_SWEEP, tmp_path / "config.toml")
    return tmp_path


def explain(folder: Path, *design: float, options: tuple[str, ...] = ("--orbit-height-km", "1200")) -> int:
    """Explain planes, satellites per plane, inclination and, if given, phasing."""
    names = ("--planes", "--sats-per-plane", "--inclination-deg", "--phasing")
    arguments = [str(part) for pair in zip(names, design, strict=False) for part in pair]
    return walkersim_main(["synthesize", "explain", str(folder), *arguments, *options])


def test_it_gives_the_reason_the_search_found(tmp_path: Path, capsys) -> None:
    config = replace(SMALL_SWEEP, closer_look=False)  # so that a stage finds the gap
    save_config(config, tmp_path / "config.toml")
    result = gridsearch(replace(config, target_num_candidates=1000), 1200e3)
    closest = result.sizes[0].closest
    design = (closest.num_planes, closest.sats_per_plane, closest.inclination_deg, closest.phasing)
    assert explain(tmp_path, *design) == 0
    text = capsys.readouterr().out
    assert f"Walker Delta 4 x 12 = 48 satellites, phasing {closest.phasing:g}" in text
    assert "Fails." in text
    assert f"latitude {closest.latitude_deg:.2f}, longitude {closest.longitude_deg:.2f}" in text
    assert f"the highest stood at {closest.best_elevation_deg:.4f} degrees" in text
    assert f"({closest.stage}: " in text
    assert f"from start time {closest.start_time + 1} of 3, after {closest.num_samples:,} samples" in text


def test_it_says_that_a_design_passes_and_from_how_many_start_times(folder: Path, capsys) -> None:
    passing = gridsearch(SMALL_SWEEP, 1200e3).passing[0]
    design = [passing[name].item() for name in ("num_planes", "sats_per_plane", "inclination_deg", "phasing")]
    options = ("--orbit-height-km", "1200", "--start-times", "5", "--draw", str(folder / "gap.png"))
    assert explain(folder, *design, options=options) == 0
    text = capsys.readouterr().out
    assert "No gap found among the sampled users: " in text
    assert "No gap is found from 5 of 5 start times." in text
    assert "There is no gap to draw." in text


def test_it_draws_the_gap(folder: Path, capsys) -> None:
    options = ("--orbit-height-km", "600", "--draw", str(folder / "gap.png"))
    assert explain(folder, 4, 12, 76, 0, options=options) == 0
    sidecar = json.loads((folder / "gap.json").read_text(encoding="utf-8"))
    assert sidecar["command"].startswith("walkersim synthesize explain ")
    assert "had no satellite" in sidecar["notes"]
    assert sidecar["config"]["view"]["users"] == "covered"
    assert sidecar["config"]["view"]["mark_center"] == "Worst Gap"  # the ring around a gap that may be tiny
    assert sidecar["config"]["simulation"]["users"]["kind"] == SMALL_SWEEP.user_layout == "spiral"


SMALL_STAR_SEARCH = replace(
    load_preset("star"), num_planes_range=(4, 5), sats_per_plane_range=(12, 16), orbit_heights_km=(1000.0,)
)


@pytest.mark.parametrize(
    ("config", "orbit_height_m"),
    [
        (SMALL_SWEEP, 1200e3),
        (replace(SMALL_SWEEP, user_layout="equal_area", moment_layout="even"), 1200e3),
        (replace(SMALL_SWEEP, closer_look=False), 1200e3),
        (SMALL_SEARCH, 1200e3),
        (SMALL_STAR_SEARCH, 1000e3),
    ],
    ids=["spiral", "equal_area", "stages_only", "exact", "exact_star"],
)
def test_the_gap_shows_in_the_simulation_of_the_design(
    config: SynthesisConfig, orbit_height_m: float
) -> None:
    result = gridsearch(replace(config, target_num_candidates=1000), orbit_height_m)
    rejected = result.candidates[~result.is_passing]
    assert len(rejected) >= 5
    for candidate in rejected:
        _, gap = explain_design(config, orbit_height_m, candidate)
        simulation = simulation_of(config, orbit_height_m, candidate, gap)
        found = simulate(simulation)
        distance_deg = np.hypot(
            found.users.latitude_deg - gap.latitude_deg, found.users.longitude_deg - gap.longitude_deg
        )
        user = distance_deg.argmin()
        assert distance_deg[user] < 1e-9
        assert found.coverage.min_visible_satellites[user] == 0
        # A configuration takes no step below 1 ms, so an earlier gap is met only to within half of it.
        distance_s = np.abs(found.times_s - gap.seconds_since_start).min()
        assert distance_s == 0 or (gap.seconds_since_start < 1e-3 and distance_s <= 0.5e-3)
        assert simulation.start_time_utc == gap.start_time_utc


def test_the_picture_of_an_exact_gap_has_a_user_in_it(tmp_path: Path) -> None:
    save_config(SMALL_SEARCH, tmp_path / "config.toml")
    options = ("--orbit-height-km", "600", "--draw", str(tmp_path / "gap.png"))
    assert explain(tmp_path, 6, 6, 72, 0, options=options) == 0
    sidecar = json.loads((tmp_path / "gap.json").read_text(encoding="utf-8"))
    camera, users = sidecar["config"]["camera"], sidecar["config"]["users"]
    assert users["latitude_deg"][-1] == camera["latitude_deg"]
    assert users["longitude_deg"][-1] == camera["longitude_deg"]
    assert "The last user stands at that place." in sidecar["notes"]
    assert "users" not in sidecar["config"]["simulation"], "those of the configuration are not in the picture"


def test_a_star_keeps_its_planes_in_a_simulation_of_another_region() -> None:
    star = constellation_of(SMALL_STAR_SEARCH, 1000e3, candidate_grid(SMALL_STAR_SEARCH)[0])
    assert star.seam_latitude_deg == SMALL_STAR_SEARCH.latitude_range_deg[0]
    assert star.phasing is None


def test_inclinations_may_descend() -> None:
    config = replace(SMALL_SWEEP, inclination_deg=EvenlySpaced(first=80, last=70, count=11))
    assert find_candidate(config, 4, 13, 76.2, 2)["inclination_deg"] == 76


def test_the_nearest_inclination_of_the_grid_is_taken() -> None:
    assert find_candidate(SMALL_SWEEP, 4, 13, 76.2, 2)["inclination_deg"] == 76
    assert find_candidate(SMALL_SWEEP, 4, 13, 76.9, 2) in candidate_grid(SMALL_SWEEP)


@pytest.mark.parametrize(
    ("design", "options", "message"),
    [
        ((6, 12, 76, 2), ("--orbit-height-km", "1200"), "did not include this design"),
        ((4, 12, 60, 2), ("--orbit-height-km", "1200"), "did not include this design"),
        ((4, 12, 76, 2), (), "several orbit heights"),
        ((4, 12, 76), ("--orbit-height-km", "1200"), "needs its --phasing: a whole number from 0 to 3"),
        ((4, 12, 76, 2), ("--orbit-height-km", "600", "700", "--draw", "x.png"), "--draw shows one gap"),
    ],
)
def test_a_wrong_question_is_reported(folder: Path, capsys, design, options, message: str) -> None:
    assert explain(folder, *design, options=options) == 1
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    ("name", "message"),
    [("gap.pdf", "saved as .png only"), ("summary.png", "summary.json is not of a figure")],
)
def test_a_picture_that_cannot_be_saved_is_reported_before_the_design_is_judged(
    folder: Path, capsys, name: str, message: str
) -> None:
    (folder / "summary.json").write_text("{}", encoding="utf-8")
    options = ("--orbit-height-km", "600", "--draw", str(folder / name))
    assert explain(folder, 4, 12, 76, 0, options=options) == 1
    printed = capsys.readouterr()
    assert message in printed.err
    assert printed.out == ""


def test_a_picture_that_fails_to_be_written_is_reported(folder: Path, capsys) -> None:
    (folder / "file").touch()
    options = ("--orbit-height-km", "600", "--draw", str(folder / "file/gap.png"))
    assert explain(folder, 4, 12, 76, 0, options=options) == 1
    printed = capsys.readouterr()
    assert "Fails." in printed.out
    assert "walkersim synthesize explain: " in printed.err


def test_the_inclination_is_the_stored_one(tmp_path: Path, capsys) -> None:
    inclinations = EvenlySpaced(first=70, last=80, count=111)
    save_config(replace(SMALL_SEARCH, inclination_deg=inclinations), tmp_path / "config.toml")
    assert explain(tmp_path, 6, 6, 77.4545, 0) == 0
    stated_deg = float(re.search(r"inclination (\S+) degrees", capsys.readouterr().out)[1])
    assert stated_deg == inclinations.values()[82]


def test_a_star_has_no_phasing_to_choose(tmp_path: Path, capsys) -> None:
    save_config(load_preset("star"), tmp_path / "config.toml")
    assert explain(tmp_path, 4, 16, 90, 2, options=("--orbit-height-km", "1000")) == 1
    assert "a Walker Star has no --phasing to choose" in capsys.readouterr().err
    assert explain(tmp_path, 4, 16, 90, options=("--orbit-height-km", "1000", "1010")) == 0
    assert capsys.readouterr().out.count("Walker Star 4 x 16 = 64 satellites") == 2


def test_another_folder_is_named(tmp_path: Path, capsys) -> None:
    assert explain(tmp_path / "nowhere", 4, 16, 90) == 1
    assert "nowhere is not the folder of a search" in capsys.readouterr().err


def test_a_design_of_a_search_without_a_grid_is_explained(tmp_path: Path, capsys) -> None:
    config = SmallestSearchConfig(
        kind="both", orbit_heights_km=(1000,), latitude_range_deg=(59.8, 83.6), min_elevation_deg=20
    )
    save_config(config, tmp_path / "config.toml")
    design = ["--planes", "4", "--inclination-deg", "78.65"]
    asked = ["synthesize", "explain", str(tmp_path), *design]
    assert walkersim_main([*asked, "--sats-per-plane", "13", "--phasing", "3"]) == 0
    assert "Covers the region" in capsys.readouterr().out
    assert walkersim_main([*asked, "--sats-per-plane", "12", "--phasing", "3"]) == 0
    assert "Fails. The worst gap is at latitude" in capsys.readouterr().out
    assert walkersim_main([*asked, "--sats-per-plane", "13"]) == 1
    assert "a Walker Delta with its --phasing, or a Walker Star with its" in capsys.readouterr().err


def test_a_star_with_any_distance_between_its_planes_is_explained_and_drawn(tmp_path: Path, capsys) -> None:
    config = SmallestSearchConfig(
        kind="star", orbit_heights_km=(1000,), latitude_range_deg=(59.8, 83.6), min_elevation_deg=20
    )
    save_config(config, tmp_path / "config.toml")
    star = ["--planes", "4", "--inclination-deg", "90", "--plane-spacing-deg", "46.49"]
    asked = ["synthesize", "explain", str(tmp_path), *star]
    assert walkersim_main([*asked, "--sats-per-plane", "13"]) == 0
    said = capsys.readouterr().out
    assert "planes 46.49 degrees apart" in said and "Covers the region" in said
    assert walkersim_main([*asked, "--sats-per-plane", "12", "--draw", str(tmp_path / "gap.png")]) == 0
    assert "Fails. The worst gap is at latitude" in capsys.readouterr().out
    sidecar = json.loads((tmp_path / "gap.json").read_text(encoding="utf-8"))
    ratio = sidecar["config"]["simulation"]["constellation"]["seam_ratio"]
    assert 180 / (3 + ratio) == pytest.approx(46.49)
