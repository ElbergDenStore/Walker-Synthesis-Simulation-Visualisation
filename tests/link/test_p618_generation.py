"""The grid of a generated P.618 table. Its values are checked in tests/reference/test_p618.py."""

import sys
from types import SimpleNamespace

import numpy as np
import pytest

from walkersim.cli import main as walkersim_main
from walkersim.config import load_preset
from walkersim.link import p618_generation
from walkersim.link.p618 import load_table
from walkersim.link.p618_generation import _grid


def test_the_grid_reaches_both_ends_of_a_region_that_is_not_a_whole_number_of_steps_wide():
    np.testing.assert_allclose(_grid((30.83, 33.5), 1.0), [30.83, 31.83, 32.83, 33.5])


@pytest.mark.parametrize("step_deg", [0.1, 0.25, 1.0])
def test_the_upper_limit_of_a_whole_number_of_steps_appears_once(step_deg: float):
    grid = _grid((54.58, 57.58), step_deg)
    assert grid[-1] == 57.58
    np.testing.assert_allclose(np.diff(grid), step_deg)


def test_the_command_makes_the_table_of_a_configuration(monkeypatch, tmp_path, capsys) -> None:
    """Without ITU-Rpy, which would download maps: the loss is made up."""
    monkeypatch.setattr(
        p618_generation, "attenuation_components_dB", lambda *place: np.ones((5, *place[0].shape))
    )
    monkeypatch.setitem(sys.modules, "itur", SimpleNamespace(__version__="made up"))
    models = SimpleNamespace(itu618=SimpleNamespace(get_version=lambda: 14))
    monkeypatch.setitem(sys.modules, "itur.models", models)
    file = tmp_path / "rain.h5"
    command = ["atmosphere", "default_walker_star", "--output", str(file), "--grid-step-deg", "10"]
    assert walkersim_main(command) == 0
    assert f'P618_table_file = "{file}"' in capsys.readouterr().out

    config = load_preset("default_walker_star")
    table = load_table(file)
    assert table.frequency_Hz == config.link.frequency_Hz
    assert (table.latitude_deg[0], table.latitude_deg[-1]) == config.latitude_range_deg
    assert (table.longitude_deg[0], table.longitude_deg[-1]) == config.users.longitude_range_deg

    assert walkersim_main(command) == 1
    assert "exists already" in capsys.readouterr().err


def test_the_command_says_what_to_install(monkeypatch, tmp_path, capsys) -> None:
    monkeypatch.setitem(sys.modules, "itur", None)
    assert walkersim_main(["atmosphere", "default_walker_star", "--output", str(tmp_path / "x.h5")]) == 1
    assert "uv sync --extra p618" in capsys.readouterr().err
