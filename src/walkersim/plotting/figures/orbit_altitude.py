"""Altitude of a circular orbit above the WGS84 ellipsoid against latitude (paper Fig. 5).

The orbit has a constant distance to the centre of the Earth. The Earth is flattened, so the ground lies up
to 21 km lower at the poles than at the equator, and the satellite is that much higher above it.
"""

import argparse
import math
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.angle_text import full_angle
from walkersim.constants import EARTH_GRAVITATIONAL_PARAMETER_m3_s2, EARTH_RADIUS_EQUATOR_m
from walkersim.geodesy import ecef_to_geodetic
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import apply_style, axis_label, figure_title
from walkersim.propagation import kepler_propagator, walker_delta_orbits

EPOCH = datetime(2025, 6, 1, 12, tzinfo=UTC)
SAMPLE_TIME_S = 5.0


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the options of this figure."""
    parser.add_argument("--orbit-height-km", type=float, default=1000.0, help="height above the equator")
    parser.add_argument("--inclination-deg", type=float, default=90.0, help="orbit inclination")


def altitude_over_latitude(orbit_height_km: float, inclination_deg: float) -> tuple[np.ndarray, np.ndarray]:
    """Return geodetic latitude (degrees) and altitude (km) of the northbound half of one orbit, `[time]`.

    The result is sorted from south to north.
    """
    orbit_radius_m = EARTH_RADIUS_EQUATOR_m + orbit_height_km * 1000
    period_s = 2 * math.pi * math.sqrt(orbit_radius_m**3 / EARTH_GRAVITATIONAL_PARAMETER_m3_s2)
    times_s = np.arange(0, period_s + SAMPLE_TIME_S, SAMPLE_TIME_S)

    one_satellite = walker_delta_orbits(
        orbit_height_km * 1000, inclination_deg, num_planes=1, sats_per_plane=1, phasing=0
    )
    positions_m = kepler_propagator(one_satellite, EPOCH).positions_ecef(times_s)[:, 0]
    latitude_deg, _, altitude_m = ecef_to_geodetic(positions_m)

    is_northbound = np.diff(latitude_deg, prepend=latitude_deg[0]) > 0
    south_to_north = np.argsort(latitude_deg[is_northbound])
    return latitude_deg[is_northbound][south_to_north], altitude_m[is_northbound][south_to_north] / 1000


def draw(orbit_height_km: float, inclination_deg: float) -> Figure:
    """Draw the altitude, with a dotted line at the height above the equator."""
    latitude_deg, altitude_km = altitude_over_latitude(orbit_height_km, inclination_deg)

    apply_style()
    figure, axes = plt.subplots()
    axes.plot(latitude_deg, altitude_km)
    axes.axhline(orbit_height_km, color="black", linestyle=":", linewidth=1)
    axes.set(
        xlim=(-90, 90),
        xticks=range(-90, 91, 30),
        xlabel=axis_label("geodetic latitude", "deg"),
        ylabel=axis_label("geodetic altitude", "km"),
    )
    axes.ticklabel_format(useOffset=False)
    parameters = {
        "height at equator": f"{orbit_height_km:g} km",
        "inclination": f"{full_angle(inclination_deg)}°",
    }
    axes.set_title(figure_title("altitude of a circular orbit above WGS84", parameters))
    return figure


def make(output_dir: Path, orbit_height_km: float = 1000.0, inclination_deg: float = 90.0) -> list[Path]:
    """Write `WGS84.png`."""
    options = {"orbit_height_km": orbit_height_km, "inclination_deg": inclination_deg}
    path = save_figure(
        draw(**options),
        output_dir / "WGS84.png",
        command=figure_command("orbit-altitude", **options),
        config=options | {"propagator": "kepler", "epoch": EPOCH, "sample_time_s": SAMPLE_TIME_S},
    )
    return [path]
