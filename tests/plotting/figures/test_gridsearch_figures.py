"""The gridsearch figures: what is stored of a search, and which points each figure shows."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from tests.plotting.test_save import png_size_px
from walkersim.cli import main
from walkersim.config import load_preset, save_config
from walkersim.config.synthesis import EvenlySpaced
from walkersim.plotting.figures import gridsearch_figures
from walkersim.plotting.figures.gridsearch_files import (
    StoredGridsearch,
    read_gridsearch,
    write_gridsearch,
)
from walkersim.synthesis.candidates import candidate_grid
from walkersim.synthesis.gridsearch_result import GridsearchResult
from walkersim.synthesis.rejections import NOT_REJECTED, REJECTION_DTYPE, summarise_size
from walkersim.synthesis.stages import stages_of
from walkersim.synthesis.sweep import sweep

# 2 or 3 planes of 3 or 4 satellites at two inclinations. The search skips 6 satellites and ends after 9.
CONFIG = replace(
    load_preset("regional_delta"),
    verification="sampled",
    num_planes_range=(2, 3),
    sats_per_plane_range=(3, 4),
    inclination_deg=EvenlySpaced(first=70, last=80, count=2),
    min_num_sats=8,
    target_num_candidates=2,
)
# (planes, satellites per plane, phasing, inclination) of the designs that pass
PASSING = [(2, 4, 1, 70.0), (3, 3, 2, 70.0), (3, 3, 2, 80.0)]


@pytest.fixture
def result() -> GridsearchResult:
    """A search made by hand: 4 candidates of 8 satellites and 6 of 9, of which `PASSING` pass."""
    grid = candidate_grid(CONFIG)
    evaluated = grid[(grid["num_sats"] >= 8) & (grid["num_sats"] <= 9)]
    columns = ["num_planes", "sats_per_plane", "phasing", "inclination_deg"]
    has_passed = np.array([tuple(row) in PASSING for row in evaluated[columns].tolist()])
    rejections = np.zeros(len(evaluated), REJECTION_DTYPE)
    rejections["stage"] = np.where(has_passed, NOT_REJECTED, 0)
    rejections["latitude_deg"] = 60
    num_samples = np.where(has_passed[:, None], 1000, [200, 0, 0])
    stage_names = tuple(stage.name for stage in stages_of(CONFIG))
    return GridsearchResult(
        config=CONFIG,
        orbit_height_m=1000e3,
        stage_names=stage_names,
        full_grid_size=len(grid),
        reduced_grid_size=int(np.count_nonzero(grid["num_sats"] >= 8)),
        candidates=evaluated,
        rejections=rejections,
        margin_deg=np.full(len(evaluated), np.nan),
        coverage_pct=np.where(has_passed[:, None], 100.0, np.nan) * np.ones(3),
        num_samples=num_samples,
        evaluation_time_s=np.where(num_samples == 0, np.nan, 0.5),
        sizes=tuple(
            summarise_size(
                evaluated[evaluated["num_sats"] == size],
                rejections[evaluated["num_sats"] == size],
                stage_names,
                CONFIG.latitude_range_deg,
            )
            for size in (8, 9)
        ),
        wall_time_s=8.0,
    )


@pytest.fixture
def folder(result: GridsearchResult, tmp_path: Path) -> Path:
    write_gridsearch(result, tmp_path / "search", num_threads=3)
    return tmp_path / "search"


def test_a_grid_search_and_a_search_do_not_replace_each_other(
    result: GridsearchResult, folder: Path, tmp_path: Path
) -> None:
    summary = (folder / "summary.json").read_bytes()
    with pytest.raises(FileExistsError, match="holds a grid search at one orbit height"):
        sweep(result.config, folder)
    assert (folder / "summary.json").read_bytes() == summary

    save_config(result.config, tmp_path / "config.toml")
    with pytest.raises(FileExistsError, match="holds a grid search"):
        write_gridsearch(result, tmp_path, num_threads=3)


@pytest.fixture
def search(folder: Path) -> StoredGridsearch:
    return read_gridsearch(folder)


def test_reading_gives_back_the_evaluated_and_the_passing_candidates(
    result: GridsearchResult, search: StoredGridsearch
) -> None:
    assert search.config == CONFIG
    assert search.orbit_height_m == 1000e3
    assert search.evaluated.tolist() == result.candidates.tolist()
    assert search.passing.tolist() == result.passing.tolist()
    assert len(search.passing) == len(PASSING)


def test_the_summary_and_the_tiers_count_the_candidates_per_stage(folder: Path) -> None:
    summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
    assert (summary["num_evaluated"], summary["num_passing"], summary["num_threads"]) == (10, 3, 3)
    assert [(stage["num_entered"], stage["num_passed"]) for stage in summary["stages"]] == [
        (10, 3),
        (3, 3),
        (3, 3),
    ]
    assert [stage["num_samples"] for stage in summary["stages"]] == [7 * 200 + 3000, 3000, 3000]
    sizes = json.loads((folder / "sizes.json").read_text(encoding="utf-8"))
    assert [(size["num_sats"], size["num_passed"], size["num_rejected"]) for size in sizes] == [
        (8, 1, [3, 0, 0]),
        (9, 2, [4, 0, 0]),
    ]
    assert [stage["total_evaluation_time_s"] for stage in summary["stages"]] == [5, 1.5, 1.5]
    assert (folder / "tiers.csv").read_text(encoding="utf-8").splitlines() == [
        "num_sats,num_evaluated,passed_ultrafast,passed_fast,passed_detailed",
        "8,4,1,1,1",
        "9,6,2,2,2",
    ]


def test_architecture_shows_planes_and_satellites_per_plane(search: StoredGridsearch) -> None:
    points = gridsearch_figures.architecture_points(search)
    assert points.evaluated_xy.tolist() == [[2, 4], [3, 3]]
    assert list(zip(points.x, points.y, strict=True)) == [(2, 4), (3, 3), (3, 3)]
    assert points.is_smallest.tolist() == [True, False, False]


def test_inclination_is_shown_against_the_satellite_count(search: StoredGridsearch) -> None:
    points = gridsearch_figures.inclination_points(search)
    assert points.evaluated_xy.tolist() == [[70, 8], [70, 9], [80, 8], [80, 9]]
    assert list(zip(points.x, points.y, strict=True)) == [(70, 8), (70, 9), (80, 9)]


def test_phasing_is_shown_as_an_angle(search: StoredGridsearch) -> None:
    points = gridsearch_figures.phasing_points(search)
    assert points.evaluated_xy.tolist() == [[2, 0], [2, 180], [3, 0], [3, 120], [3, 240]]
    assert list(zip(points.x, points.y, strict=True)) == [(2, 180), (3, 240), (3, 240)]


def test_only_points_that_share_a_place_are_spread(search: StoredGridsearch) -> None:
    shift = gridsearch_figures.spread(gridsearch_figures.architecture_points(search), seed=0)
    assert shift[0].tolist() == [0, 0]
    assert np.all(shift[1:] != 0)
    assert np.all(np.abs(shift) <= 0.02)


def test_the_figures_take_another_result(folder: Path, tmp_path: Path) -> None:
    output = tmp_path / "figures"
    arguments = ["figure", "gridsearch-phasing", "--result", str(folder)]
    assert main([*arguments, "--output", str(output)]) == 0
    assert png_size_px(output / "phasing.png") == (1800, 1200)
    sidecar = json.loads((output / "phasing.json").read_text(encoding="utf-8"))
    assert sidecar["command"] == " ".join(["walkersim", *arguments])
    assert sidecar["config"]["search"]["min_num_sats"] == 8


def test_the_stored_search_found_what_its_summary_says() -> None:
    folder = gridsearch_figures.DEFAULT_RESULT
    summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
    search = read_gridsearch(folder)
    assert (search.orbit_height_m, search.config.target_num_candidates) == (1000e3, 500)
    assert (len(search.evaluated), len(search.passing)) == (
        summary["num_evaluated"],
        summary["num_passing"],
    )
    # The paper's design at 1000 km (Table 4) is 4 x 14 with phasing 2.
    smallest = search.passing[search.passing["num_sats"] == search.passing["num_sats"].min()]
    assert set(smallest[["num_planes", "sats_per_plane", "phasing"]].tolist()) == {(4, 14, 2)}
