"""Gain of the satellite's array around one beam, with the nearest beams on the same channel (report).

The element count is that of the array the simulator designs for a satellite at 1000 km and 12 GHz.
"""

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.config import load_preset
from walkersim.link.beams import half_power_radius
from walkersim.link.setup import link_setup
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import GREEN, ORANGE, apply_style, axis_label, figure_title
from walkersim.reference.beam_gain import array_factor

LARGEST_ANGLE_DEG = 10.0
LOWEST_GAIN_dB = -45.0


@dataclass(frozen=True)
class ArrayPattern:
    """The pattern along one row of the array, and where the nearest co-channel beams lie in it."""

    angle_deg: np.ndarray
    relative_gain_dB: np.ndarray
    neighbour_reuse_1_deg: float
    neighbour_reuse_3_deg: float


def designed_elements_per_side() -> int:
    """Return the number of elements along each side of the array in the preset default_walker_delta."""
    config = load_preset("default_walker_delta")
    setup = link_setup(config.link, config.constellation.orbit_height_m, config.min_elevation_deg)
    return setup.beam_grid.num_elements_u


def relative_gain_dB(num_elements: int, angle_deg: np.ndarray) -> np.ndarray:
    """Return the gain at this angle from the beam's centre, relative to the centre: 20 log10 |AF|."""
    amplitude = np.abs(array_factor(num_elements, np.sin(np.radians(angle_deg))))
    return 20 * np.log10(np.maximum(amplitude, 1e-12))


def pattern(num_elements: int) -> ArrayPattern:
    """Return the pattern of a beam that points straight down.

    The beams form hexagons whose outer radius r is the half-power radius. The nearest beam is sqrt(3) r away.
    With three channels the nearest one on the same channel is 3 r away.
    """
    angle_deg = np.linspace(-LARGEST_ANGLE_DEG, LARGEST_ANGLE_DEG, 2001)
    radius = half_power_radius(num_elements)
    return ArrayPattern(
        angle_deg=angle_deg,
        relative_gain_dB=relative_gain_dB(num_elements, angle_deg),
        neighbour_reuse_1_deg=math.degrees(math.asin(math.sqrt(3) * radius)),
        neighbour_reuse_3_deg=math.degrees(math.asin(3 * radius)),
    )


def draw(num_elements: int) -> Figure:
    """Draw the pattern, the half-power level and the centres of the neighbouring beams."""
    beam = pattern(num_elements)

    apply_style()
    figure, axes = plt.subplots()
    axes.plot(beam.angle_deg, beam.relative_gain_dB)
    axes.axhline(-3, color="gray", linestyle="--", linewidth=1.5, label="Half Power (-3 dB)")
    neighbours = (
        (beam.neighbour_reuse_1_deg, ORANGE, "-.", "Nearest Co-Channel Beam, Reuse 1"),
        (beam.neighbour_reuse_3_deg, GREEN, ":", "Nearest Co-Channel Beam, Reuse 3"),
    )
    for angle_deg, color, line_style, label in neighbours:
        axes.axvline(-angle_deg, color=color, linestyle=line_style)
        axes.axvline(angle_deg, color=color, linestyle=line_style, label=label)
    axes.set(
        xlim=(-LARGEST_ANGLE_DEG, LARGEST_ANGLE_DEG),
        ylim=(LOWEST_GAIN_dB, 5),
        xlabel=axis_label("angle from beam centre", "deg"),
        ylabel=axis_label("relative gain", "dB"),
    )
    figure.legend(loc="outside lower center", ncols=2, columnspacing=1.0, fontsize=9)
    parameters = {"array": f"{num_elements} × {num_elements} elements", "spacing": "half a wavelength"}
    axes.set_title(figure_title("array pattern of a beam pointing straight down", parameters))
    return figure


def make(output_dir: Path) -> list[Path]:
    """Write `array_pattern.png`."""
    num_elements = designed_elements_per_side()
    path = save_figure(
        draw(num_elements),
        output_dir / "array_pattern.png",
        command=figure_command("array-pattern"),
        config={"preset": "default_walker_delta", "elements_per_side": num_elements},
        notes="The pattern is a cut along one side of the square array. The element gain is left out.",
    )
    return [path]
