"""Every way to place users works from a configuration, and adding one takes one line in the registry."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from tests.plotting.figures.population_raster import CELL_DEG, write_population_raster
from walkersim.config import ExcludedBox, UserConfig, load_config, load_preset, save_config
from walkersim.plotting.figures.run_titles import users_text
from walkersim.results import load_run, save_run
from walkersim.simulate import simulate
from walkersim.users import DISTRIBUTIONS, Distribution, Users, place_users

LATITUDE_RANGE_DEG = (54.6, 83.7)
LONGITUDE_RANGE_DEG = (-60.0, 30.0)
BOX = ExcludedBox(latitude_range_deg=(50, 57), longitude_range_deg=(-180, 10))
"""Holds part of the region and part of the test raster."""

SETTINGS = {"num_ues": 200, "people_per_ue": 50.0, "seed": 1}
"""A value for each setting that a distribution can need. The population raster is made by the test."""


@pytest.mark.parametrize("kind", DISTRIBUTIONS)
def test_users_stand_in_the_region_and_in_no_excluded_box(kind: str, tmp_path: Path) -> None:
    raster = write_population_raster(tmp_path / "people.tif", people_per_cell=5)
    settings = SETTINGS | {"population_file": str(raster)}
    settings = {name: value for name, value in settings.items() if name in DISTRIBUTIONS[kind].settings}
    config = UserConfig(kind=kind, longitude_range_deg=LONGITUDE_RANGE_DEG, excluded_boxes=(BOX,), **settings)
    users = place_users(config, LATITUDE_RANGE_DEG, LONGITUDE_RANGE_DEG)
    assert len(users) > 20
    assert users.latitude_deg.min() >= 54.6 and users.latitude_deg.max() <= 83.7
    is_inside = (users.latitude_deg < 57 - CELL_DEG) & (users.longitude_deg < 10 - CELL_DEG)
    assert not is_inside.any()


def test_the_seed_is_recorded_only_if_something_is_drawn() -> None:
    region = {"longitude_range_deg": LONGITUDE_RANGE_DEG, "num_ues": 5, "seed": 7}
    assert UserConfig(kind="random", **region).seed_used == 7
    assert UserConfig(kind="equal_area", **region).seed_used is None


@pytest.mark.parametrize(
    ("kind", "settings", "message"),
    [
        ("population", {"num_ues": 500}, "num_ues is 500, expected none, because kind 'population' does not"),
        (
            "equal_area",
            {"people_per_ue": 3000.0},
            "people_per_ue is 3000.0, expected none, because kind 'equ",
        ),
        ("random", {"population_file": "x.tif"}, "population_file is 'x.tif', expected none, because kind"),
    ],
)
def test_a_setting_that_the_distribution_does_not_use_is_refused(kind: str, settings, message: str) -> None:
    all_settings = {"num_ues": 5, "people_per_ue": 1.0, "population_file": "people.tif"}
    needed = {name: value for name, value in all_settings.items() if name in DISTRIBUTIONS[kind].settings}
    with pytest.raises(ValueError, match=f"UserConfig.{message}"):
        UserConfig(kind=kind, longitude_range_deg=LONGITUDE_RANGE_DEG, **needed, **settings)


def test_an_unknown_kind_lists_the_known_ones() -> None:
    known = ", ".join(f"'{kind}'" for kind in DISTRIBUTIONS)
    with pytest.raises(ValueError, match=f"UserConfig.kind is 'grid', expected one of {known}"):
        UserConfig(kind="grid", longitude_range_deg=LONGITUDE_RANGE_DEG, num_ues=5)


def test_a_new_distribution_needs_only_its_line(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """From the configuration file to the run folder and the title of a figure."""

    def on_a_meridian(latitude_range_deg, longitude_range_deg, num_ues: int) -> Users:
        return Users(np.linspace(*latitude_range_deg, num_ues), np.zeros(num_ues))

    monkeypatch.setitem(DISTRIBUTIONS, "meridian", Distribution(on_a_meridian, ("num_ues",), "on a Meridian"))
    users = UserConfig(kind="meridian", num_ues=7, longitude_range_deg=LONGITUDE_RANGE_DEG)
    save_config(
        replace(load_preset("default_walker_delta"), users=users, link=None, duration_s=60.0),
        tmp_path / "config.toml",
    )
    config = load_config(tmp_path / "config.toml")
    run = load_run(save_run(simulate(config), config, tmp_path / "run"))
    assert run.result.users.longitude_deg.tolist() == [0.0] * 7
    assert users_text(run) == "7 on a Meridian"
    assert run.details["seed"] is None
