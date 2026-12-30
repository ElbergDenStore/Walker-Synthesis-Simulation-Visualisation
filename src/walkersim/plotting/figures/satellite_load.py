"""How many users each satellite serves over time, and how they share the beams of the busiest one (report).

plot_beam_utilization.m reads its results from a field that the MATLAB simulator no longer returns, so it does
not run any more. This is what it was made to show, read from the script, the report's images and its text:

- the 56 satellites of a Walker Delta at 1000 km and users by population, for one hour with its stop time
- `satellite-utilisation`: the users connected to each satellite in each minute
- `beam-load`, `beam-load-zoom`: the users in each beam of the satellite and at the time with the most users

The script built its own beams for 40 dBi. Here they are the simulator's, by default for the 38.5 dBi that the
report's text names.
"""

import argparse
from dataclasses import dataclass, replace
from datetime import timedelta
from pathlib import Path

import numpy as np
from matplotlib import patheffects
from matplotlib import pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.figure import Figure

from walkersim.config import SimulationConfig, load_preset
from walkersim.coverage import NO_SATELLITE
from walkersim.link.beams import BeamGrid, half_power_radius
from walkersim.link.geometry import nadir_angle_deg
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.report_runs import (
    FigureRun,
    add_run_argument,
    population_users_config,
    require_link,
    run_for_figure,
    save_run_figure,
)
from walkersim.plotting.figures.run_titles import constellation_name, geometry_parameters, users_text
from walkersim.plotting.style import COLORMAP, ORANGE, add_colorbar, apply_style, axis_label, figure_title
from walkersim.results import SavedRun

COLOR_LIMIT_PERCENTILE = 90
POINTS_PER_OUTLINE = 41
MARGIN_DEG = 2.0
ZOOM_IN_BEAM_RADII = 4.0

UTILISATION_NOTES = (
    "Satellites are numbered from 1, plane by plane, as in the report; the simulator counts from 0. The "
    "report's users are another random draw from the same raster, so the counts differ a little."
)
BEAM_NOTES = (
    "The report's beams came from a grid of its own for 40 dBi with 0.9 degrees radius. These are the "
    "beams the simulator uses, so they are larger and hold more users each; --tx-gain-dbi 40 comes close "
    "to the report's. North is up and east to the right; the report has north to the right and east up. "
    "Each user's direction is turned by its own meridian, as in MATLAB (docs/findings.md, point 10a)."
)


@dataclass(frozen=True)
class BeamLoad:
    """The users in the beams of the satellite with the most users, when it has the most."""

    satellite: int
    """Counted from 0."""
    time_step: int
    users_per_beam: np.ndarray
    """`[beam]`"""

    @property
    def color_limit(self) -> float:
        """The end of the colour scale. A few city beams hold far more users than all others."""
        return float(np.percentile(self.users_per_beam[self.users_per_beam > 0], COLOR_LIMIT_PERCENTILE))


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the options of the three figures."""
    add_run_argument(parser)
    parser.add_argument(
        "--tx-gain-dbi",
        dest="tx_gain_dBi",
        type=float,
        help="gain of the satellite's array, which sets the size of the beams (without this option: 38.5 "
        "dBi, the simulator's choice for this height)",
    )


def users_per_satellite(serving_satellite: np.ndarray, num_sats: int) -> np.ndarray:
    """Return the number of connected users, `[satellite, time]`, from the serving satellites `[ue, time]`."""
    counts = [
        np.bincount(satellites[satellites != NO_SATELLITE], minlength=num_sats)
        for satellites in serving_satellite.T
    ]
    return np.stack(counts, axis=1)


def peak_beam_load(run: SavedRun) -> BeamLoad:
    """Return the load of the beams at the highest number of users that any satellite has at any time."""
    serving_satellite = run.result.service.serving_satellite
    utilisation = users_per_satellite(serving_satellite, run.config.constellation.num_sats)
    satellite, time_step = np.unravel_index(utilisation.argmax(), utilisation.shape)
    is_connected = serving_satellite[:, time_step] == satellite
    beams = run.result.link.signals.serving_beam[is_connected, time_step]
    num_beams = run.result.link.setup.beam_grid.num_beams
    return BeamLoad(int(satellite), int(time_step), np.bincount(beams, minlength=num_beams))


def steering_angles_deg(u_north: np.ndarray, v_east: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return how far a direction is from straight down, in degrees towards the east and towards the north."""
    sin_nadir = np.hypot(u_north, v_east)
    # Straight down has no direction; there, dividing by any number gives 0.
    angle_per_sine = np.degrees(np.arcsin(sin_nadir)) / np.where(sin_nadir > 0, sin_nadir, 1)
    return v_east * angle_per_sine, u_north * angle_per_sine


def beam_outlines_deg(beam_grid: BeamGrid) -> np.ndarray:
    """Return the half-power circle of every beam as steering angles, `[beam, point, (east, north)]`."""
    around = np.linspace(0, 2 * np.pi, POINTS_PER_OUTLINE)
    radius = half_power_radius(beam_grid.num_elements_u)
    east_deg, north_deg = steering_angles_deg(
        beam_grid.u_center[:, None] + radius * np.cos(around),
        beam_grid.v_center[:, None] + radius * np.sin(around),
    )
    return np.stack([east_deg, north_deg], axis=-1)


def draw_utilisation(run: SavedRun) -> Figure:
    """Draw the connected users of every satellite over time, one row per satellite."""
    num_sats = run.config.constellation.num_sats
    connected = users_per_satellite(run.result.service.serving_satellite, num_sats)

    apply_style()
    figure, axes = plt.subplots()
    axes.grid(visible=False)
    image = axes.pcolormesh(
        run.result.times_s / 60, np.arange(1, num_sats + 1), connected, shading="nearest", cmap=COLORMAP
    )
    axes.set(xlabel=axis_label("time from start", "min"), ylabel=axis_label("satellite number", None))
    add_colorbar(image, axes, "connected users", None)
    parameters = geometry_parameters(run.config) | {"users": users_text(run)}
    axes.set_title(figure_title(f"satellite utilisation: {constellation_name(run.config)}", parameters))
    return figure


def draw_beam_load(run: SavedRun, load: BeamLoad, *, zoom: bool) -> Figure:
    """Draw the users per beam over the whole field of view, or around the beam with the most users."""
    outlines_deg = beam_outlines_deg(run.result.link.setup.beam_grid)
    is_active = load.users_per_beam > 0

    apply_style()
    figure, axes = plt.subplots(layout="compressed")  # keeps the square plot in the middle
    axes.add_collection(PolyCollection(outlines_deg, facecolors="none", edgecolors="#D0D0D0", linewidths=0.4))
    active = PolyCollection(
        outlines_deg[is_active],
        array=load.users_per_beam[is_active],
        cmap=COLORMAP,
        edgecolors="black",
        linewidths=1.2 if zoom else 0.3,
        alpha=0.85,
    )
    active.set_clim(0, load.color_limit)
    axes.add_collection(active)
    axes.set_aspect("equal")
    if zoom:
        _zoom_on_busiest_beam(axes, run.result.link.setup.beam_grid, load, outlines_deg)
    else:
        _show_edge_of_coverage(axes, run.config)
    axes.set_xlabel(axis_label("steering angle towards east", "deg"), fontsize=11)
    axes.set_ylabel(axis_label("steering angle towards north", "deg"), fontsize=11)
    colorbar = figure.colorbar(active, ax=axes, pad=0.02, extend="max")
    colorbar.set_label(axis_label("connected users per beam", None), fontsize=11)
    figure.legend(loc="outside left lower", fontsize=8)
    figure.suptitle(_beam_load_title(run, load, zoom), fontsize=10, weight="bold")
    return figure


def make_utilisation(
    output_dir: Path, run: Path | None = None, tx_gain_dBi: float | None = None
) -> list[Path]:
    """Write `satellite_utilization.png`."""
    name = "satellite-utilisation"
    figure_run = _population_run(name, run, tx_gain_dBi)
    if figure_run.run.result.service is None:
        raise SystemExit(f"--run {run}: no service history; simulate it with --store-service")
    path = output_dir / "satellite_utilization.png"
    command = figure_command(name, run=run, tx_gain_dBi=tx_gain_dBi)
    return save_run_figure(
        draw_utilisation(figure_run.run), path, figure_run, command=command, about_report=UTILISATION_NOTES
    )


def make_beam_load(output_dir: Path, run: Path | None = None, tx_gain_dBi: float | None = None) -> list[Path]:
    """Write `full_fov.png`."""
    return _make_beam_load(output_dir / "full_fov.png", "beam-load", run, tx_gain_dBi, zoom=False)


def make_beam_load_zoom(
    output_dir: Path, run: Path | None = None, tx_gain_dBi: float | None = None
) -> list[Path]:
    """Write `zoom_fov.png`."""
    return _make_beam_load(output_dir / "zoom_fov.png", "beam-load-zoom", run, tx_gain_dBi, zoom=True)


def _make_beam_load(
    path: Path, name: str, folder: Path | None, tx_gain_dBi: float | None, *, zoom: bool
) -> list[Path]:
    figure_run = _population_run(name, folder, tx_gain_dBi)
    require_link(figure_run, name)
    load = peak_beam_load(figure_run.run)
    return save_run_figure(
        draw_beam_load(figure_run.run, load, zoom=zoom),
        path,
        figure_run,
        command=figure_command(name, run=folder, tx_gain_dBi=tx_gain_dBi),
        about_report=f"{UTILISATION_NOTES} {BEAM_NOTES}",
    )


def _population_run(name: str, folder: Path | None, tx_gain_dBi: float | None) -> FigureRun:
    """Return the run of the report: one hour of the default Walker Delta, with users by population."""
    if folder is not None and tx_gain_dBi is not None:
        raise SystemExit(f"{name}: --run shows a finished run, whose gain --tx-gain-dbi cannot change")
    preset = load_preset("default_walker_delta")
    config = replace(
        preset,
        include_stop_time=True,  # the report's busiest moment is the stop time itself, 12:59:59
        users=population_users_config(name, folder),
        link=replace(preset.link, tx_gain_dBi=tx_gain_dBi),
    )
    return run_for_figure(config, folder)


def _show_edge_of_coverage(axes: plt.Axes, config: SimulationConfig) -> None:
    """Draw the angle at which the satellite is at the minimum elevation, and fit the axes to it."""
    edge_deg = float(nadir_angle_deg(config.constellation.orbit_height_m, config.min_elevation_deg))
    around = np.linspace(0, 2 * np.pi, 361)
    axes.plot(
        edge_deg * np.cos(around), edge_deg * np.sin(around), "--", color=ORANGE, label="Edge of Coverage"
    )
    range_deg = (-edge_deg - MARGIN_DEG, edge_deg + MARGIN_DEG)
    axes.set(xlim=range_deg, ylim=range_deg)


def _zoom_on_busiest_beam(
    axes: plt.Axes, beam_grid: BeamGrid, load: BeamLoad, outlines_deg: np.ndarray
) -> None:
    """Frame the beam with the most users and write the number of users on every active beam."""
    east_deg, north_deg = steering_angles_deg(beam_grid.u_center, beam_grid.v_center)
    busiest = int(load.users_per_beam.argmax())
    axes.plot(*outlines_deg[busiest].T, color=ORANGE, linewidth=3, label="Most Users")
    half_width_deg = ZOOM_IN_BEAM_RADII * np.degrees(half_power_radius(beam_grid.num_elements_u))
    axes.set_xlim(east_deg[busiest] - half_width_deg, east_deg[busiest] + half_width_deg)
    axes.set_ylim(north_deg[busiest] - half_width_deg, north_deg[busiest] + half_width_deg)
    white_edge = [patheffects.withStroke(linewidth=2.5, foreground="white")]
    for beam in np.flatnonzero(load.users_per_beam):
        axes.text(
            east_deg[beam],
            north_deg[beam],
            f"{load.users_per_beam[beam]}",
            ha="center",
            va="center",
            fontsize=9,
            weight="bold",
            path_effects=white_edge,
            clip_on=True,
        )


def _beam_load_title(run: SavedRun, load: BeamLoad, zoom: bool) -> str:
    config = run.config
    time = config.start_time_utc + timedelta(seconds=float(run.result.times_s[load.time_step]))
    constellation = config.constellation
    parameters = {
        "orbit height": f"{constellation.orbit_height_m / 1e3:g} km",
        "inclination": f"{constellation.inclination_deg:.4g}°",
        "min. elevation": f"{config.min_elevation_deg:g}°",
        "transmit gain": f"{run.result.link.setup.tx_gain_dBi:.1f} dBi",
        "active beams": f"{np.count_nonzero(load.users_per_beam)} of {len(load.users_per_beam)}",
        "colours up to": f"{COLOR_LIMIT_PERCENTILE}th percentile",
        "connected users": f"{load.users_per_beam.sum()} of {users_text(run)}",
        "time": f"{time:%Y-%m-%d %H:%M:%S} UTC",
    }
    subject = "around the busiest beam" if zoom else "peak beam load"
    return figure_title(
        f"{subject}: satellite {load.satellite + 1}, {constellation_name(config)}", parameters
    )
