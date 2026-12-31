"""A mistake in a TOML file gives an error that names the key; a correct file keeps every value."""

import math
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from walkersim.config import (
    ConstellationConfig,
    EvenlySpaced,
    ExcludedBox,
    UserConfig,
    load_config,
    load_preset,
    preset_path,
    save_config,
)


def load_edited_preset(folder: Path, name: str, old: str, new: str) -> object:
    """Load the preset `name` after replacing the text `old`, which must occur once, by `new`."""
    text = preset_path(name).read_text()
    assert text.count(old) == 1
    path = folder / "edited.toml"
    path.write_text(text.replace(old, new))
    return load_config(path)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('task = "simulate"', "", "task is None, expected one of 'simulate', 'find_smallest', 'synthesize'"),
        ("num_ues = 500", "num_users = 500", "unknown key 'users.num_users', known are: .*num_ues"),
        ("sample_time_s = 60", "", "missing key 'sample_time_s'"),
        ("[link.beams]", "[link.beam]", "unknown key 'link.beam'"),
        ("num_planes = 4", "num_planes = 4.0", "key 'constellation.num_planes' is 4.0, expected .* int"),
        ("rx_gain_dBi = 33", 'rx_gain_dBi = "33"', "key 'link.rx_gain_dBi' is '33', expected .* float"),
        ("rx_gain_dBi = 33", "rx_gain_dBi = true", "key 'link.rx_gain_dBi' is True, expected .* float"),
        ("use_P618 = false", "use_P618 = 0", "key 'link.use_P618' is 0, expected .* bool"),
        ("reuse_factor = 3", "reuse_factor = 5", "frequency_reuse_factor is 5, expected .* 1, 3, 4, 7"),
        (
            "use_P618 = false",
            'use_P618 = false\ninterference = "x"',
            "LinkConfig.interference is 'x', expected",
        ),
        (
            "[-73.16666666666667, 33.5]",
            "[-73, 0, 33]",
            "longitude_range_deg' is .*, expected a list of 2",
        ),
        ("[-73.16666666666667, 33.5]", "-73", "key 'users.longitude_range_deg' is -73, expected a list of 2"),
        ("T12:00:00Z", "", "key 'start_time_utc' is .*, expected .* datetime"),
        ("T12:00:00Z", "T12:00:00", "SimulationConfig.start_time_utc is .*, expected a UTC time"),
        ('kind = "delta"', 'kind = "walkerdelta"', "ConstellationConfig.kind is 'walkerdelta', expected one"),
        ("phasing = 2", "phasing = 4", "ConstellationConfig.phasing is 4.0, expected a whole number from 0"),
        ("phasing = 2", "phasing = 0.5", "ConstellationConfig.phasing is 0.5, expected a whole number"),
    ],
)
def test_mistake_is_named(old: str, new: str, message: str, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match=f"edited.toml: .*{message}"):
        load_edited_preset(tmp_path, "default_walker_delta", old, new)


def test_link_can_be_left_out(tmp_path: Path) -> None:
    config = replace(load_preset("default_walker_delta"), link=None)
    save_config(config, tmp_path / "coverage.toml")
    assert "link" not in (tmp_path / "coverage.toml").read_text()
    assert load_config(tmp_path / "coverage.toml") == config


def test_optional_values_and_awkward_numbers_survive(tmp_path: Path) -> None:
    preset = load_preset("default_walker_delta")
    config = replace(
        preset,
        start_time_utc=preset.start_time_utc.replace(microsecond=123_457),
        min_elevation_deg=math.nextafter(20, 21),
        users=UserConfig(
            kind="population",
            longitude_range_deg=(-73.1, 33.5),
            people_per_ue=3000,
            population_file="a folder/population.tif",
            seed=7,
            excluded_boxes=(
                ExcludedBox(latitude_range_deg=(50.0, 70.0), longitude_range_deg=(-180.0, -55.5)),
                ExcludedBox(latitude_range_deg=(70.0, 75.0), longitude_range_deg=(-180.0, -60.0)),
            ),
        ),
        link=replace(preset.link, P618_table_file="table.h5", tx_gain_dBi=0.1 + 0.2),
    )
    save_config(config, tmp_path / "config.toml")
    assert load_config(tmp_path / "config.toml") == config


def test_a_time_in_another_time_zone_is_refused() -> None:
    danish_summer_time = timezone(timedelta(hours=2))
    with pytest.raises(ValueError, match="expected a UTC time"):
        replace(load_preset("regional_delta"), start_time_utc=datetime(2025, 6, 1, tzinfo=danish_summer_time))


def test_population_users_need_a_file() -> None:
    with pytest.raises(ValueError, match="UserConfig.population_file is None"):
        UserConfig(kind="population", longitude_range_deg=(0, 1), people_per_ue=100)


def test_settings_of_the_other_kind_of_constellation_are_refused() -> None:
    size = {"orbit_height_m": 1e6, "inclination_deg": 90, "num_planes": 5, "sats_per_plane": 13}
    assert ConstellationConfig(kind="star", **size).num_sats == 65
    with pytest.raises(ValueError, match="phasing is 2.5, expected none: the planes of a star are always"):
        ConstellationConfig(kind="star", phasing=2.5, **size)
    with pytest.raises(ValueError, match="phasing is None, expected a whole number from 0 to 4 for a delta"):
        ConstellationConfig(kind="delta", **size)
    with pytest.raises(ValueError, match="seam_ratio is 0.8, expected none, because only a star has a seam"):
        ConstellationConfig(kind="delta", phasing=2, seam_ratio=0.8, **size)


def test_a_file_that_is_not_toml_and_a_missing_one_are_named(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match=r"edited.toml: Invalid value \(at line \d+"):
        load_edited_preset(tmp_path, "default_walker_star", 'kind = "star"', "kind = star")
    with pytest.raises(FileNotFoundError, match="there is no file .*missing.toml"):
        load_config(tmp_path / "missing.toml")


def test_orbit_heights_can_be_a_list(tmp_path: Path) -> None:
    old = "orbit_heights_km = { first = 500, last = 1200, count = 71 }"
    config = load_edited_preset(tmp_path, "regional_delta", old, "orbit_heights_km = [550, 1200, 800]")
    assert config.orbit_height_values_km() == [550, 1200, 800]
    save_config(config, tmp_path / "copy.toml")
    assert load_config(tmp_path / "copy.toml") == config


def test_a_single_value_cannot_have_two_ends() -> None:
    with pytest.raises(ValueError, match="EvenlySpaced.last is 2"):
        EvenlySpaced(first=1, last=2, count=1)
