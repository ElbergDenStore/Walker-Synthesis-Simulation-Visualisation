"""A command writes only into an empty folder or one with its own kind of result."""

from pathlib import Path

import pytest

from walkersim.config import load_preset, save_config
from walkersim.config.result_folder import GRIDSEARCH, SEARCH, SIMULATION, check_folder, content_of


def fill(folder: Path, *names: str, preset: str | None = None) -> Path:
    """Put empty files in the folder and, with `preset`, that configuration."""
    for name in names:
        (folder / name).touch()
    if preset:
        save_config(load_preset(preset), folder / "config.toml")
    return folder


def test_a_folder_is_known_by_its_configuration(tmp_path: Path) -> None:
    assert content_of(fill(tmp_path, "figure.png", preset="default_walker_star")) == SIMULATION
    assert content_of(fill(tmp_path, preset="star")) == SEARCH
    assert content_of(fill(tmp_path, "tiers.csv")) == GRIDSEARCH


def test_a_folder_that_is_missing_or_as_good_as_empty_takes_any_result(tmp_path: Path) -> None:
    for folder in (tmp_path / "new", tmp_path, fill(tmp_path, ".DS_Store", "config.toml.partial")):
        assert content_of(folder) is None
        check_folder(folder, SEARCH)


def test_other_content_is_named(tmp_path: Path) -> None:
    fill(tmp_path, "a", "b", "c", "d", "e")
    with pytest.raises(FileExistsError, match=r"no result of walkersim \(a, b, c, ...\). Add --output DIR"):
        check_folder(tmp_path, SIMULATION)
    fill(tmp_path, "config.toml")
    with pytest.raises(FileExistsError, match="a config.toml that is of no simulation and no search"):
        check_folder(tmp_path, SIMULATION)


def test_the_stored_results_are_told_apart() -> None:
    data = Path(__file__).parents[2] / "data"
    assert content_of(data / "sweeps/star") == SEARCH
    assert content_of(data / "gridsearch/regional_delta_1000km_target500") == GRIDSEARCH
