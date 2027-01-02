"""Altitude of one satellite under Kepler motion and under SGP4, over time and over latitude (report).

Both propagators get the same circular orbit. Kepler motion keeps it at the designed distance from the Earth's
centre. SGP4 takes the circular orbit as *mean* elements and adds what the flattened Earth does to it, so its
satellite flies partly above and partly below the designed orbit. MATLAB's numerical propagator, the third
curve in the report, is not part of this package.
"""

import argparse
import math
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.axes import Axes

from walkersim.angle_text import full_angle
from walkersim.constants import EARTH_GRAVITATIONAL_PARAMETER_m3_s2, EARTH_RADIUS_EQUATOR_m
from walkersim.geodesy import ecef_to_geodetic
from walkersim.plotting.figures.orbit_altitude import EPOCH, SAMPLE_TIME_S
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import apply_style, axis_label, figure_title
from walkersim.propagation import kepler_propagator, sgp4_propagator, walker_delta_orbits

NUM_ORBITS = 2


@dataclass(frozen=True)
class Flight:
    """Where one satellite is over time, `[time]`."""

    minutes: np.ndarray
    latitude_deg: np.ndarray
    altitude_km: np.ndarray
    """Height above the WGS84 ellipsoid."""
    height_error_km: np.ndarray
    """Distance from the Earth's centre, minus the designed one."""


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the options of both figures."""
    parser.add_argument(
        "--orbit-height-km", type=float, default=1000.0, help="designed height at the equator"
    )
    parser.add_argument("--inclination-deg", type=float, default=90.0, help="orbit inclination")


def fly(orbit_height_km: float, inclination_deg: float) -> tuple[Flight, Flight]:
    """Return two orbits of the same satellite, with the Kepler propagator and with SGP4."""
    orbit_radius_m = EARTH_RADIUS_EQUATOR_m + orbit_height_km * 1000
    period_s = 2 * math.pi * math.sqrt(orbit_radius_m**3 / EARTH_GRAVITATIONAL_PARAMETER_m3_s2)
    times_s = np.arange(0, NUM_ORBITS * period_s + SAMPLE_TIME_S, SAMPLE_TIME_S)
    satellite = walker_delta_orbits(
        orbit_height_km * 1000, inclination_deg, num_planes=1, sats_per_plane=1, phasing=0
    )

    flights = []
    for propagator in (kepler_propagator(satellite, EPOCH), sgp4_propagator(satellite, EPOCH)):
        positions_m = propagator.positions_ecef(times_s)[:, 0]
        latitude_deg, _, altitude_m = ecef_to_geodetic(positions_m)
        flights.append(
            Flight(
                minutes=times_s / 60,
                latitude_deg=latitude_deg,
                altitude_km=altitude_m / 1000,
                height_error_km=(np.linalg.norm(positions_m, axis=1) - orbit_radius_m) / 1000,
            )
        )
    kepler, sgp4 = flights
    return kepler, sgp4


def sgp4_height_error(sgp4: Flight) -> str:
    """Say how far SGP4 flies from the designed height, for example "-7.4 to +7.0 km, mean +1.2 km"."""
    error_km = sgp4.height_error_km
    return f"{error_km.min():+.1f} to {error_km.max():+.1f} km, mean {error_km.mean():+.1f} km"


def sgp4_label(sgp4: Flight) -> str:
    """Return the legend text of the SGP4 curve, with its height relative to the Kepler orbit."""
    return f"SGP4 (Against Kepler: {sgp4_height_error(sgp4)})"


def draw_over_time(axes: Axes, kepler: Flight, sgp4: Flight) -> None:
    """Draw both altitudes over two orbits."""
    axes.plot(kepler.minutes, kepler.altitude_km, label="Kepler")
    axes.plot(sgp4.minutes, sgp4.altitude_km, "--", label=sgp4_label(sgp4))
    axes.set(xlim=(0, kepler.minutes[-1]), xlabel=axis_label("time", "min"))


def draw_over_latitude(axes: Axes, kepler: Flight, sgp4: Flight) -> None:
    """Draw both altitudes over latitude; the way north and the way south lie almost on top of each other."""
    axes.plot(kepler.latitude_deg, kepler.altitude_km, label="Kepler")
    axes.plot(sgp4.latitude_deg, sgp4.altitude_km, "--", label=sgp4_label(sgp4))
    axes.set(xlim=(-90, 90), xticks=range(-90, 91, 30), xlabel=axis_label("geodetic latitude", "deg"))


def make_over_time(
    output_dir: Path, orbit_height_km: float = 1000.0, inclination_deg: float = 90.0
) -> list[Path]:
    """Write `altitude_time.png`."""
    path = output_dir / "altitude_time.png"
    return _make(path, "propagator-altitude-time", draw_over_time, orbit_height_km, inclination_deg)


def make_over_latitude(
    output_dir: Path, orbit_height_km: float = 1000.0, inclination_deg: float = 90.0
) -> list[Path]:
    """Write `altitude_latitude.png`."""
    path = output_dir / "altitude_latitude.png"
    return _make(path, "propagator-altitude-latitude", draw_over_latitude, orbit_height_km, inclination_deg)


def _make(
    path: Path,
    name: str,
    draw: Callable[[Axes, Flight, Flight], None],
    orbit_height_km: float,
    inclination_deg: float,
) -> list[Path]:
    kepler, sgp4 = fly(orbit_height_km, inclination_deg)

    apply_style()
    figure, axes = plt.subplots()
    draw(axes, kepler, sgp4)
    axes.set_ylabel(axis_label("geodetic altitude", "km"))
    axes.ticklabel_format(useOffset=False)
    figure.legend(loc="outside lower center", ncols=2, fontsize=10)
    parameters = {
        "height at equator": f"{orbit_height_km:g} km",
        "inclination": f"{full_angle(inclination_deg)}°",
    }
    axes.set_title(figure_title("altitude with the kepler and SGP4 propagators", parameters))
    options = {"orbit_height_km": orbit_height_km, "inclination_deg": inclination_deg}
    saved = save_figure(
        figure,
        path,
        command=figure_command(name, **options),
        config=options | {"epoch": EPOCH, "sample_time_s": SAMPLE_TIME_S, "num_orbits": NUM_ORBITS},
        notes="SGP4 takes the circular orbit as mean elements. Its distance from the Earth's centre "
        f"therefore differs from the designed one by {sgp4_height_error(sgp4)}. The report's figure also "
        "has a curve from MATLAB's numerical propagator, which is not ported (decision D5).",
    )
    return [saved]
