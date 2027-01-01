"""Whether the ground tracks of a real shell repeat, and what users under it see.

A track repeats after k days if the satellite makes a whole number of turns in them (`nearest_repeat`). A
"day" here is one turn of the Earth under the orbital plane, some minutes shorter than 24 hours for a prograde
orbit. Every number of turns per day is near some fraction, so a near repeat means nothing by itself. What
tells a held track from chance is that it comes back to the same place again and again, and then the crossings
of the equator leave gaps that never fill (`largest_gap_deg`).
"""

from dataclasses import dataclass

import numpy as np

from walkersim._core import Sgp4Cpu, Sgp4MeanElements, UtcEpoch
from walkersim.constants import EARTH_EXTRA_TURNS_PER_DAY, J2000_JULIAN_DATE, EARTH_RADIUS_EQUATOR_m
from walkersim.coverage import simulate_coverage, time_grid
from walkersim.orbit_history.daily import DailyElements, wrapped_deg
from walkersim.orbit_history.element_sets import published_mean_motion_turns_per_day
from walkersim.orbit_history.in_step import common_motion_deg
from walkersim.orbit_history.synchronising import turning_rate_deg_per_day

EARTH_TURN_deg_per_day = 360 * (1 + EARTH_EXTRA_TURNS_PER_DAY)
JULIAN_DATE_1970 = 2_440_587.5
SIDEREAL_ANGLE_AT_J2000_deg = 280.46061837
SIDEREAL_RATE_deg_per_day = 360.98564736629
"""Angle from the axis of SGP4's nodes to Greenwich (Meeus, Astronomical Algorithms, equation 12.4). The rate
is greater than that of the Earth's turn by 50 seconds of arc a year, because the axis itself moves."""


@dataclass(frozen=True)
class MeasuredRates:
    """How fast a shell really moved, averaged over the days given."""

    turning_deg_per_day: float
    """Along the orbit, from one northward crossing of the equator to the next."""
    node_deg_per_day: float

    @property
    def turns_per_day(self) -> float:
        """Turns of the satellite while the Earth turns once under its plane."""
        return self.turning_deg_per_day / (EARTH_TURN_deg_per_day - self.node_deg_per_day)


def measured_rates(daily: DailyElements) -> MeasuredRates:
    """Return the rates of satellites that are on station, from their places at midnight.

    A place at midnight does not say how many turns lie between two nights. The formula for the mean height
    does, and the places then correct it, to a few millionths over months.
    """
    num_days = daily.day[-1] - daily.day[0]
    expected = float(
        turning_rate_deg_per_day(np.nanmedian(daily.orbit_height_m), np.nanmedian(daily.inclination_deg))
    )
    common_deg = common_motion_deg(daily.argument_of_latitude_deg)
    correction = wrapped_deg(np.diff(common_deg) - expected)
    node_rate = common_motion_deg(daily.node_deg)[-1] / num_days
    return MeasuredRates(expected + float(correction.sum()) / num_days, float(node_rate))


@dataclass(frozen=True)
class Repeat:
    """After `days` turns of the Earth under the plane and `turns` of the satellite, its track is `miss_deg`
    of longitude beside where it began."""

    days: int
    turns: int
    miss_deg: float


def nearest_repeat(turns_per_day: float, longest_days: int) -> Repeat:
    """Return the cycle of up to `longest_days` days that comes closest to repeating."""
    days = np.arange(1, longest_days + 1)
    turns = np.round(days * turns_per_day)
    miss_deg = np.abs(360 * (days - turns / turns_per_day))
    best = int(miss_deg.argmin())
    return Repeat(int(days[best]), int(turns[best]), float(miss_deg[best]))


def crossing_longitudes_deg(daily: DailyElements, satellite: int) -> np.ndarray:
    """Return the longitudes at which one satellite (an index) crossed the equator northward, -180 to 180.

    Calculated within each day from its orbit at midnight; days on which it is not known are left out.
    """
    height_m = daily.orbit_height_m[:, satellite]
    inclination_deg = daily.inclination_deg[:, satellite]
    rate = turning_rate_deg_per_day(height_m, inclination_deg)
    to_next_deg = (-daily.argument_of_latitude_deg[:, satellite]) % 360
    longitudes = []
    for turn in range(int(np.nanmax(rate) / 360) + 1):
        elapsed_days = (to_next_deg + 360 * turn) / rate
        since_J2000 = daily.day + JULIAN_DATE_1970 - J2000_JULIAN_DATE + elapsed_days
        greenwich_deg = SIDEREAL_ANGLE_AT_J2000_deg + SIDEREAL_RATE_deg_per_day * since_J2000
        # The plane turns a little between midnight and the crossing: at most 0.3 degrees per turn.
        plane_turn_deg = elapsed_days * np.nanmedian(wrapped_deg(np.diff(daily.node_deg[:, satellite])))
        longitude = wrapped_deg(daily.node_deg[:, satellite] + plane_turn_deg - greenwich_deg)
        longitudes.append(longitude[elapsed_days < 1])
    return np.concatenate(longitudes)


def largest_gap_deg(longitudes_deg: np.ndarray) -> float:
    """Return the widest stretch of the equator without a crossing.

    For a track that repeats after N turns it stays at 360 / N however long one waits. For one that does not
    repeat it goes to zero.
    """
    in_order = np.sort(np.asarray(longitudes_deg) % 360)
    return float(np.diff(in_order, append=in_order[0] + 360).max())


@dataclass(frozen=True)
class SatellitesSeen:
    """Satellites in view of places on a grid, `[day, latitude, longitude]`, over each day alone."""

    mean: np.ndarray
    fewest: np.ndarray


def satellites_seen(
    daily: DailyElements,
    latitudes_deg: np.ndarray,
    longitudes_deg: np.ndarray,
    min_elevation_deg: float,
    sample_time_s: float,
) -> SatellitesSeen:
    """Return what users see of real satellites: SGP4 from each midnight to the next, started anew every day.

    Only satellites whose orbit is not NaN count. Orbits are taken as round, as the designs of this package
    are.
    """
    latitude, longitude = (grid.ravel() for grid in np.meshgrid(latitudes_deg, longitudes_deg, indexing="ij"))
    seconds = time_grid(86400 - sample_time_s, sample_time_s)
    mean, fewest = [], []
    for day in range(len(daily.day)):
        coverage = simulate_coverage(
            _propagator(daily, day), latitude, longitude, seconds, min_elevation_deg, num_threads=2
        )
        mean.append(coverage.mean_visible_satellites)
        fewest.append(coverage.min_visible_satellites)
    shape = (len(daily.day), len(latitudes_deg), len(longitudes_deg))
    return SatellitesSeen(np.reshape(mean, shape), np.reshape(fewest, shape))


def _propagator(daily: DailyElements, day: int) -> Sgp4Cpu:
    """Return SGP4 for the satellites known on one day, starting at its midnight."""
    rows = np.column_stack(
        [
            daily.orbit_height_m[day],
            daily.inclination_deg[day],
            daily.node_deg[day],
            daily.argument_of_latitude_deg[day],
        ]
    )
    elements = [
        Sgp4MeanElements(
            mean_motion_rad_s=2
            * np.pi
            / 86400
            * float(
                published_mean_motion_turns_per_day(EARTH_RADIUS_EQUATOR_m + height_m, 0, inclination_deg)
            ),
            eccentricity=0.0,
            inclination_rad=np.radians(inclination_deg),
            ascending_node_rad=np.radians(node_deg),
            argument_of_perigee_rad=np.radians(argument_deg),
            mean_anomaly_rad=0.0,
        )
        for height_m, inclination_deg, node_deg, argument_deg in rows[np.isfinite(rows).all(axis=1)]
    ]
    return Sgp4Cpu(elements, UtcEpoch(float(daily.day[day]) + JULIAN_DATE_1970, 0.0))
