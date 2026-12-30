"""The configurations that come with the package, and MATLAB's `default_config` on top of them.

The preset files are package data in `walkersim/presets/`, so one path works in a source checkout and in an
installed wheel. `configs/` in the repository holds further examples to copy and edit.
"""

from dataclasses import replace
from pathlib import Path
from typing import Literal

from walkersim.config.simulation import ConstellationKind, SimulationConfig
from walkersim.config.synthesis import SynthesisConfig
from walkersim.config.toml_files import load_config

PRESET_FOLDER = Path(__file__).parents[1] / "presets"

GRID_NUM_UES = {"small": 6, "medium": 69, "big": 420}

# One second short of 1, 12 and 48 hours, so that a minute-by-minute run has 60, 720 and 2880 time steps.
DURATIONS_s = {"short": 3_599.0, "medium": 43_199.0, "long": 172_799.0}

LINK_BANDS = {
    "ku": {
        "frequency_Hz": 12e9,
        "bandwidth_Hz": 50e6,
        "target_PFD_dBW_m2_MHz": -115.0,
        "rx_gain_dBi": 33.0,
        "noise_figure_dB": 5.0,
    },
    "ka": {
        "frequency_Hz": 20e9,
        "bandwidth_Hz": 50e6,
        "target_PFD_dBW_m2_MHz": -115.0,
        "rx_gain_dBi": 36.0,
        "noise_figure_dB": 5.0,
    },
    "fr1": {
        "frequency_Hz": 2.2e9,
        "bandwidth_Hz": 180e3,
        "target_PFD_dBW_m2_MHz": -116.0,
        "rx_gain_dBi": 3.0,
        "noise_figure_dB": 7.0,  # 3GPP TR 38.821
    },
}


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


def default_simulation_config(
    orbit_height_m: float = 1_000_000.0,
    kind: ConstellationKind = "delta",
    grid: Literal["small", "medium", "big"] = "small",
    duration: Literal["short", "medium", "long"] = "short",
    band: Literal["ku", "ka", "fr1"] = "ku",
) -> SimulationConfig:
    """Return a link simulation of the Arctic region with MATLAB's standard settings (default_config.m).

    The preset `default_walker_<kind>` with another orbit height, number of users, duration or band.

    The constellation is the optimum for 1030 km at every `orbit_height_m`: MATLAB takes the nearest altitude
    in optimal_constellations.mat, and 1030 km is the only one in it. Lower orbits need more satellites. To
    simulate another design, replace the `constellation` of the result.
    """
    preset = load_preset(f"default_walker_{kind}")
    return replace(
        preset,
        constellation=replace(preset.constellation, orbit_height_m=orbit_height_m),
        users=replace(preset.users, num_ues=GRID_NUM_UES[grid]),
        duration_s=DURATIONS_s[duration],
        link=replace(preset.link, **LINK_BANDS[band]),
    )
