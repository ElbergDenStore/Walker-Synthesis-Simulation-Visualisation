"""Typed configuration with units in the field names, read from and written to TOML files (D13).

`SimulationConfig` describes one simulation, `SmallestSearchConfig` a search for the smallest constellation,
and `SynthesisConfig` a search on a grid, as in the paper. All classes are frozen: change a value with
`dataclasses.replace`.
"""

from walkersim.config.backhaul import BackhaulConfig, GroundStationConfig, InterSatelliteLinkConfig
from walkersim.config.presets import load_config_or_preset, load_preset, preset_names, preset_path
from walkersim.config.simulation import (
    BeamConfig,
    ConstellationConfig,
    ExcludedBox,
    LinkConfig,
    SimulationConfig,
    UserConfig,
)
from walkersim.config.smallest_search import SmallestSearchConfig
from walkersim.config.synthesis import DetailedStageConfig, EvenlySpaced, StageConfig, SynthesisConfig
from walkersim.config.toml_files import load_config, save_config

__all__ = [
    "BackhaulConfig",
    "BeamConfig",
    "ConstellationConfig",
    "DetailedStageConfig",
    "EvenlySpaced",
    "ExcludedBox",
    "GroundStationConfig",
    "InterSatelliteLinkConfig",
    "LinkConfig",
    "SimulationConfig",
    "SmallestSearchConfig",
    "StageConfig",
    "SynthesisConfig",
    "UserConfig",
    "load_config",
    "load_config_or_preset",
    "load_preset",
    "preset_names",
    "preset_path",
    "save_config",
]
