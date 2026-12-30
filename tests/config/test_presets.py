"""Every preset and example file loads, survives a save, and holds the values of its MATLAB source.

`tests/reference/test_config.py` compares those presets that are in the MATLAB export. The others are checked
here against values copied by hand from the MATLAB source files.
"""

from dataclasses import replace
from pathlib import Path

import pytest

from walkersim.config import (
    DetailedStageConfig,
    EvenlySpaced,
    default_simulation_config,
    load_config,
    load_preset,
    preset_names,
    preset_path,
    save_config,
)

EXAMPLES = sorted((Path(__file__).parents[2] / "configs").glob("*.toml"))
ALL_FILES = [preset_path(name) for name in preset_names()] + EXAMPLES


def test_the_named_presets_exist() -> None:
    assert preset_names() == [
        "default_walker_delta",
        "default_walker_star",
        "global_delta",
        "high_precision",
        "iris2",
        "regional_delta",
        "star",
    ]
    assert len(EXAMPLES) == 4


@pytest.mark.parametrize("path", ALL_FILES, ids=lambda path: path.stem)
def test_file_is_unchanged_by_saving_and_loading(path: Path, tmp_path: Path) -> None:
    config = load_config(path)
    save_config(config, tmp_path / "copy.toml")
    assert load_config(tmp_path / "copy.toml") == config


def test_unknown_preset_lists_the_known_ones() -> None:
    with pytest.raises(ValueError, match="unknown preset 'regional', known are: .*regional_delta"):
        load_preset("regional")


def test_high_precision_is_regional_delta_at_one_height_with_more_samples() -> None:
    regional, precise = load_preset("regional_delta"), load_preset("high_precision")
    assert precise == replace(
        regional,
        run_name="Master_Sweep_precise",
        orbit_heights_km=EvenlySpaced(first=1030, last=1030, count=1),
        fast=replace(regional.fast, num_ues=1600),
        detailed=DetailedStageConfig(
            certainty=0.99, uncovered_area_fraction=1e-4, uncovered_time_fraction=1e-4
        ),
    )
    assert precise.stages()[2].num_ues == 21_460


def test_iris2_differs_from_regional_delta_as_in_synthesis_preset() -> None:
    regional, iris2 = load_preset("regional_delta"), load_preset("iris2")
    assert iris2 == replace(
        regional,
        run_name="Iris2",
        orbit_heights_km=EvenlySpaced(first=1200, last=8000, count=2),
        latitude_range_deg=(30, 60),
        sats_per_plane_range=(2, 40),
        inclination_deg=EvenlySpaced(first=20, last=80, count=61),
        target_num_candidates=20,
    )


def test_global_delta_differs_from_regional_delta_as_in_synthesis_preset() -> None:
    regional, global_delta = load_preset("regional_delta"), load_preset("global_delta")
    assert global_delta == replace(
        regional,
        run_name="Master_Sweep_lat0_30",
        orbit_heights_km=EvenlySpaced(first=500, last=1200, count=8),
        latitude_range_deg=(0, 30),
        num_planes_range=(1, 25),
        sats_per_plane_range=(4, 40),
        inclination_deg=EvenlySpaced(first=15, last=30, count=16),
        ultrafast=replace(regional.ultrafast, num_ues=1000, duration_s=3600),
        fast=replace(regional.fast, num_ues=2000),
        detailed=replace(regional.detailed, uncovered_area_fraction=5e-4),
    )


def test_single_altitude_search_differs_from_regional_delta_as_in_run_single_gridsearch() -> None:
    single = load_config(next(path for path in EXAMPLES if path.stem == "single_altitude_search"))
    assert single == replace(
        load_preset("regional_delta"),
        run_name="single_altitude_search",
        orbit_heights_km=EvenlySpaced(first=1000, last=1000, count=1),
        sats_per_plane_range=(2, 35),
        target_num_candidates=3,
        min_total_sats=50,
    )


def test_default_simulation_config_without_arguments_is_the_preset() -> None:
    assert default_simulation_config() == load_preset("default_walker_delta")
    assert default_simulation_config(kind="star") == load_preset("default_walker_star")


@pytest.mark.parametrize(("grid", "num_ues"), [("small", 6), ("medium", 69), ("big", 420)])
def test_default_grid_sizes(grid: str, num_ues: int) -> None:
    assert default_simulation_config(grid=grid).users.num_ues == num_ues


@pytest.mark.parametrize(("duration", "num_steps"), [("short", 60), ("medium", 720), ("long", 2880)])
def test_default_durations_give_whole_hours_of_minutes(duration: str, num_steps: int) -> None:
    config = default_simulation_config(duration=duration)
    assert config.duration_s // config.sample_time_s + 1 == num_steps


def test_link_examples_are_default_configurations() -> None:
    examples = {path.stem: load_config(path) for path in EXAMPLES}
    ka = default_simulation_config(kind="star", grid="medium", duration="medium", band="ka")
    fr1 = default_simulation_config(kind="delta", grid="medium", band="fr1")
    assert examples["walker_star_ka_12h"] == ka
    assert examples["walker_delta_fr1"] == fr1
