"""The configurations that come with the package.

The preset files are package data in `walkersim/presets/`, so one path works in a source checkout and in an
installed wheel. `configs/` in the repository holds further examples to copy and edit.
"""

from pathlib import Path
from typing import TypeVar

from walkersim.config.simulation import SimulationConfig
from walkersim.config.smallest_search import BestElevationConfig, SmallestSearchConfig
from walkersim.config.synthesis import SynthesisConfig
from walkersim.config.toml_files import load_config

Config = TypeVar("Config", SimulationConfig, SmallestSearchConfig, BestElevationConfig, SynthesisConfig)

COMMANDS = {
    SimulationConfig: ("a simulation", "walkersim simulate"),
    SmallestSearchConfig: ("a search for the smallest constellation", "walkersim synthesize numerical"),
    BestElevationConfig: ("a search for the best elevation", "walkersim synthesize best-elevation"),
    SynthesisConfig: ("a grid search", "walkersim synthesize grid"),
}
"""What a configuration describes, and the command that does it."""

PRESET_FOLDER = Path(__file__).parents[1] / "presets"


def preset_names(config_class: type = object) -> list[str]:
    """Return the names of the presets that hold a `config_class`, by default all, in alphabetical order."""
    names = sorted(path.stem for path in PRESET_FOLDER.glob("*.toml"))
    return [name for name in names if config_class is object or isinstance(load_preset(name), config_class)]


def preset_path(name: str) -> Path:
    """Return the TOML file of the preset `name`, for example "regional_delta"."""
    path = PRESET_FOLDER / f"{name}.toml"
    if name not in preset_names():
        raise ValueError(f"unknown preset {name!r}, known are: {', '.join(preset_names())}")
    return path


def load_preset(name: str) -> SimulationConfig | SmallestSearchConfig | BestElevationConfig | SynthesisConfig:
    """Load the preset `name`."""
    return load_config(preset_path(name))


def load_config_or_preset(name_or_path: str, config_class: type[Config]) -> Config:
    """Load what a person typed on the command line: a file if it ends in .toml, otherwise a preset.

    Raises ValueError if it describes the other kind of task than `config_class`.
    """
    is_file = name_or_path.endswith(".toml")
    if not is_file and name_or_path not in preset_names():
        known = ", ".join(preset_names(config_class))
        raise ValueError(f"{name_or_path!r} is no preset ({known}), and the name of a file must end in .toml")
    config = load_config(name_or_path) if is_file else load_preset(name_or_path)
    if not isinstance(config, config_class):
        found, command = COMMANDS[type(config)]
        raise ValueError(f"{name_or_path} describes {found}: use {command}")
    return config
