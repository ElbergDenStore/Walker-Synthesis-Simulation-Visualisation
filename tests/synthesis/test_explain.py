"""`walkersim synthesize explain` says in words what the search recorded."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from tests.synthesis.test_sweep import SMALL_SWEEP
from walkersim.cli import main as walkersim_main
from walkersim.config.presets import load_preset
from walkersim.config.toml_files import save_config
from walkersim.synthesis.candidates import candidate_grid
from walkersim.synthesis.explain import find_candidate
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


def test_it_gives_the_reason_the_search_found(folder: Path, capsys) -> None:
    result = gridsearch(replace(SMALL_SWEEP, target_num_candidates=1000), 1200e3)
    closest = result.sizes[0].closest
    design = (closest.num_planes, closest.sats_per_plane, closest.inclination_deg, closest.phasing)
    assert explain(folder, *design) == 0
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


def test_a_star_has_no_phasing_to_choose(tmp_path: Path, capsys) -> None:
    save_config(load_preset("star"), tmp_path / "config.toml")
    assert explain(tmp_path, 4, 16, 90, 2, options=("--orbit-height-km", "1000")) == 1
    assert "a Walker Star has no --phasing to choose" in capsys.readouterr().err
    assert explain(tmp_path, 4, 16, 90, options=("--orbit-height-km", "1000", "1010")) == 0
    assert capsys.readouterr().out.count("Walker Star 4 x 16 = 64 satellites") == 2


def test_another_folder_is_named(tmp_path: Path, capsys) -> None:
    assert explain(tmp_path / "nowhere", 4, 16, 90) == 1
    assert "nowhere is not the folder of a search" in capsys.readouterr().err
