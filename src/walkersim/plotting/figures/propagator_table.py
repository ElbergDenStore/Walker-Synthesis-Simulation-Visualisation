"""How circular a circular Walker Delta stays under Kepler motion and under SGP4 (report tab:propagator).

Three measures of the geodetic altitude over one orbit, each the largest over all satellites:

- ascending against descending: the difference between the northward and the southward equator crossing
- north against south: the difference between the northernmost and the southernmost point
- equator spread: how much the northward crossings differ from satellite to satellite

On a circular orbit all three are zero, because the ellipsoid is symmetric. What is left under Kepler motion
comes from the time step (plot_delta_altitude_spread.m).
"""

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from walkersim.constants import EARTH_GRAVITATIONAL_PARAMETER_m3_s2, EARTH_RADIUS_EQUATOR_m
from walkersim.coverage import time_grid
from walkersim.geodesy import ecef_to_geodetic
from walkersim.plotting.figures.orbit_altitude import EPOCH
from walkersim.plotting.figures.output import figure_command, write_table
from walkersim.propagation import kepler_propagator, sgp4_propagator, walker_delta_orbits

ORBIT_HEIGHT_KM = 1000
INCLINATION_DEG = 75
NUM_PLANES = 4
SATS_PER_PLANE = 14
PHASING = 2
SAMPLE_TIME_S = 30.0

NOTES = (
    "The report also has a row for MATLAB's numerical propagator. It is not ported (decision D5), so its row "
    f"is left out. The Kepler row is what the {SAMPLE_TIME_S:g} s time step leaves: the altitude at the "
    "equator is interpolated between two steps, and the northernmost step is not exactly the northernmost "
    "point."
)


@dataclass(frozen=True)
class Asymmetry:
    """The three measures of the table, in metres."""

    ascending_descending_m: float
    north_south_m: float
    equator_spread_m: float


def altitude_asymmetry(latitude_deg: np.ndarray, altitude_m: np.ndarray) -> Asymmetry:
    """Return the measures from the tracks of all satellites, both `[time, satellite]`."""
    ascending_m, descending_m = [], []
    for latitude, altitude in zip(latitude_deg.T, altitude_m.T, strict=True):
        northward, southward = equator_altitudes(latitude, altitude)
        ascending_m.append(northward.mean())
        descending_m.append(southward.mean())

    satellites = np.arange(latitude_deg.shape[1])
    north_m = altitude_m[latitude_deg.argmax(axis=0), satellites]
    south_m = altitude_m[latitude_deg.argmin(axis=0), satellites]
    return Asymmetry(
        ascending_descending_m=float(np.abs(np.subtract(ascending_m, descending_m)).max()),
        north_south_m=float(np.abs(north_m - south_m).max()),
        equator_spread_m=float(np.ptp(ascending_m)),
    )


def equator_altitudes(latitude_deg: np.ndarray, altitude_m: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return the altitudes of one satellite where it crosses the equator northward, and southward.

    The altitude is interpolated in latitude between the time steps before and after the crossing.
    """
    before = np.flatnonzero((latitude_deg[:-1] < 0) != (latitude_deg[1:] < 0))
    after = before + 1
    share = latitude_deg[before] / (latitude_deg[before] - latitude_deg[after])
    crossing_m = altitude_m[before] + share * (altitude_m[after] - altitude_m[before])
    is_northward = latitude_deg[after] > latitude_deg[before]
    return crossing_m[is_northward], crossing_m[~is_northward]


def asymmetries(earth_frame: str = "equator_of_date") -> dict[str, Asymmetry]:
    """Fly the constellation of the report for one orbit with each propagator and measure it.

    The report's orbits were given in the axes of the year 2000, `iau_2006`.
    """
    orbits = walker_delta_orbits(ORBIT_HEIGHT_KM * 1000, INCLINATION_DEG, NUM_PLANES, SATS_PER_PLANE, PHASING)
    orbit_radius_m = EARTH_RADIUS_EQUATOR_m + ORBIT_HEIGHT_KM * 1000
    period_s = 2 * math.pi * math.sqrt(orbit_radius_m**3 / EARTH_GRAVITATIONAL_PARAMETER_m3_s2)
    times_s = time_grid(period_s + SAMPLE_TIME_S, SAMPLE_TIME_S, include_stop_time=True)

    measured = {}
    propagators = {
        "Kepler": kepler_propagator(orbits, EPOCH, earth_frame),
        "SGP4": sgp4_propagator(orbits, EPOCH, earth_frame),
    }
    for name, propagator in propagators.items():
        latitude_deg, _, altitude_m = ecef_to_geodetic(propagator.positions_ecef(times_s))
        measured[name] = altitude_asymmetry(latitude_deg, altitude_m)
    return measured


def table_rows(measured: dict[str, Asymmetry]) -> str:
    """Return one line per propagator."""
    lines = []
    for name, asymmetry in measured.items():
        values = (asymmetry.ascending_descending_m, asymmetry.north_south_m, asymmetry.equator_spread_m)
        cells = [f"{value:,.2f}".replace(",", "{,}") for value in values]
        lines.append(f"        {name} & {' & '.join(cells)} \\\\")
    return "\n".join(lines)


def make(output_dir: Path) -> list[Path]:
    """Write `table-propagators.tex`."""
    path = write_table(
        output_dir / "table-propagators.tex",
        TABLE.replace("ROWS", table_rows(asymmetries())),
        command=figure_command("table-propagators"),
        notes=NOTES,
    )
    return [path]


TABLE = r"""
\begin{table}[H]
    \centering
    \caption{Maximum geometric asymmetries for a 1000\,km, 75$^\circ$, 56/4/2 Walker-Delta constellation under
    two propagators.}
    \label{tab:propagator}
    \begin{tabular}{l r r r}
        \toprule
        \textbf{Propagator} & \textbf{Asc.--Desc.\ (m)} & \textbf{N--S (m)} & \textbf{Eq.\ spread (m)} \\
        \midrule
ROWS
        \bottomrule
    \end{tabular}

    \smallskip
    {\small MATLAB's numerical propagator is not part of this package.}
\end{table}
"""
