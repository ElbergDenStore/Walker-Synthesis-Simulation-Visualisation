"""The pictures and the numbers of a search that wants at least two satellites in view: all are about two."""

import json
import shlex
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import matplotlib as mpl
import numpy as np
import pytest
from matplotlib.colors import to_rgba

from walkersim.cli import main
from walkersim.config import SynthesisConfig, load_config, load_preset, save_config
from walkersim.config.synthesis import EvenlySpaced
from walkersim.coverage import simulate_service
from walkersim.exact_coverage.exact_check import check_exactly
from walkersim.plotting.figures import run_maps, search_figures
from walkersim.plotting.nearest_miss_search import TOLERANCE_deg, find_nearest_miss, nearest_miss_of
from walkersim.plotting.stated_search import read_stated_designs, simulation_of_design, state_design
from walkersim.plotting.style import ORANGE
from walkersim.propagation import kepler_propagator
from walkersim.results import SavedRun, load_run
from walkersim.simulate import simulate
from walkersim.synthesis.candidates import candidate_grid, design_of, zone_of
from walkersim.synthesis.sweep import sweep
from walkersim.synthesis.sweep_files import read_sweep

HEIGHT_m = 1000e3
SMALL = replace(
    load_preset("regional_delta"),
    min_satellites_in_view=2,
    orbit_heights_km=(1000.0, 1200.0),
    latitude_range_deg=(54.6, 57.8),
    min_elevation_deg=10,
    num_planes_range=(2, 6),
    sats_per_plane_range=(6, 12),
    inclination_deg=EvenlySpaced(first=60, last=80, count=5),
    min_num_sats=0,
    target_num_candidates=1,
)
"""A search of a second for a band in the north."""


@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A finished search with its designs."""
    path = tmp_path_factory.mktemp("twice") / "search"
    sweep(SMALL, path)
    assert main(["synthesize", "designs", str(path)]) == 0
    return path


@pytest.fixture(scope="module")
def day(folder: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The day with the smallest design, which also keeps how many satellites were in view at each time."""
    path = tmp_path_factory.mktemp("twice") / "day"
    arguments = [str(folder / "smallest_design.toml"), "--output", str(path), "--store-service"]
    assert main(["simulate", *arguments]) == 0
    return path


def too_small(run: SavedRun, num_planes: int, sats_per_plane: int) -> SavedRun:
    """Return a run with a smaller constellation."""
    orbits = replace(
        run.config.constellation, num_planes=num_planes, sats_per_plane=sats_per_plane, phasing=0.0
    )
    config = replace(run.config, constellation=orbits, duration_s=7200.0)
    return SavedRun(config, simulate(config, store_service=True), run.details)


def test_the_wait_at_a_gap_counts_until_two_satellites_are_back(tmp_path: Path) -> None:
    """The referee's case: 6 planes of 17. Somebody at the gap has one satellite all the time."""
    config = replace(
        SMALL,
        orbit_heights_km=(1000.0,),
        latitude_range_deg=(54 + 35 / 60, 83 + 40 / 60),
        min_elevation_deg=20,
        num_planes_range=(3, 10),
        sats_per_plane_range=(8, 20),
        inclination_deg=EvenlySpaced(first=70, last=80, count=11),
    )
    save_config(config, tmp_path / "config.toml")
    command = ["synthesize", "nearest-miss", str(tmp_path), "--orbit-height-km", "1000", "--fewer-than"]
    assert main([*command, "104", "--output", str(tmp_path / "miss")]) == 0
    miss = json.loads((tmp_path / "miss/nearest_miss.json").read_text(encoding="utf-8"))
    assert (miss["num_planes"], miss["sats_per_plane"]) == (6, 17)
    assert miss["min_satellites_in_view"] == 2
    assert miss["elevation_is_of"] == "the second highest satellite"

    grid = candidate_grid(config)
    same = [
        grid[name] == miss[name] for name in ("num_planes", "sats_per_plane", "phasing", "inclination_deg")
    ]
    (candidate,) = grid[np.logical_and.reduce(same)]
    zone = zone_of(config)
    middle_s = (np.datetime64(miss["time_utc"]) - np.datetime64("2025-06-01T00:00:00")) / np.timedelta64(
        1, "s"
    )
    num_visible = simulate_service(
        kepler_propagator(design_of(config, HEIGHT_m, candidate).orbits(zone), zone.start_time_utc),
        np.array([miss["latitude_deg"]]),
        np.array([miss["longitude_deg"]]),
        middle_s + np.arange(-120.0, 121.0),
        20.0,
    ).num_visible[0]
    assert num_visible.min() == 1
    assert miss["wait_s"] == pytest.approx(np.count_nonzero(num_visible < 2), abs=1)
    assert miss["wait_s"] > 1


def test_the_nearest_miss_is_the_best_of_all_smaller_designs() -> None:
    grid, fewer_than = candidate_grid(SMALL), 34
    smaller = grid[grid["num_sats"] < fewer_than]
    verdicts = [check_exactly(design_of(SMALL, HEIGHT_m, one), zone_of(SMALL)) for one in smaller]
    elevations_deg = np.array([v.best_elevation_deg if v.has_gap else -np.inf for v in verdicts])
    _, verdict = find_nearest_miss(SMALL, HEIGHT_m, fewer_than)
    assert verdict.best_elevation_deg >= elevations_deg.max() - 5 * TOLERANCE_deg


def test_searches_for_different_numbers_in_view_are_not_mixed(folder: Path, tmp_path: Path, capsys) -> None:
    once = tmp_path / "once"
    (once / "altitudes").mkdir(parents=True)
    save_config(replace(SMALL, min_satellites_in_view=1), once / "config.toml")
    folders = [str(folder), str(once)]
    assert main(["synthesize", "nearest-miss", *folders, "--orbit-height-km=1000", "--fewer-than=40"]) == 1
    assert "number of satellites in view" in capsys.readouterr().err
    with pytest.raises(SystemExit, match="number of satellites in view"):
        main(["figure", "search", folders[0], "--compare", folders[1], "--output", str(tmp_path)])
    with pytest.raises(ValueError):
        nearest_miss_of([SMALL], HEIGHT_m, 3)


def test_a_stated_design_says_how_many_satellites_it_keeps_in_view(folder: Path, capsys) -> None:
    assert [one.min_satellites_in_view for one in read_stated_designs(folder)] == [2, 2]
    assert main(["synthesize", "designs", str(folder)]) == 0
    assert "at least 2 satellites in view" in capsys.readouterr().out


def test_a_figure_of_a_search_says_how_many_are_in_view(folder: Path) -> None:
    for is_plain in (True, False):
        (axes,) = search_figures.draw([read_sweep(folder)], is_plain=is_plain).axes
        assert "at least 2" in axes.get_title().replace("\n", " ").lower()


def test_the_day_with_the_design_has_two_in_view_and_the_maps_say_so(day: Path) -> None:
    run = load_run(day)
    assert run.result.coverage.min_visible_satellites.min() >= 2
    figure = run_maps.draw_mean_satellites(run, is_plain=True, min_satellites_in_view=2)
    labels = [text.get_text() for text in figure.axes[-1].get_yticklabels()]
    assert labels[0] == "below 2" and "below 1" not in labels
    figure = run_maps.draw_coverage(run, min_satellites_in_view=2)
    assert "at least 2 satellites" in figure.get_suptitle().replace("\n", " ").lower()


def colors_of(figure: mpl.figure.Figure, num_users: int) -> np.ndarray:
    figure.canvas.draw()
    points = next(one for one in figure.axes[0].collections if len(one.get_offsets()) == num_users)
    return points.get_facecolors()


@pytest.mark.parametrize("draw", [run_maps.draw_mean_satellites, run_maps.draw_min_satellites])
def test_a_place_with_one_of_two_satellites_has_the_colour_of_a_gap(day: Path, draw: Callable) -> None:
    run = too_small(load_run(day), 3, 8)
    coverage = run.result.coverage
    is_mean = draw is run_maps.draw_mean_satellites
    counted = coverage.mean_visible_satellites if is_mean else coverage.min_visible_satellites
    assert ((counted >= 1) & (counted < 2)).any() and (counted < 2).any()
    figure = draw(run, min_satellites_in_view=2, **({"is_plain": True} if is_mean else {}))
    is_orange = (colors_of(figure, len(counted)) == to_rgba(ORANGE)).all(axis=1)
    np.testing.assert_array_equal(is_orange, counted < 2)


def test_the_share_of_the_time_with_two_satellites_is_counted(day: Path) -> None:
    run = too_small(load_run(day), 3, 8)
    share_pct = run_maps.coverage_probability_pct(run, 2)
    assert share_pct == pytest.approx(100 * (run.result.service.num_visible >= 2).mean(axis=1))
    assert (share_pct <= run.result.coverage.coverage_probability_pct).all() and share_pct.min() < 100
    np.testing.assert_allclose(
        run_maps.coverage_probability_pct(run, 1), run.result.coverage.coverage_probability_pct
    )


def test_the_command_draws_for_two_and_its_record_says_so(day: Path, tmp_path: Path, capsys) -> None:
    two = ["--min-satellites-in-view", "2"]
    names = ["Map_Mean_Sats", "Map_Min_Sats", "Map_Coverage_Prob"]
    assert main(["figure", "run", str(day), "--only", *names, *two, "--output", str(tmp_path)]) == 0
    for name in names:
        command = json.loads((tmp_path / f"{name}.json").read_text(encoding="utf-8"))["command"]
        assert shlex.split(command)[-2:] == ["--output", str(tmp_path)]
        assert "--min-satellites-in-view 2" in command
    assert "Skipped" not in capsys.readouterr().out


def test_a_count_alone_does_not_say_how_long_two_were_in_view(folder: Path, tmp_path: Path, capsys) -> None:
    config = replace(load_config(folder / "smallest_design.toml"), duration_s=600.0)
    save_config(config, tmp_path / "short.toml")
    assert main(["simulate", str(tmp_path / "short.toml"), "--output", str(tmp_path / "run")]) == 0
    arguments = ["--only", "Map_Coverage_Prob", "--min-satellites-in-view", "2"]
    assert main(["figure", "run", str(tmp_path / "run"), *arguments]) == 0
    assert "--store-service" in capsys.readouterr().out


def test_the_stated_simulation_is_that_of_the_design(folder: Path) -> None:
    search = read_sweep(folder)
    stated = state_design(search.config, search.altitudes[0])
    assert isinstance(search.config, SynthesisConfig) and stated.min_satellites_in_view == 2
    assert simulation_of_design(search.config, stated).constellation.num_sats == stated.num_sats
