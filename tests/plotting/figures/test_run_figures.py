"""The command `walkersim figure run`: the standard figures of a simulation run."""

import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import cartopy.crs as ccrs
import numpy as np
import pytest

from tests.plotting.figures.test_command import skip_without_map_data
from tests.plotting.test_save import png_size_px
from tests.quick_presets import quick_preset
from walkersim.cli import main
from walkersim.config import SimulationConfig, UserConfig
from walkersim.coverage import NO_SATELLITE, ServiceHistory
from walkersim.plotting.figures import run_map_base, run_maps, run_statistics
from walkersim.plotting.figures.run_figures import COMPARISON_FIGURES, RUN_FIGURES
from walkersim.plotting.figures.run_titles import duration_text
from walkersim.results import SavedRun, SimulationResult, load_run, save_run
from walkersim.simulate import simulate
from walkersim.users import Users

COVERAGE_MAPS = ["Map_UE_Distribution", "Map_Mean_Sats", "Map_Min_Sats", "Map_Coverage_Prob"]
NORDIC_LONGITUDES_DEG = (-73.0, 33.0)
WHOLE_CIRCLE_DEG = (-180.0, 180.0)


def small_config(kind: str = "delta") -> SimulationConfig:
    """Return a run with a link, a few users and times, and too few satellites to cover them always."""
    config = quick_preset(f"default_walker_{kind}")
    return replace(
        config,
        duration_s=3600,
        sample_time_s=600,
        constellation=replace(config.constellation, num_planes=3),
        users=UserConfig(kind="equal_area", num_ues=9, longitude_range_deg=NORDIC_LONGITUDES_DEG),
    )


def hand_made_run(elevation_deg: list[list[float]]) -> SavedRun:
    """Return a run without a link in which the users see one satellite, or none (NaN)."""
    elevation = np.array(elevation_deg)
    is_served = ~np.isnan(elevation)
    service = ServiceHistory(
        num_visible=is_served.astype(int),
        serving_satellite=np.where(is_served, 0, NO_SATELLITE),
        slant_range_m=elevation,
        elevation_deg=elevation,
        azimuth_deg=elevation,
    )
    num_ues, num_times = elevation.shape
    result = SimulationResult(
        users=Users(np.linspace(55, 80, num_ues), np.zeros(num_ues)),
        times_s=60.0 * np.arange(num_times),
        coverage=service.coverage(),
        service=service,
        link=None,
        wall_time_s={},
        num_threads=1,
    )
    return SavedRun(small_config(), result, {})


@pytest.fixture(scope="module")
def runs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Return a folder with three runs: `delta` and `star` with a link, `coverage` with counts only."""
    folder = tmp_path_factory.mktemp("runs")
    configs = {
        "delta": small_config("delta"),
        "star": small_config("star"),
        "coverage": replace(small_config(), link=None),
    }
    for name, config in configs.items():
        save_run(simulate(config), config, folder / name)
    return folder


def test_a_run_with_a_link_gives_every_figure(runs: Path, capsys: pytest.CaptureFixture[str]) -> None:
    skip_without_map_data("50m")
    assert main(["figure", "run", str(runs / "delta")]) == 0
    assert "Skipped" not in capsys.readouterr().out

    names = [*RUN_FIGURES, *COMPARISON_FIGURES]
    written = {path.name for path in (runs / "delta/figures").iterdir()}
    assert written == {f"{name}{ending}" for name in names for ending in (".png", ".json")}
    for name in names:
        assert png_size_px(runs / f"delta/figures/{name}.png") == (1800, 1200)
        sidecar = json.loads((runs / f"delta/figures/{name}.json").read_text(encoding="utf-8"))
        assert sidecar["command"] == f"walkersim figure run {runs / 'delta'} --only {name}"
        assert sidecar["config"]["constellation"]["num_planes"] == 3
        commit = json.loads((runs / "delta/summary.json").read_text(encoding="utf-8"))["git"]["commit"]
        assert str(runs / "delta") in sidecar["notes"] and str(commit) in sidecar["notes"]


def test_a_run_without_a_link_gives_the_coverage_maps_and_says_what_is_missing(
    runs: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    skip_without_map_data("50m")
    assert main(["figure", "run", str(runs / "coverage"), "--output", str(tmp_path)]) == 0
    assert {path.stem for path in tmp_path.iterdir()} == set(COVERAGE_MAPS)

    printed = capsys.readouterr().out
    assert "Skipped Global_Stats: coverage was simulated without a link" in printed
    assert "Skipped Elevation_distribution: coverage has no service history" in printed
    assert printed.count("Skipped") == len(RUN_FIGURES) + len(COMPARISON_FIGURES) - len(COVERAGE_MAPS)


def test_without_map_data_only_the_maps_are_skipped(
    runs: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def no_network() -> Path:
        raise OSError("no network")

    monkeypatch.setattr("walkersim.plotting.figures.run_figures.land_file", no_network)
    chosen = ["Map_Mean_Sats", "Elevation_distribution"]
    assert main(["figure", "run", str(runs / "delta"), "--output", str(tmp_path), "--only", *chosen]) == 0
    assert "Skipped Map_Mean_Sats: the coastlines" in capsys.readouterr().out
    assert {path.stem for path in tmp_path.iterdir()} == {"Elevation_distribution"}


def test_compare_draws_the_cdfs_of_several_runs(runs: Path, tmp_path: Path) -> None:
    arguments = ["figure", "run", str(runs / "delta"), "--compare", str(runs / "star")]
    assert main([*arguments, "--output", str(tmp_path)]) == 0
    assert {path.stem for path in tmp_path.iterdir()} == {"Throughput_CDF_Comparison", "SINR_CDF_Comparison"}
    sidecar = json.loads((tmp_path / "SINR_CDF_Comparison.json").read_text(encoding="utf-8"))
    assert sidecar["config"].keys() == {"delta", "star"}


def test_a_folder_without_a_run_is_an_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["figure", "run", str(tmp_path)])
    assert "is not a run folder" in capsys.readouterr().err


def test_a_run_in_which_nobody_is_served_has_no_distributions(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = replace(small_config(), min_elevation_deg=89.9, link=None)
    folder = save_run(simulate(config, store_service=True), config, tmp_path / "blind")
    assert main(["figure", "run", str(folder), "--only", "Elevation_distribution"]) == 0
    assert "no user of blind ever sees a satellite" in capsys.readouterr().out


def test_angles_of_users_without_a_satellite_are_left_out() -> None:
    run = hand_made_run([[90.0, np.nan], [20.0, 30.0]])
    np.testing.assert_array_equal(run_statistics.serving_elevation_deg(run), [90, 20, 30])
    # sin(nadir angle) = Re / (Re + h) cos(elevation), with Re = 6378.137 km and h = 1000 km
    sines = 6378.137 / 7378.137 * np.cos(np.radians([90, 20, 30]))
    expected_deg = np.degrees(np.arcsin(sines))
    np.testing.assert_allclose(run_statistics.steering_angle_deg(run), expected_deg, atol=1e-9)


def test_cumulative_distribution_counts_the_values_up_to_each_point() -> None:
    values, share = run_statistics.cumulative_distribution(np.array([[3.0, 1.0], [np.nan, 1.0], [2.0, 5.0]]))
    np.testing.assert_array_equal(values, [1, 1, 2, 3, 5])
    np.testing.assert_allclose(share, [0.2, 0.4, 0.6, 0.8, 1.0])


def test_a_long_cumulative_distribution_is_thinned_but_exact() -> None:
    values, share = run_statistics.cumulative_distribution(np.arange(1, 100_001, dtype=float)[::-1])
    assert len(values) == run_statistics.MAX_CDF_POINTS
    assert (values[0], values[-1]) == (1, 100_000)
    np.testing.assert_allclose(share, values / 100_000)


def test_coverage_classes_tell_values_near_100_percent_apart() -> None:
    probability_pct = np.array([0, 49.9, 50, 98.9, 99, 99.5, 99.93, 100])
    labels = [run_maps.COVERAGE_LABELS[number] for number in run_maps.coverage_class(probability_pct)]
    assert labels == ["0–50", "0–50", "50–90", "95–99", "99–99.5", "99.5–99.9", "99.9–100", "100"]


@pytest.mark.parametrize(
    ("latitude_range_deg", "longitude_range_deg", "projection"),
    [
        ((54.6, 83.7), NORDIC_LONGITUDES_DEG, ccrs.LambertConformal),
        ((-60.0, -30.0), NORDIC_LONGITUDES_DEG, ccrs.LambertConformal),
        ((60.0, 90.0), WHOLE_CIRCLE_DEG, ccrs.LambertAzimuthalEqualArea),
        ((-10.0, 30.0), NORDIC_LONGITUDES_DEG, ccrs.EqualEarth),
        ((-90.0, 90.0), WHOLE_CIRCLE_DEG, ccrs.EqualEarth),
    ],
)
def test_the_projection_suits_the_region(
    latitude_range_deg: tuple[float, float], longitude_range_deg: tuple[float, float], projection: type
) -> None:
    assert isinstance(run_map_base.projection_for(latitude_range_deg, longitude_range_deg), projection)


def test_titles_name_the_settings_that_change_the_result(runs: Path) -> None:
    delta, star = load_run(runs / "delta"), load_run(runs / "star")
    title = run_statistics.draw_throughput_cdf({"delta": delta}).axes[0].get_title()
    for part in ("Walker Delta 3×", "1000 km", "Min. Elevation: 20°", "Duration: 1 h", "12 GHz", "Reuse: 3"):
        assert part in title

    both = run_statistics.draw_sinr_cdf({"a": delta, "b": star}).axes[0]
    assert "Walker" not in both.get_title() and "1000 km" in both.get_title()
    legend = [text.get_text() for text in both.get_legend().get_texts()]
    assert legend[0].startswith("a\nWalker Delta") and legend[1].startswith("b\nWalker Star")


def test_durations_are_rounded_to_three_digits() -> None:
    durations = [timedelta(hours=24), timedelta(hours=3, seconds=-1), timedelta(minutes=5)]
    texts = [duration_text(duration.total_seconds()) for duration in durations]
    assert texts == ["24 h", "3 h", "5 min"]
