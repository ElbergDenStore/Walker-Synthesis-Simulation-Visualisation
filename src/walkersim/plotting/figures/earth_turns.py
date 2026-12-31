"""Moving picture: the Earth turns under a low orbit, and the satellite passes over a whole band of latitudes.

    walkersim figure earth-turns --output src/walkersim/web/static/loops

One satellite flies for one day. Its positions come from SGP4, so the Earth turns below the plane and the
plane turns as well. The picture turns with the plane: the orbit stands still and the Earth turns eastward
under it, so that each new ground track lies west of the last one, by `track_shift_deg_per_turn`. The ground
from which the satellite stood high enough at some moment of the day is coloured: in the end, a band around
the globe, up to a latitude that the inclination sets.

The height is chosen so that the satellite goes around exactly 15 times while the Earth turns once under the
plane. So the last frame is followed by the first. The band of the day before fades out while the new one
begins.
"""

import argparse
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, features
from scipy.optimize import brentq

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import (
    day_under_plane_s,
    track_shift_deg_per_turn,
    turns_per_day_under_plane,
)
from walkersim.geometry.satellite_view import earth_central_angle_deg, highest_served_latitude_deg
from walkersim.plotting.figures.globe_frames import draw_frame, map_directions, turned_about_z
from walkersim.plotting.figures.loop_parts import write_numbers
from walkersim.plotting.figures.output import figure_command
from walkersim.propagation import sgp4_propagator, walker_delta_orbits

EPOCH = datetime(2025, 6, 1, 12, tzinfo=UTC)
INCLINATION_deg = 53.0
TURNS_PER_DAY = 15
MIN_ELEVATION_deg = 15.0

FRAMES_PER_TURN = 16
FRAME_DURATION_MS = 50
STEPS_PER_FRAME = 4
"""Between two frames the satellite moves by 22 degrees, too far for a smooth line."""
FADING_SHARE = 0.06
"""The band and the track of the day before are gone after this share of the loop."""
STILL_AT = 0.943
"""The still picture shows the finished band, with the satellite in front of the Earth."""

LOOP_QUALITY, STILL_QUALITY = 42, 85
"""At 42 the loop has 0.45 MB. The same frames have 6.4 MB as animated WebP."""


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the options of this loop."""
    parser.add_argument(
        "--frames-per-turn", type=int, default=FRAMES_PER_TURN, help="fewer are made faster, for a first look"
    )


def orbit_height_m() -> float:
    """Return the height at which the ground track closes after a day of `TURNS_PER_DAY` turns."""

    def turns_too_many(height_m: float) -> float:
        return float(turns_per_day_under_plane(height_m, INCLINATION_deg)) - TURNS_PER_DAY

    return brentq(turns_too_many, 300e3, 1000e3)


def satellite_positions(num_steps: int) -> np.ndarray:
    """Return the satellite over one day, both ends included: `[step, xyz]`, Earth-fixed, in Earth radii."""
    height_m = orbit_height_m()
    times_s = np.linspace(0, float(day_under_plane_s(height_m, INCLINATION_deg)), num_steps + 1)
    one_satellite = walker_delta_orbits(height_m, INCLINATION_deg, num_planes=1, sats_per_plane=1, phasing=0)
    return sgp4_propagator(one_satellite, EPOCH).positions_ecef(times_s)[:, 0] / EARTH_RADIUS_EQUATOR_m


def earth_angles_rad(positions: np.ndarray) -> np.ndarray:
    """Return the angle from the node of the plane to the Greenwich meridian, `[step]`.

    The satellite starts at the node. From then on the Earth turns eastward, once in the day.
    """
    node_longitude_rad = math.atan2(positions[0, 1], positions[0, 0])
    return np.linspace(0, 2 * np.pi, len(positions)) - node_longitude_rad


def first_step_in_view(positions: np.ndarray) -> np.ndarray:
    """Return the first step at which the satellite stands high enough, for each cell of the map."""
    # Infinite where it never does.
    cell_directions = map_directions().astype(np.float32)
    reach_deg = float(earth_central_angle_deg(orbit_height_m(), MIN_ELEVATION_deg))
    first_step = np.full(cell_directions.shape[:2], np.inf)
    for step, below in enumerate(_unit(positions).astype(np.float32)):
        is_in_view = cell_directions @ below >= math.cos(math.radians(reach_deg))
        first_step[is_in_view & np.isinf(first_step)] = step
    return first_step


def frames(frames_per_turn: int) -> list[Image.Image]:
    """Return the frames of the loop."""
    num_frames = TURNS_PER_DAY * frames_per_turn
    # Few frames still need a track of short pieces.
    steps_per_frame = math.ceil(STEPS_PER_FRAME * FRAMES_PER_TURN / frames_per_turn)
    positions = satellite_positions(num_frames * steps_per_frame)
    angles_rad = earth_angles_rad(positions)
    track = _unit(positions)
    first_step = first_step_in_view(positions)
    hours = float(day_under_plane_s(orbit_height_m(), INCLINATION_deg)) / 3600

    images = []
    for frame in range(num_frames):
        step = frame * steps_per_frame
        day_before = max(0.0, 1 - frame / (FADING_SHARE * num_frames))
        passed = np.where(first_step <= step, 1.0, day_before * np.isfinite(first_step))
        tracks = [(track[: step + 1], 1.0)] + ([(track, day_before)] if day_before else [])
        satellite = turned_about_z(positions[step], angles_rad[step])
        label = f"Hour {int(hours * frame / num_frames)}"
        images.append(draw_frame(angles_rad[step], passed, tracks, _orbit(), satellite, label))
    return images


def _unit(positions: np.ndarray) -> np.ndarray:
    return positions / np.linalg.norm(positions, axis=-1, keepdims=True)


def _orbit() -> np.ndarray:
    """Return the circle of the orbit in the axes of the plane, `[point, xyz]`."""
    along = np.linspace(0, 2 * np.pi, 361)
    inclination = math.radians(INCLINATION_deg)
    radius = 1 + orbit_height_m() / EARTH_RADIUS_EQUATOR_m
    across = np.sin(along)
    return radius * np.stack(
        [np.cos(along), across * math.cos(inclination), across * math.sin(inclination)], axis=-1
    )


def numbers() -> dict[str, Any]:
    """Return what the loop shows."""
    height_m = orbit_height_m()
    day_s = float(day_under_plane_s(height_m, INCLINATION_deg))
    duration_s = TURNS_PER_DAY * FRAMES_PER_TURN * FRAME_DURATION_MS / 1000
    return {
        "orbit_height_km": height_m / 1000,
        "inclination_deg": INCLINATION_deg,
        "min_elevation_deg": MIN_ELEVATION_deg,
        "turns": TURNS_PER_DAY,
        "minutes_per_turn": day_s / 60 / TURNS_PER_DAY,
        "track_shift_west_deg_per_turn": float(track_shift_deg_per_turn(height_m, INCLINATION_deg)),
        "highest_latitude_in_band_deg": highest_served_latitude_deg(
            height_m, INCLINATION_deg, MIN_ELEVATION_deg
        ),
        "hours_shown": day_s / 3600,
        "speed_up": day_s / duration_s,
        "duration_s": duration_s,
    }


def make(output_dir: Path, frames_per_turn: int = FRAMES_PER_TURN) -> list[Path]:
    """Write `earth-turns.avif`, the still picture `earth-turns-still.jpg`, and the numbers."""
    if not features.check("avif"):
        raise SystemExit("earth-turns needs Pillow 11.3 or newer, which writes AVIF")
    output_dir.mkdir(parents=True, exist_ok=True)
    first, *others = images = frames(frames_per_turn)
    loop_path, still_path = output_dir / "earth-turns.avif", output_dir / "earth-turns-still.jpg"
    first.save(
        loop_path,
        save_all=True,
        append_images=others,
        duration=FRAME_DURATION_MS * FRAMES_PER_TURN // frames_per_turn,
        quality=LOOP_QUALITY,
    )
    images[int(STILL_AT * len(images))].save(still_path, quality=STILL_QUALITY, subsampling=0)
    options = {} if frames_per_turn == FRAMES_PER_TURN else {"frames_per_turn": frames_per_turn}
    command = figure_command("earth-turns", **options)
    numbers_path = write_numbers(output_dir / "earth-turns.json", command=command, numbers=numbers())
    return [loop_path, still_path, numbers_path]
