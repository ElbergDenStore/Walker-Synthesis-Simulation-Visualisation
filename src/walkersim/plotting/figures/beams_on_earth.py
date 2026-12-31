"""The beams of one satellite on the Earth below it: the whole footprint, and Northern Jutland (report)."""

import argparse
import math
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.figure import Figure

from walkersim.geometry.satellite_view import earth_central_angle_deg, ground_position_deg, nadir_angle_deg
from walkersim.link.beams import BeamGrid, half_power_radius, hexagonal_beams
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.regional_axes import (
    JUTLAND_LATITUDE_DEG,
    JUTLAND_LONGITUDE_DEG,
    PLATE,
    add_land,
    regional_map,
)
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import BLUE, ORANGE, apply_style, figure_title

SATELLITE_LATITUDE_DEG = 57.0
SATELLITE_LONGITUDE_DEG = 9.3
MIN_ELEVATION_DEG = 20.0
POINTS_PER_OUTLINE = 80
LAND_COLOR = "#E4E4E4"
COAST_COLOR = "#777777"
# The full map is wider than the footprint, so that it fills the figure
MARGIN_DEG = 2.0
WIDTH_PER_HEIGHT = 1.45

NOTES = (
    "Each outline is a circle in the satellite's u/v plane with the half-power radius of the array, the "
    "circle that the beam grid is built from, projected on a sphere. The "
    "satellite flies due north; on another course the pattern is turned with it. The report's image is "
    "mirrored, with u to the east."
)


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the options of both figures."""
    parser.add_argument("--orbit-height-km", type=float, default=550.0, help="height of the satellite")
    parser.add_argument(
        "--tx-gain-dbi", dest="tx_gain_dBi", type=float, default=37.0, help="gain of its antenna array"
    )


def beam_grid(orbit_height_km: float, tx_gain_dBi: float) -> BeamGrid:
    """Return the beams. The PFD target and the reuse factor have no influence on where they are."""
    return hexagonal_beams(tx_gain_dBi, orbit_height_km * 1000, MIN_ELEVATION_DEG, -115, 1)


def beam_outlines(beams: BeamGrid, orbit_height_km: float) -> np.ndarray:
    """Return the half-power outline of every beam on the ground, `[beam, point, (longitude, latitude)]`."""
    around = np.linspace(0, 2 * np.pi, POINTS_PER_OUTLINE)
    radius = half_power_radius(beams.num_elements_u)
    latitude_deg, longitude_deg = ground_position_deg(
        beams.u_center[:, None] + radius * np.cos(around),
        beams.v_center[:, None] + radius * np.sin(around),
        orbit_height_km * 1000,
        SATELLITE_LATITUDE_DEG,
        SATELLITE_LONGITUDE_DEG,
    )
    return np.stack([longitude_deg, latitude_deg], axis=-1)


def footprint_edge(orbit_height_km: float) -> tuple[np.ndarray, np.ndarray]:
    """Return latitude and longitude of the circle where the satellite is at the minimum elevation."""
    around = np.linspace(0, 2 * np.pi, 361)
    sin_nadir = math.sin(math.radians(nadir_angle_deg(orbit_height_km * 1000, MIN_ELEVATION_DEG)))
    return ground_position_deg(
        sin_nadir * np.cos(around),
        sin_nadir * np.sin(around),
        orbit_height_km * 1000,
        SATELLITE_LATITUDE_DEG,
        SATELLITE_LONGITUDE_DEG,
    )


def full_ranges_deg(orbit_height_km: float) -> tuple[tuple[float, float], tuple[float, float]]:
    """Return latitude and longitude ranges that hold the whole footprint."""
    radius_deg = float(earth_central_angle_deg(orbit_height_km * 1000, MIN_ELEVATION_DEG)) + MARGIN_DEG
    half_width_deg = WIDTH_PER_HEIGHT * radius_deg / math.cos(math.radians(SATELLITE_LATITUDE_DEG))
    return (
        (max(SATELLITE_LATITUDE_DEG - radius_deg, -85), min(SATELLITE_LATITUDE_DEG + radius_deg, 85)),
        (
            max(SATELLITE_LONGITUDE_DEG - half_width_deg, -180),
            min(SATELLITE_LONGITUDE_DEG + half_width_deg, 180),
        ),
    )


def draw(
    orbit_height_km: float,
    tx_gain_dBi: float,
    ranges_deg: tuple[tuple[float, float], tuple[float, float]],
    coastline_scale: str,
    line_width: float,
) -> Figure:
    """Draw the outlines of all beams within the map ranges (latitude, longitude)."""
    beams = beam_grid(orbit_height_km, tx_gain_dBi)

    apply_style()
    figure, axes = regional_map(*ranges_deg)
    add_land(axes, coastline_scale, LAND_COLOR, COAST_COLOR)
    outlines = LineCollection(
        beam_outlines(beams, orbit_height_km),
        transform=PLATE,
        colors=BLUE,
        linewidths=line_width,
        label="Half-Power Outline",
    )
    # drawing the collection must not change the limits of the map
    axes.add_collection(outlines, autolim=False)
    latitude_deg, longitude_deg = footprint_edge(orbit_height_km)
    axes.plot(longitude_deg, latitude_deg, "--", color=ORANGE, transform=PLATE, label="Edge of Coverage")
    axes.set_extent((*ranges_deg[1], *ranges_deg[0]), crs=PLATE)
    parameters = {
        "orbit height": f"{orbit_height_km:g} km",
        "gain": f"{tx_gain_dBi:g} dBi",
        "min. elevation": f"{MIN_ELEVATION_DEG:g}°",
    }
    axes.set_title(figure_title(f"{beams.num_beams} beams of one satellite", parameters))
    return figure


def make_full(output_dir: Path, orbit_height_km: float = 550.0, tx_gain_dBi: float = 37.0) -> list[Path]:
    """Write `fullbeams.png`."""
    figure = draw(orbit_height_km, tx_gain_dBi, full_ranges_deg(orbit_height_km), "50m", line_width=0.4)
    figure.axes[0].legend(loc="lower left", fontsize=9)
    return _save(figure, output_dir / "fullbeams.png", "beams-on-earth", orbit_height_km, tx_gain_dBi)


def make_zoom(output_dir: Path, orbit_height_km: float = 550.0, tx_gain_dBi: float = 37.0) -> list[Path]:
    """Write `zoombeams.png`."""
    ranges_deg = (JUTLAND_LATITUDE_DEG, JUTLAND_LONGITUDE_DEG)
    figure = draw(orbit_height_km, tx_gain_dBi, ranges_deg, "10m", line_width=1.2)
    return _save(figure, output_dir / "zoombeams.png", "beams-on-earth-zoom", orbit_height_km, tx_gain_dBi)


def _save(figure: Figure, path: Path, name: str, orbit_height_km: float, tx_gain_dBi: float) -> list[Path]:
    options = {"orbit_height_km": orbit_height_km, "tx_gain_dBi": tx_gain_dBi}
    config = options | {
        "min_elevation_deg": MIN_ELEVATION_DEG,
        "satellite_latitude_deg": SATELLITE_LATITUDE_DEG,
        "satellite_longitude_deg": SATELLITE_LONGITUDE_DEG,
    }
    saved = save_figure(figure, path, command=figure_command(name, **options), config=config, notes=NOTES)
    plt.close(figure)
    return [saved]
