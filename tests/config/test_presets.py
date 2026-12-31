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
    SimulationConfig,
    SmallestSearchConfig,
    SynthesisConfig,
    load_config,
    load_preset,
    preset_names,
    preset_path,
    save_config,
)
from walkersim.synthesis.stored_designs import stored_design

EXAMPLES = sorted((Path(__file__).parents[2] / "configs").glob("*.toml"))
ALL_FILES = [preset_path(name) for name in preset_names()] + EXAMPLES


def test_the_presets_that_documents_and_figures_name_exist() -> None:
    simulations, searches = preset_names(SimulationConfig), preset_names(SynthesisConfig)
    assert {"default_walker_delta", "default_walker_star"} <= set(simulations)
    assert {"global_delta", "high_precision", "iris2", "regional_delta", "star"} <= set(searches)
    smallest = preset_names(SmallestSearchConfig)
    assert {"arctic", "greenland"} == set(smallest)
    assert sorted(simulations + searches + smallest) == preset_names()
    assert EXAMPLES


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
        verification="sampled",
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
        orbit_heights_km=EvenlySpaced(first=500, last=1200, count=8),
        latitude_range_deg=(0, 30),
        num_planes_range=(1, 25),
        sats_per_plane_range=(4, 40),
        inclination_deg=EvenlySpaced(first=15, last=30, count=16),
        ultrafast=replace(regional.ultrafast, num_ues=1000, duration_s=3600),
        fast=replace(regional.fast, num_ues=2000),
        detailed=replace(regional.detailed, uncovered_area_fraction=5e-4),
    )


def test_the_grid_search_at_one_height_differs_from_regional_delta_as_in_run_single_gridsearch() -> None:
    single = load_config(next(path for path in EXAMPLES if path.stem == "grid_search_1000km"))
    assert single == replace(
        load_preset("regional_delta"),
        orbit_heights_km=EvenlySpaced(first=1000, last=1000, count=1),
        sats_per_plane_range=(2, 35),
        target_num_candidates=3,
        min_num_sats=50,
    )


def test_link_presets_fly_the_smallest_stored_designs() -> None:
    for kind in ("delta", "star"):
        assert load_preset(f"default_walker_{kind}").constellation == stored_design(kind, 1000)


def test_link_examples_are_link_presets_with_other_users_and_bands() -> None:
    examples = {path.stem: load_config(path) for path in EXAMPLES}
    for name, preset, duration_s in (
        ("walker_star_ka_12h", load_preset("default_walker_star"), 12 * 3600 - 1),
        ("walker_delta_fr1", load_preset("default_walker_delta"), 3600 - 1),
    ):
        example = examples[name]
        assert example.users.num_ues == 69
        assert example == replace(
            preset,
            duration_s=duration_s,
            users=replace(preset.users, num_ues=69, longitude_range_deg=(-60, 30)),
            link=replace(
                preset.link,
                frequency_Hz=example.link.frequency_Hz,
                bandwidth_Hz=example.link.bandwidth_Hz,
                target_PFD_dBW_m2_MHz=example.link.target_PFD_dBW_m2_MHz,
                rx_gain_dBi=example.link.rx_gain_dBi,
                noise_figure_dB=example.link.noise_figure_dB,
            ),
        )
