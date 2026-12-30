"""The configurations that come with the package.

The preset files are package data in `walkersim/presets/`, so one path works in a source checkout and in an
installed wheel. `configs/` in the repository holds further examples to copy and edit.
"""

from pathlib import Path

from walkersim.config.simulation import SimulationConfig
from walkersim.config.synthesis import SynthesisConfig
from walkersim.config.toml_files import load_config

PRESET_FOLDER = Path(__file__).parents[1] / "presets"


def preset_names() -> list[str]:
    """Return the names of all presets, in alphabetical order."""
    return sorted(path.stem for path in PRESET_FOLDER.glob("*.toml"))


def preset_path(name: str) -> Path:
    """Return the TOML file of the preset `name`, for example "regional_delta"."""
    path = PRESET_FOLDER / f"{name}.toml"
    if name not in preset_names():
        raise ValueError(f"unknown preset {name!r}, known are: {', '.join(preset_names())}")
    return path


def load_preset(name: str) -> SimulationConfig | SynthesisConfig:
    """Load the preset `name`."""
    return load_config(preset_path(name))
