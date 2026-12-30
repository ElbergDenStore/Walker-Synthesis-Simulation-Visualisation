"""Typed configuration with units in the field names, read from and written to TOML files (D13).

`SimulationConfig` describes one simulation and `SynthesisConfig` a search for the smallest constellation.
All classes are frozen: change a value with `dataclasses.replace`.
"""

from walkersim.config.presets import default_simulation_config, load_preset, preset_names, preset_path
from walkersim.config.simulation import (
    BeamConfig,
    ConstellationConfig,
    LinkConfig,
    SimulationConfig,
    UserConfig,
)
from walkersim.config.synthesis import DetailedStageConfig, EvenlySpaced, StageConfig, SynthesisConfig
from walkersim.config.toml_files import load_config, save_config

__all__ = [
    "BeamConfig",
    "ConstellationConfig",
    "DetailedStageConfig",
    "EvenlySpaced",
    "LinkConfig",
    "SimulationConfig",
    "StageConfig",
    "SynthesisConfig",
    "UserConfig",
    "default_simulation_config",
    "load_config",
    "load_preset",
    "preset_names",
    "preset_path",
    "save_config",
]
