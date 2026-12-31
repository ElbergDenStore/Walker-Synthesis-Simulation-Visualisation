"""The pictures for everybody, and the command that finds the smaller design that comes closest."""

import json
import re
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from matplotlib.colors import to_rgba

from walkersim.cli import main
from walkersim.config import SimulationConfig, SynthesisConfig, load_config, load_preset, save_config
from walkersim.exact_coverage.exact_check import check_exactly
from walkersim.plotting import viewer
from walkersim.plotting.figures import run_map_base, run_maps, search_figures
from walkersim.plotting.nearest_miss_search import TOLERANCE_deg, find_nearest_miss, nearest_miss_of
from walkersim.plotting.plain_words import LEGEND, planes_in_words
from walkersim.plotting.style import ORANGE
from walkersim.plotting.viewer_scene import ViewOptions
from walkersim.results import SavedRun
from walkersim.simulate import simulate
from walkersim.synthesis.candidates import candidate_grid, design_of, zone_of
from walkersim.synthesis.sweep import sweep

HEIGHT_m = 1000e3
RETIRED = re.compile(r"\brings?\b|tilt|criss|side-by-side|\bstrips?\b|\breach", re.IGNORECASE)
"""Words of our own that the pictures once had in place of those of the field."""
FOR_ENGINEERS = re.compile(r"Phasing|UTC|Region|Seam", re.IGNORECASE)


def small_search(kind: str) -> SynthesisConfig:
    """Return a search of a second for a strip in the north."""
    preset = load_preset("regional_delta" if kind == "delta" else "star")
    tilts = replace(preset.inclination_deg, count=5) if kind == "delta" else preset.inclination_deg
    return replace(
        preset,
        orbit_heights_km=(1000.0, 1200.0),
        latitude_range_deg=(54.6, 57.8),
        min_elevation_deg=10,
        num_planes_range=(2, 4),
        sats_per_plane_range=(6, 12),
        inclination_deg=tilts,
        min_num_sats=0,
        target_num_candidates=1,
    )


@pytest.fixture(scope="module")
def searches(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    folder = tmp_path_factory.mktemp("searches")
    for kind in ("delta", "star"):
        sweep(small_search(kind), folder / kind)
    return {kind: folder / kind for kind in ("delta", "star")}


def small_run(latitude_range_deg: tuple[float, float]) -> SavedRun:
    preset = load_preset("default_walker_delta")
    users = replace(preset.users, kind="spiral", num_ues=30, longitude_range_deg=(-180, 180))
    config = replace(preset, link=None, duration_s=600, users=users, latitude_range_deg=latitude_range_deg)
    return SavedRun(config, simulate(config), {})


def test_orbital_planes_in_words() -> None:
    assert planes_in_words(4, 14, "76.91") == "4 orbital planes of 14 satellites, inclination 76.91°"
    assert planes_in_words(1, 1, "90") == "1 orbital plane of 1 satellite, inclination 90°"
    assert planes_in_words(3, 4, "0") == "1 orbital plane of 12 satellites, inclination 0°"


def test_pictures_for_everybody_use_the_words_of_the_field(searches: dict[str, Path]) -> None:
    config = load_preset("default_walker_delta")
    title = viewer._title(config, ViewOptions(plain_words=True))
    assert title.startswith("4 orbital planes of 14 satellites, inclination 76.9")
    figure = run_maps.draw_mean_satellites(small_run((54.6, 83.7)), is_plain=True)
    texts = [title, *LEGEND.values(), figure.get_suptitle(), *(axes.get_ylabel() for axes in figure.axes)]
    figure = search_figures.draw(
        [search_figures.read_sweep(folder) for folder in searches.values()], is_plain=True
    )
    (axes,) = figure.axes
    texts += [axes.get_title(), axes.get_xlabel(), axes.get_ylabel()]
    texts += [text.get_text() for text in axes.get_legend().get_texts()]
    assert {"Walker Delta", "Walker Star", "Footprint"} <= set(texts)
    assert [text for text in texts if RETIRED.search(text) or FOR_ENGINEERS.search(text)] == []


def test_a_place_without_a_satellite_at_times_has_a_colour_of_its_own() -> None:
    """And very many satellites at one place do not change the colours of the others."""

    def colors_of(mean_num_visible: list[float]) -> list[tuple[float, ...]]:
        run = small_run((54.6, 83.7))
        means = np.resize(np.array(mean_num_visible), len(run.result.users))
        coverage = replace(run.result.coverage, mean_visible_satellites=means)
        figure = run_maps.draw_mean_satellites(
            replace(run, result=replace(run.result, coverage=coverage)), is_plain=True
        )
        points = next(one for one in figure.axes[0].collections if len(one.get_offsets()) == len(means))
        figure.canvas.draw()
        return [tuple(color) for color in points.get_facecolors()[: len(mean_num_visible)]]

    none_at_times, always_one, two, many = colors_of([0.98, 1.0, 2.0, 25.0])
    assert none_at_times == to_rgba(ORANGE)
    assert len({none_at_times, always_one, two, many}) == 4
    assert colors_of([0.98, 1.0, 2.0])[1:] == [always_one, two]


def test_a_narrow_strip_is_shown_with_its_surroundings() -> None:
    around_the_earth = (-180.0, 180.0)
    assert run_map_base.shown_latitudes_deg((0, 0), around_the_earth) == (-45, 45)
    assert run_map_base.shown_latitudes_deg((-80, 80), around_the_earth) == (-80, 80)
    assert run_map_base.shown_latitudes_deg((60, 62), around_the_earth) == (60, 90)
    assert run_map_base.shown_latitudes_deg((-62, -60), around_the_earth) == (-90, -60)
    assert run_map_base.shown_latitudes_deg((-90, -90), around_the_earth) == (-90, -75)
    assert run_map_base.shown_latitudes_deg((54.6, 83.7), (-73.2, 33.5)) == (54.6, 83.7)
    axes = run_maps.draw_mean_satellites(small_run((0, 0))).axes[0]
    assert axes.get_extent()[3] - axes.get_extent()[2] > 5e6  # metres


def test_a_polar_map_names_the_circles_that_are_drawn() -> None:
    axes = run_maps.draw_mean_satellites(small_run((66, 80.5))).axes[0]
    assert {text.get_text() for text in axes.texts} >= {"70°N", "80°N"}


def test_the_smallest_design_of_two_searches_is_written(searches: dict[str, Path], tmp_path: Path) -> None:
    folders = [str(folder) for folder in searches.values()]
    path = tmp_path / "smallest.toml"
    assert main(["synthesize", "designs", *folders, "--smallest", str(path)]) == 0
    smallest = load_config(path)
    assert isinstance(smallest, SimulationConfig)
    sizes = [load_config(folder / "smallest_design.toml").constellation for folder in searches.values()]
    assert smallest.constellation.num_sats == min(orbit.num_sats for orbit in sizes)


def test_two_searches_are_drawn_together_only_for_the_same_region(
    searches: dict[str, Path], tmp_path: Path
) -> None:
    command = ["figure", "search", str(searches["delta"]), "--output", str(tmp_path), "--compare"]
    assert main([*command, str(searches["star"]), "--plain"]) == 0
    sidecar = json.loads((tmp_path / "Smallest_Constellations.json").read_text(encoding="utf-8"))
    assert sidecar["config"].keys() == {"delta", "star"} and "--plain" in sidecar["command"]
    other = tmp_path / "other"
    (other / "altitudes").mkdir(parents=True)
    save_config(replace(small_search("star"), min_elevation_deg=11), other / "config.toml")
    with pytest.raises(SystemExit, match="not of the same region"):
        main([*command, str(other)])


@pytest.mark.parametrize("kind", ["delta", "star"])
def test_the_nearest_miss_is_the_best_of_all_smaller_designs(kind: str) -> None:
    """Against every smaller design, checked one by one."""
    config, fewer_than = small_search(kind), 30
    grid = candidate_grid(config)
    smaller = grid[grid["num_sats"] < fewer_than]
    verdicts = [check_exactly(design_of(config, HEIGHT_m, one), zone_of(config)) for one in smaller]
    elevations_deg = np.array([v.best_elevation_deg if v.has_gap else -np.inf for v in verdicts])
    found, verdict = find_nearest_miss(config, HEIGHT_m, fewer_than)
    own_deg = elevations_deg[smaller["index"] == found["index"]][0]
    # In degrees above the horizon, a tolerance of the margin counts about four times.
    assert own_deg >= elevations_deg.max() - 5 * TOLERANCE_deg
    assert verdict.has_gap


def test_the_command_writes_the_numbers_and_a_picture(searches: dict[str, Path], tmp_path: Path) -> None:
    command = ["synthesize", "nearest-miss", str(searches["delta"]), "--orbit-height-km", "1000"]
    assert main([*command, "--fewer-than", "30", "--plain", "--output", str(tmp_path / "miss")]) == 0
    miss = json.loads((tmp_path / "miss/nearest_miss.json").read_text(encoding="utf-8"))
    assert miss["num_sats"] < 30
    assert 54.6 <= miss["latitude_deg"] <= 57.8
    assert miss["best_elevation_deg"] < miss["min_elevation_deg"] == 10
    assert miss["gap_radius_km"] > 0 and miss["wait_s"] > 0
    assert (tmp_path / "miss/Gap.png").is_file()


def test_the_nearest_miss_of_two_searches_is_the_better_one() -> None:
    configs = [small_search("delta"), small_search("star")]
    best_deg = [find_nearest_miss(config, HEIGHT_m, 40)[1].best_elevation_deg for config in configs]
    config, _ = nearest_miss_of(configs, HEIGHT_m, 40)
    assert config is configs[int(np.argmax(best_deg))]
    assert nearest_miss_of(configs, HEIGHT_m, 13)[0].kind in ("delta", "star")


def test_the_nearest_miss_of_nothing_is_refused(
    searches: dict[str, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    command = ["synthesize", "nearest-miss", str(searches["delta"]), "--orbit-height-km", "1000"]
    assert main([*command, "--fewer-than", "3"]) == 1
    assert "no design with fewer than 3" in capsys.readouterr().err
    assert main(["synthesize", "nearest-miss", str(tmp_path), "--orbit-height-km=1", "--fewer-than=9"]) == 1
