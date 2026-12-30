"""Gain that the phased arrays of satellite and user lose by steering, against elevation (report)."""

import argparse
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.constants import STEERING_LOSS_COS_EXPONENT, EARTH_RADIUS_EQUATOR_m
from walkersim.link.geometry import nadir_angle_deg
from walkersim.link.tx_gain import steering_loss_dB
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.walker_star_analytical import TICK_LABEL_DISTANCE_PT
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import apply_style, axis_label, figure_title

LOWEST_ELEVATION_DEG = 20.0


@dataclass(frozen=True)
class SteeringLoss:
    """Loss of both arrays, `[elevation]`."""

    elevation_deg: np.ndarray
    satellite_dB: np.ndarray
    user_dB: np.ndarray


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the options of this figure."""
    parser.add_argument("--orbit-height-km", type=float, default=1000.0, help="height above the equator")


def loss_over_elevation(orbit_height_km: float) -> SteeringLoss:
    """Return the loss of a satellite array that faces straight down and a user array that faces straight up.

    The satellite steers by the nadir angle, the user by 90 degrees minus the elevation.
    """
    elevation_deg = np.linspace(LOWEST_ELEVATION_DEG, 90, 141)
    nadir_deg = nadir_angle_deg(orbit_height_km * 1000, elevation_deg, EARTH_RADIUS_EQUATOR_m)
    return SteeringLoss(elevation_deg, steering_loss_dB(nadir_deg), steering_loss_dB(90 - elevation_deg))


def draw(orbit_height_km: float) -> Figure:
    """Draw both losses and their sum."""
    loss = loss_over_elevation(orbit_height_km)

    apply_style()
    figure, axes = plt.subplots()
    axes.plot(loss.elevation_deg, loss.satellite_dB, label="Satellite")
    axes.plot(loss.elevation_deg, loss.user_dB, label="User")
    axes.plot(loss.elevation_deg, loss.satellite_dB + loss.user_dB, "--", color="black", label="Total")
    axes.set(
        xlim=(LOWEST_ELEVATION_DEG, 90),
        ylim=(0, None),
        xlabel=axis_label("elevation", "deg"),
        ylabel=axis_label("steering loss", "dB"),
    )
    axes.tick_params(pad=TICK_LABEL_DISTANCE_PT)
    axes.legend(loc="upper right")
    parameters = {
        "orbit height": f"{orbit_height_km:g} km",
        "array gain": rf"$\cos^{{{STEERING_LOSS_COS_EXPONENT:g}}}$(steering angle)",
    }
    axes.set_title(figure_title("steering loss of flat phased arrays", parameters))
    return figure


def make(output_dir: Path, orbit_height_km: float = 1000.0) -> list[Path]:
    """Write `SteeringLoss.png`."""
    path = save_figure(
        draw(orbit_height_km),
        output_dir / "SteeringLoss.png",
        command=figure_command("steering-loss", orbit_height_km=orbit_height_km),
        config={"orbit_height_km": orbit_height_km, "cos_exponent": STEERING_LOSS_COS_EXPONENT},
    )
    return [path]
