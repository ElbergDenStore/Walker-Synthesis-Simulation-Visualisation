"""Satellites in view and population against latitude, for three global constellations (paper Fig. 11).

The satellites in view are simulated when the figure is made. The population per latitude is stored
(data/population_by_latitude.csv in this folder), because the raster behind it is too large to keep here.
"""

import argparse
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from walkersim.coverage import simulate_coverage, time_grid
from walkersim.plotting.figures.designs import WalkerDesign
from walkersim.plotting.figures.global_constellations import (
    HEIGHTS_KM,
    MIN_ELEVATION_DEG,
    MIN_LATITUDE_DEG,
    GlobalConstellations,
    global_constellations,
)
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import BLUE, GREEN, ORANGE, apply_style, axis_label, figure_title
from walkersim.propagation import CircularOrbit, kepler_propagator, walker_delta_orbits, walker_star_orbits
from walkersim.synthesis.analytical import WalkerStarDesign

STORED_POPULATION = Path(__file__).parent / "data" / "population_by_latitude.csv"

EPOCH = datetime(2025, 6, 1, 12, tzinfo=UTC)
DURATION_H = 12
SAMPLE_TIME_S = 60
LATITUDE_STEP_DEG = 0.25
LONGITUDES_DEG = (-135.0, -45.0, 45.0, 135.0)

SMOOTHING_BANDS = 11
POPULATION_COLOR = "#C7C7C7"
LATITUDE_TICKS_DEG = (-90, -60, -30, 0, 30, 60, 90)
TICK_LABEL_DISTANCE_PT = 7  # keeps the labels of the two axes apart in the corner


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the option of this figure."""
    parser.add_argument(
        "--orbit-height-km", type=int, choices=HEIGHTS_KM, default=1000, help="orbit height to compare at"
    )


@dataclass(frozen=True)
class VisibilityByLatitude:
    """Mean number of satellites in view over time and longitude, all arrays `[latitude]`."""

    latitude_deg: np.ndarray
    star: np.ndarray
    delta: np.ndarray
    composite: np.ndarray


def visibility_by_latitude(designs: GlobalConstellations) -> VisibilityByLatitude:
    """Simulate the constellations over users from pole to pole."""
    num_bands = round(180 / LATITUDE_STEP_DEG)
    latitude_deg = np.linspace(-90, 90, num_bands + 1)

    def mean_in_view(design: WalkerDesign | WalkerStarDesign) -> np.ndarray:
        return _mean_satellites_in_view(_orbits(design), latitude_deg)

    return VisibilityByLatitude(
        latitude_deg=latitude_deg,
        star=mean_in_view(designs.star),
        delta=mean_in_view(designs.delta),
        composite=mean_in_view(designs.low_latitude_delta) + mean_in_view(designs.high_latitude_delta),
    )


def average_hemispheres(values: np.ndarray) -> np.ndarray:
    """Average each latitude with its mirror image in the other hemisphere.

    The constellations are symmetric about the equator, so a difference is only noise of the finite run.
    """
    return (values + values[::-1]) / 2


def population_density() -> np.ndarray:
    """Return people per area for each latitude band, smoothed, with a maximum of 1, `[latitude]`.

    A band covers an area proportional to the cosine of its latitude; the limit of 0.01 avoids the division
    by zero at the poles, where nobody lives.
    """
    latitude_deg, people = np.loadtxt(STORED_POPULATION, delimiter=",", skiprows=4, unpack=True)
    density = smooth(people, SMOOTHING_BANDS) / np.maximum(np.cos(np.radians(latitude_deg)), 0.01)
    return density / density.max()


def smooth(values: np.ndarray, window: int) -> np.ndarray:
    """Return a moving average with Gaussian weights, like MATLAB's `smoothdata(..., "gaussian", window)`.

    The standard deviation is a fifth of the window. At the ends only the values inside the array count.
    """
    offsets = np.arange(window) - (window - 1) / 2
    weights = np.exp(-0.5 * (offsets / (window / 5)) ** 2)
    weight_inside = np.convolve(np.ones_like(values), weights, mode="same")
    return np.convolve(values, weights, mode="same") / weight_inside


def draw(orbit_height_km: float, designs: GlobalConstellations, visibility: VisibilityByLatitude) -> Figure:
    """Draw the three curves over the population, on a latitude axis where equal widths are equal areas."""
    curves = {
        f"Walker Star ({designs.star.total_sats} Satellites)": (visibility.star, BLUE),
        f"Walker Delta ({designs.delta.total_sats})": (visibility.delta, ORANGE),
        f"Walker Delta Composite ({designs.composite_total_sats})": (visibility.composite, GREEN),
    }
    top = 1.18 * max(average_hemispheres(values).max() for values, _ in curves.values())
    sine_latitude = np.sin(np.radians(visibility.latitude_deg))

    apply_style()
    figure, axes = plt.subplots()
    axes.fill_between(
        sine_latitude,
        0.7 * top * population_density(),
        color=POPULATION_COLOR,
        alpha=0.55,
        linewidth=0,
        label="Population Density (Normalised)",
    )
    for label, (values, color) in curves.items():
        axes.plot(sine_latitude, average_hemispheres(values), color=color, label=label)

    _show_latitudes(axes)
    axes.set(ylim=(0, top), ylabel=axis_label("mean satellites in view", None))
    axes.legend(loc="upper left", bbox_to_anchor=(0.08, 1))  # clear of the curves near the pole
    parameters = {
        "orbit height": f"{orbit_height_km:g} km",
        "min. elevation": f"{MIN_ELEVATION_DEG:g}°",
        "duration": f"{DURATION_H} h",
    }
    axes.set_title(figure_title("satellites in view and population by latitude", parameters))
    return figure


def make(output_dir: Path, orbit_height_km: int = 1000) -> list[Path]:
    """Write `Coverage_vs_Population_<height>km.png`."""
    designs = global_constellations(orbit_height_km)
    path = save_figure(
        draw(orbit_height_km, designs, visibility_by_latitude(designs)),
        output_dir / f"Coverage_vs_Population_{orbit_height_km}km.png",
        command=figure_command("coverage-vs-population", orbit_height_km=orbit_height_km),
        config={
            "orbit_height_km": orbit_height_km,
            "min_elevation_deg": MIN_ELEVATION_DEG,
            "epoch": EPOCH,
            "duration_h": DURATION_H,
            "sample_time_s": SAMPLE_TIME_S,
            "latitude_step_deg": LATITUDE_STEP_DEG,
            "longitudes_deg": LONGITUDES_DEG,
            "propagator": "kepler",
            "constellations": {
                name: _design_settings(design)
                for name, design in (
                    ("star", designs.star),
                    ("delta", designs.delta),
                    ("composite_low_latitude", designs.low_latitude_delta),
                    ("composite_high_latitude", designs.high_latitude_delta),
                )
            },
        },
        notes=(
            "Computed now: the satellites in view and the Walker Star design. Stored MATLAB results: the "
            "Walker Delta designs (global_constellations.csv) and the population per latitude, summed from "
            "WorldPop 2020 (population_by_latitude.csv)."
        ),
    )
    return [path]


def _orbits(design: WalkerDesign | WalkerStarDesign) -> list[CircularOrbit]:
    """Return the orbits of a constellation. The planes of a Star are placed to cover from the equator up."""
    if isinstance(design, WalkerStarDesign):
        return walker_star_orbits(
            design.orbit_height_m,
            design.inclination_deg,
            design.num_planes,
            design.sats_per_plane,
            MIN_ELEVATION_DEG,
            MIN_LATITUDE_DEG,
        )
    return walker_delta_orbits(
        design.orbit_height_km * 1000,
        design.inclination_deg,
        design.num_planes,
        design.sats_per_plane,
        int(design.phasing),
    )


def _mean_satellites_in_view(orbits: list[CircularOrbit], latitude_deg: np.ndarray) -> np.ndarray:
    """Return the mean over time and over the longitudes, `[latitude]`."""
    user_latitude_deg, user_longitude_deg = np.meshgrid(latitude_deg, LONGITUDES_DEG)
    coverage = simulate_coverage(
        kepler_propagator(orbits, EPOCH),
        user_latitude_deg.ravel(),
        user_longitude_deg.ravel(),
        time_grid(DURATION_H * 3600, SAMPLE_TIME_S),
        MIN_ELEVATION_DEG,
    )
    return coverage.mean_visible_satellites.reshape(user_latitude_deg.shape).mean(axis=0)


def _show_latitudes(axes: Axes) -> None:
    """Label an axis that holds the sine of the latitude with the latitudes themselves."""
    axes.set_xlim(-1, 1)
    axes.set_xticks(np.sin(np.radians(LATITUDE_TICKS_DEG)), [f"{tick}" for tick in LATITUDE_TICKS_DEG])
    axes.set_xlabel(axis_label("latitude", "deg"))
    axes.tick_params(pad=TICK_LABEL_DISTANCE_PT)


def _design_settings(design: WalkerDesign | WalkerStarDesign) -> dict[str, float]:
    names = ("num_planes", "sats_per_plane", "total_sats", "inclination_deg", "phasing")
    return {name: getattr(design, name) for name in names}
