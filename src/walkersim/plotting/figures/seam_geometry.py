"""How far the two planes at the seam of a Walker Star drift apart when the orbits are inclined (report).

At the seam, one plane flies north where its neighbour flies south. Orbits below 90 degrees lean away from
each other there, so the gap in longitude grows with latitude.
"""

from collections.abc import Callable
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.axes import Axes

from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.walker_star_analytical import TICK_LABEL_DISTANCE_PT
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import SERIES_COLORS, apply_style, axis_label, figure_title

GAP_AT_EQUATOR_DEG = 26.0
INCLINATIONS_DEG = (80, 87, 90)
LATITUDE_STEP_DEG = 0.01


def latitudes_deg(inclination_deg: float) -> np.ndarray:
    """Return the latitudes from the equator to the highest one the orbit reaches."""
    return np.linspace(0, inclination_deg, round(inclination_deg / LATITUDE_STEP_DEG) + 1)


def track_drift_deg(latitude_deg: np.ndarray, inclination_deg: float) -> np.ndarray:
    """Return how far a track has moved in longitude since the equator: arcsin(tan(phi) / tan(i)).

    A polar track follows a meridian and does not drift.
    """
    if inclination_deg == 90:
        return np.zeros_like(latitude_deg)
    sine = np.tan(np.radians(latitude_deg)) / np.tan(np.radians(inclination_deg))
    return np.degrees(np.arcsin(np.minimum(sine, 1)))


def seam_gap_deg(latitude_deg: np.ndarray, inclination_deg: float) -> np.ndarray:
    """Return the great-circle angle between the two tracks at the same latitude.

    With x the gap in longitude, which is the one at the equator plus twice the drift:
    cos(gap) = sin^2(phi) + cos^2(phi) cos(x).
    """
    latitude = np.radians(latitude_deg)
    longitude_gap = np.radians(GAP_AT_EQUATOR_DEG + 2 * track_drift_deg(latitude_deg, inclination_deg))
    cosine = np.sin(latitude) ** 2 + np.cos(latitude) ** 2 * np.cos(longitude_gap)
    return np.degrees(np.arccos(np.clip(cosine, -1, 1)))


def make_tracks(output_dir: Path) -> list[Path]:
    """Write `seam_track_bowing.png`."""
    return _make(output_dir / "seam_track_bowing.png", "seam-tracks", draw_tracks)


def make_gap(output_dir: Path) -> list[Path]:
    """Write `seam_gc_gap_vs_latitude.png`."""
    return _make(output_dir / "seam_gc_gap_vs_latitude.png", "seam-gap", draw_gap)


def draw_tracks(axes: Axes) -> None:
    """Draw the northbound track (solid) and the southbound one (dashed) around the middle of the seam."""
    for inclination_deg, color in zip(INCLINATIONS_DEG, SERIES_COLORS, strict=False):
        latitude_deg = latitudes_deg(inclination_deg)
        east_deg = GAP_AT_EQUATOR_DEG / 2 + track_drift_deg(latitude_deg, inclination_deg)
        axes.plot(east_deg, latitude_deg, color=color, label=f"{inclination_deg}°, Northbound")
        axes.plot(-east_deg, latitude_deg, "--", color=color, label=f"{inclination_deg}°, Southbound")
    axes.set(
        xlim=(-110, 110),
        ylim=(0, 90),
        xlabel=axis_label("longitude from middle of seam", "deg"),
        ylabel=axis_label("latitude", "deg"),
    )
    axes.legend(title="Inclination", loc="lower right", fontsize=9)
    axes.set_title(figure_title("tracks of the two planes at a walker star seam", _parameters()))


def draw_gap(axes: Axes) -> None:
    """Draw the great-circle gap for each inclination."""
    for inclination_deg, line_style in zip(INCLINATIONS_DEG, ("-", "--", "-."), strict=True):
        latitude_deg = latitudes_deg(inclination_deg)
        gap_deg = seam_gap_deg(latitude_deg, inclination_deg)
        axes.plot(latitude_deg, gap_deg, line_style, label=f"{inclination_deg}°")
    axes.set(
        xlim=(0, 90),
        ylim=(0, 35),
        xlabel=axis_label("latitude", "deg"),
        ylabel=axis_label("great-circle gap", "deg"),
    )
    axes.legend(title="Inclination", loc="lower left")
    axes.set_title(figure_title("distance across a walker star seam", _parameters()))


def _parameters() -> dict[str, str]:
    return {"gap at equator": f"{GAP_AT_EQUATOR_DEG:g}°"}


def _make(path: Path, name: str, draw: Callable[[Axes], None]) -> list[Path]:
    apply_style()
    figure, axes = plt.subplots()
    draw(axes)
    axes.tick_params(pad=TICK_LABEL_DISTANCE_PT)
    config = {"gap_at_equator_deg": GAP_AT_EQUATOR_DEG, "inclinations_deg": INCLINATIONS_DEG}
    return [save_figure(figure, path, command=figure_command(name), config=config)]
