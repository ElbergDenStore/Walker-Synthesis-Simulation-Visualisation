"""The presets of a simulation with few users and time steps, so that a test takes next to no time."""

from dataclasses import replace

from walkersim.config import SimulationConfig, load_preset


def quick_preset(name: str) -> SimulationConfig:
    """Return the preset `name` with 6 users for one hour less a second: 60 time steps."""
    preset = load_preset(name)
    users = replace(preset.users, num_ues=6, longitude_range_deg=(-60, 30))
    return replace(preset, duration_s=3599, users=users)
