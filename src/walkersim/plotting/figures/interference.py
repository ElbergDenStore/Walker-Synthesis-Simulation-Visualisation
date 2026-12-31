"""The beams around one user at the moment of its worst interference, for frequency reuse 1 and 3 (report).

A user in Aalborg under the Walker Delta of the preset default_walker_delta, for 30 minutes in steps of 0.1
s. The figure shows the moment with the lowest SIR: the serving beam, the nearest beams on the same channel,
and the gain of each towards the user. It explains the interference between the beams of one satellite, so
only those of the serving satellite count.
"""

from dataclasses import dataclass, replace
from datetime import timedelta
from pathlib import Path

import numpy as np
from matplotlib import patheffects
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.config import SimulationConfig, UserConfig, load_preset
from walkersim.geodesy import geodetic_to_ecef
from walkersim.link.beams import BeamGrid, half_power_radius
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.report_runs import (
    add_run_argument,
    require_link,
    run_for_figure,
    save_run_figure,
)
from walkersim.plotting.figures.run_titles import constellation_name
from walkersim.plotting.stated_design import full_angle
from walkersim.plotting.style import BLUE, ORANGE, apply_style, figure_title
from walkersim.propagation import velocities_ecef
from walkersim.reference.beam_gain import array_factor, relative_gain
from walkersim.reference.satellite_frame import direction_to_user
from walkersim.results import SavedRun
from walkersim.simulate import propagator_from_config

add_arguments = add_run_argument

AALBORG_LATITUDE_DEG = 57.0488
AALBORG_LONGITUDE_DEG = 9.9217
SAMPLE_TIME_S = 0.1
DURATION_S = 30 * 60 - 1

# Beams up to this much further away than the nearest co-channel beam belong to the first ring.
FIRST_RING_TOLERANCE = 1.05
HALF_POWER_dB = -3.0

NOTES = (
    "The lowest SIR falls in a corner between three beams, as in the report's image, but at another time "
    "and place: the report's constellation is not known. The gains are relative to each beam's own centre. "
    "The SIR counts every co-channel beam of the serving satellite, not only the ring shown, and no beam of "
    "another satellite. The beams are fixed to the satellite, with u along its flight."
)


@dataclass(frozen=True)
class Snapshot:
    """The beams that matter to one user at one time."""

    ue: int
    time_step: int
    u: float
    """Direction in which the satellite sees the user."""
    v: float
    beams: np.ndarray
    """Beam numbers `[beam]`: the serving beam, then the nearest beams on its channel."""
    gain_dB: np.ndarray
    """Gain of each of these beams towards the user, relative to its own centre, `[beam]`."""


def aalborg_config(frequency_reuse_factor: int) -> SimulationConfig:
    """Return the run of the script: one user in Aalborg."""
    preset = load_preset("default_walker_delta")
    beams = replace(preset.link.beams, frequency_reuse_factor=frequency_reuse_factor)
    return replace(
        preset,
        duration_s=DURATION_S,
        sample_time_s=SAMPLE_TIME_S,
        latitude_range_deg=(AALBORG_LATITUDE_DEG, AALBORG_LATITUDE_DEG),
        # A random place in a region without extent is that place.
        users=UserConfig(
            kind="random", num_ues=1, longitude_range_deg=(AALBORG_LONGITUDE_DEG, AALBORG_LONGITUDE_DEG)
        ),
        link=replace(preset.link, beams=beams, interference="serving_satellite"),
    )


def worst_snapshot(run: SavedRun) -> Snapshot:
    """Return the beams at the lowest SIR of all users and times."""
    link = run.result.link
    SIR_dB = link.budget.SIR_dB
    ue, time_step = np.unravel_index(np.nanargmin(SIR_dB), SIR_dB.shape)
    u, v = direction_of_user(run, ue, time_step)
    beam_grid = link.setup.beam_grid
    serving = link.signals.serving_beam[ue, time_step]
    beams = np.append(serving, first_ring(beam_grid, serving))
    gain_dB = 10 * np.log10(relative_gain(beam_grid, beams, u, v))
    return Snapshot(int(ue), int(time_step), u, v, beams, gain_dB)


def direction_of_user(run: SavedRun, ue: int, time_step: int) -> tuple[float, float]:
    """Return the direction (u, v) in which the serving satellite sees a user at one time."""
    propagator = propagator_from_config(run.config)
    time_s = run.result.times_s[[time_step]]
    satellite = run.result.service.serving_satellite[ue, time_step]
    users = run.result.users
    u, v = direction_to_user(
        propagator.positions_ecef(time_s)[0, satellite],
        velocities_ecef(propagator, time_s)[0, satellite],
        geodetic_to_ecef(users.latitude_deg[ue], users.longitude_deg[ue]),
    )
    return float(u), float(v)


def first_ring(beam_grid: BeamGrid, beam: int) -> np.ndarray:
    """Return the co-channel beams at the smallest distance from a beam: six inside a hexagonal grid."""
    others = np.flatnonzero(beam_grid.channel == beam_grid.channel[beam])
    others = others[others != beam]
    distance = np.hypot(
        beam_grid.u_center[others] - beam_grid.u_center[beam],
        beam_grid.v_center[others] - beam_grid.v_center[beam],
    )
    return others[distance <= FIRST_RING_TOLERANCE * distance.min()]


def half_power_outline(num_elements: int, num_points: int = 361) -> tuple[np.ndarray, np.ndarray]:
    """Return the closed line in u and v around a beam's centre where the array factor is -3 dB.

    The pattern of a square array is the product of two rows, so the line is a rounded square, not a circle.
    Bisection finds its radius in each direction.
    """
    direction = np.linspace(0, 2 * np.pi, num_points)
    inside = np.zeros(num_points)
    outside = np.full(num_points, 1.4 * half_power_radius(num_elements))
    for _ in range(40):
        radius = (inside + outside) / 2
        amplitude = array_factor(num_elements, radius * np.cos(direction)) * array_factor(
            num_elements, radius * np.sin(direction)
        )
        is_inside = 20 * np.log10(np.abs(amplitude)) > HALF_POWER_dB
        inside, outside = np.where(is_inside, radius, inside), np.where(is_inside, outside, radius)
    return inside * np.cos(direction), inside * np.sin(direction)


def draw(run: SavedRun, snapshot: Snapshot) -> Figure:
    """Draw the half-power outlines of the beams in the satellite's u/v plane, and the user."""
    beam_grid = run.result.link.setup.beam_grid
    outline_u, outline_v = half_power_outline(beam_grid.num_elements_u)

    apply_style()
    figure, axes = plt.subplots()
    white_edge = [patheffects.withStroke(linewidth=3, foreground="white")]
    for number, (beam, gain_dB) in enumerate(zip(snapshot.beams, snapshot.gain_dB, strict=True)):
        u, v = beam_grid.u_center[beam], beam_grid.v_center[beam]
        color = BLUE if number == 0 else ORANGE
        labels = {0: ("Serving Beam (-3 dB)", "Towards User"), 1: ("Co-Channel Beam (-3 dB)", None)}
        outline_label, line_label = labels.get(number, (None, None))
        axes.plot([snapshot.u, u], [snapshot.v, v], ":", color="gray", linewidth=1.2, label=line_label)
        axes.plot(u + outline_u, v + outline_v, color=color, linewidth=1.8, label=outline_label)
        axes.plot(u, v, "o", color=color, markersize=5)
        axes.annotate(
            f"{gain_dB:.1f} dB",
            (u, v),
            xytext=(0, 7),
            textcoords="offset points",
            ha="center",
            fontsize=9,
            weight="bold",
            path_effects=white_edge,
        )
    axes.plot(snapshot.u, snapshot.v, "o", color="black", markersize=8, label="User")
    axes.set_aspect("equal", adjustable="datalim")
    axes.margins(0.04)
    axes.set_xlabel("u, along the Flight")
    axes.set_ylabel("v, across the Flight")
    axes.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), fontsize=9)
    figure.suptitle(_title(run, snapshot), fontsize=11, weight="bold")
    return figure


def make_reuse_1(output_dir: Path, run: Path | None = None) -> list[Path]:
    """Write `BeamWorstFRF1.png`."""
    return _make(output_dir, 1, run)


def make_reuse_3(output_dir: Path, run: Path | None = None) -> list[Path]:
    """Write `BeamWorstFRF3.png`."""
    return _make(output_dir, 3, run)


def _title(run: SavedRun, snapshot: Snapshot) -> str:
    config, result, cell = run.config, run.result, (snapshot.ue, snapshot.time_step)
    latitude_deg, longitude_deg = result.users.latitude_deg[cell[0]], result.users.longitude_deg[cell[0]]
    time = config.start_time_utc + timedelta(seconds=result.times_s[snapshot.time_step])
    parameters = {
        "orbit height": f"{config.constellation.orbit_height_m / 1e3:g} km",
        "inclination": f"{full_angle(config.constellation.inclination_deg)}°",
        "frequency": f"{config.link.frequency_Hz / 1e9:g} GHz",
        "frequency reuse": f"{config.link.beams.frequency_reuse_factor}",
        "interference": config.link.interference.replace("_", " "),
        "utilisation": f"{100 * config.link.resource_utilisation:g} %",
        "SIR": f"{result.link.budget.SIR_dB[cell]:.1f} dB",
        "user": f"{latitude_deg:.2f}° N, {longitude_deg:.2f}° E",
        "elevation": f"{result.service.elevation_deg[cell]:.1f}°",
        "time": f"{time:%Y-%m-%d %H:%M:%S} UTC",
    }
    return figure_title(f"gains at the lowest SIR: {constellation_name(config)}", parameters)


def _make(output_dir: Path, frequency_reuse_factor: int, folder: Path | None) -> list[Path]:
    name = f"interference-reuse-{frequency_reuse_factor}"
    figure_run = run_for_figure(aalborg_config(frequency_reuse_factor), folder)
    require_link(figure_run, name)
    run = figure_run.run
    if run.config.link.beams.frequency_reuse_factor != frequency_reuse_factor:
        raise SystemExit(f"{name}: the run in {folder} has another frequency reuse factor")
    return save_run_figure(
        draw(run, worst_snapshot(run)),
        output_dir / f"BeamWorstFRF{frequency_reuse_factor}.png",
        figure_run,
        command=figure_command(name, run=folder),
        about_report=NOTES,
    )
