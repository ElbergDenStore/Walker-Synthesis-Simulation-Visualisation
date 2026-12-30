"""An example of a small coverage gap: from afar, close up, and at the same place a little later (report).

The settings of the report's three screenshots are not recorded, so this is another gap: that of a Walker
Delta one satellite per plane short of the smallest one that covers the region. Gaps of this constellation
move over the ground and change size. This one is near its smallest, about 80 km long, in the Baltic Sea. A
user in it is covered again after ten seconds, when the gap has moved on to the west.
"""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np

from walkersim.config import SimulationConfig, load_preset
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.viewer import render_constellation
from walkersim.plotting.viewer_scene import Camera, ViewOptions
from walkersim.simulate import users_from_config
from walkersim.users import Users

GAP_LATITUDE_DEG = 59.12
GAP_LONGITUDE_DEG = 20.69
GAP_TIME_S = 113.0
CLOSED_TIME_S = 123.0
NUM_OTHER_USERS = 200

OVERVIEW_CAMERA = Camera(latitude_deg=GAP_LATITUDE_DEG, longitude_deg=GAP_LONGITUDE_DEG, distance_m=9_500e3)
CLOSE_CAMERA = replace(OVERVIEW_CAMERA, distance_m=6_750e3)
OVERVIEW_MAP = "50m"
CLOSE_MAP = "10m"

NOTES = (
    "An example gap, not the one in the report: the settings of the report's screenshots are not recorded. "
    "The constellation has 4 satellites fewer than the smallest Walker Delta at this height. The user in the "
    f"gap was placed there on purpose and is without a satellite for 10 seconds. The other {NUM_OTHER_USERS} "
    "are spread evenly over the region, and none of them is near enough to notice this gap."
)


def gap_config() -> SimulationConfig:
    """Return a Walker Delta at 1000 km that is slightly too small, with evenly spread users."""
    preset = load_preset("default_walker_delta")
    constellation = replace(
        preset.constellation, inclination_deg=75, num_planes=4, sats_per_plane=13, phasing=2
    )
    users = replace(preset.users, num_ues=NUM_OTHER_USERS, longitude_range_deg=(-(73 + 10 / 60), 33.5))
    return replace(preset, constellation=constellation, users=users)


def users_and_gap(config: SimulationConfig) -> Users:
    """Return the evenly spread users and, as the last one, a user in the gap."""
    spread = users_from_config(config)
    return Users(
        np.append(spread.latitude_deg, GAP_LATITUDE_DEG), np.append(spread.longitude_deg, GAP_LONGITUDE_DEG)
    )


def make_overview(output_dir: Path) -> list[Path]:
    """Write `coverage_gap_1.png`."""
    path = output_dir / "coverage_gap_1.png"
    return _make(path, "coverage-gap-overview", GAP_TIME_S, OVERVIEW_CAMERA, OVERVIEW_MAP)


def make_zoom(output_dir: Path) -> list[Path]:
    """Write `coverage_gap_2.png`."""
    return _make(output_dir / "coverage_gap_2.png", "coverage-gap-zoom", GAP_TIME_S, CLOSE_CAMERA, CLOSE_MAP)


def make_closed(output_dir: Path) -> list[Path]:
    """Write `coverage_gap_3.png`."""
    path = output_dir / "coverage_gap_3.png"
    return _make(path, "coverage-gap-closed", CLOSED_TIME_S, CLOSE_CAMERA, CLOSE_MAP)


def _make(path: Path, name: str, time_s: float, camera: Camera, map_resolution: str) -> list[Path]:
    config = gap_config()
    render_constellation(
        config,
        path,
        command=figure_command(name),
        options=ViewOptions(time_s=time_s, users="covered", map_resolution=map_resolution),
        camera=camera,
        users=users_and_gap(config),
    )
    _add_notes(path.with_suffix(".json"), NOTES)
    return [path]


def _add_notes(sidecar_path: Path, notes: str) -> None:
    """Put the notes in front of those that the viewer writes to every sidecar."""
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    sidecar["notes"] = f"{notes} {sidecar['notes']}"
    sidecar_path.write_text(json.dumps(sidecar, indent=2) + "\n", encoding="utf-8")
