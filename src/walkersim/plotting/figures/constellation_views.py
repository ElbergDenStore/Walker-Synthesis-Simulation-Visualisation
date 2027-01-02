"""3D views of the smallest Walker Delta and Star at 1000 and 700 km (report), drawn by the viewer."""

import dataclasses
from pathlib import Path

from walkersim.config import SimulationConfig, load_preset
from walkersim.plotting.figures.delta_vs_star import compare
from walkersim.plotting.figures.designs import design_at
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.stored_sweeps import (
    DELTA_SWEEP,
    add_arguments,
    option_unless_default,
    read_deltas,
    sweep_origin,
)
from walkersim.plotting.viewer import render_constellation
from walkersim.plotting.viewer_scene import Camera

__all__ = ["add_arguments", "make_delta_700", "make_delta_1000", "make_star_700", "make_star_1000"]

REPORT_CAMERA = Camera(latitude_deg=57.0, longitude_deg=-9.0)


def view_config(kind: str, orbit_height_km: float, sweep: Path = DELTA_SWEEP) -> SimulationConfig:
    """Return the simulation to show: the Delta of the sweep at this height, or the Star of the formula."""
    comparison = compare([design_at(read_deltas(sweep), orbit_height_km)])[0]
    design = comparison.delta if kind == "delta" else comparison.star
    preset = load_preset(f"default_walker_{kind}")
    constellation = dataclasses.replace(
        preset.constellation,
        orbit_height_m=orbit_height_km * 1000,
        inclination_deg=design.inclination_deg,
        num_planes=design.num_planes,
        sats_per_plane=design.sats_per_plane,
        phasing=design.phasing if kind == "delta" else None,
    )
    return dataclasses.replace(preset, constellation=constellation)


def make_delta_1000(output_dir: Path, sweep: Path = DELTA_SWEEP) -> list[Path]:
    """Write `delta_1000.png`."""
    return _make(output_dir, "delta", 1000, sweep)


def make_star_1000(output_dir: Path, sweep: Path = DELTA_SWEEP) -> list[Path]:
    """Write `star_1000.png`."""
    return _make(output_dir, "star", 1000, sweep)


def make_delta_700(output_dir: Path, sweep: Path = DELTA_SWEEP) -> list[Path]:
    """Write `delta_700.png`."""
    return _make(output_dir, "delta", 700, sweep)


def make_star_700(output_dir: Path, sweep: Path = DELTA_SWEEP) -> list[Path]:
    """Write `star_700.png`."""
    return _make(output_dir, "star", 700, sweep)


def _make(output_dir: Path, kind: str, orbit_height_km: int, sweep: Path) -> list[Path]:
    command = figure_command(
        f"constellation-{kind}-{orbit_height_km}", sweep=option_unless_default(sweep, DELTA_SWEEP)
    )
    path = output_dir / f"{kind}_{orbit_height_km}.png"
    config = view_config(kind, orbit_height_km, sweep)
    origin = sweep_origin(sweep).sentence() if kind == "delta" else "street-of-coverage formula, computed now"
    notes = f"Constellation: {origin}."
    return [render_constellation(config, path, command=command, camera=REPORT_CAMERA, notes=notes)]
