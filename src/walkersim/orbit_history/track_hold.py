"""Whether a satellite's ground track repeats, and whether it stayed where it was for months.

Two angles say where a satellite is over the Earth: how far it has gone around its orbit since the equator
(`turned`), and how far the Earth has turned under its orbital plane (`earth_turned`). Followed over months,
without taking off whole turns, their quotient is the number of turns per day, where a "day" is one turn of
the Earth under the plane.

A track that closes after N turns in D days has

    longitude of the track = turned D / N - earth_turned          (everything repeats every 360 / N degrees)

and this angle stands still if the satellite keeps exactly N turns in D days, and drifts if it does not. So
one number per element set shows at once whether the track repeats and whether it is held. On a round orbit it
is the longitude at which the satellite crosses the equator northward; on an ellipse it is that plus a
constant, as long as the perigee stays (`longitude_of_apogee_deg` says where the satellite really hangs).

**Chance.** Every number of turns is near some N / D. `chance` is the probability that a satellite with any
odd number of turns would seem to hold some track of up to D days as well as this one does.
"""

from dataclasses import dataclass
from functools import cache
from math import gcd

import numpy as np

from walkersim.constants import J2000_JULIAN_DATE
from walkersim.orbit_history.daily import wrapped_deg
from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.ground_tracks import (
    JULIAN_DATE_1970,
    SIDEREAL_ANGLE_AT_J2000_deg,
    SIDEREAL_RATE_deg_per_day,
)

LONGEST_CYCLE_DAYS = 30
"""Cycles of more days cannot be told from chance: there are too many of them."""
NO_NODE_BELOW_deg = 1.0
"""Over the equator an orbital plane has no node to speak of: a hundredth of a degree moves it by tens."""
SETS_BEFORE_AND_AFTER = 5


@dataclass(frozen=True)
class TrackHistory:
    """The two angles of one satellite at each of its element sets, `[set]`, whole turns included."""

    day: np.ndarray
    turned_deg: np.ndarray
    earth_turned_deg: np.ndarray

    @property
    def turns_per_day(self) -> float:
        """Turns of the satellite while the Earth turns once under its plane, averaged over all sets."""
        return float(np.ptp(self.turned_deg) / np.ptp(self.earth_turned_deg))

    def longitude_deg(self, turns: int, days: int) -> np.ndarray:
        """Return the longitude of the track at each set, for a cycle of so many turns and days.

        It is not cut at 180 degrees, so that a drift over several tracks shows as what it is.
        """
        longitude_deg = self.turned_deg * days / turns - self.earth_turned_deg
        whole = np.floor(np.median(longitude_deg) * turns / 360) * 360 / turns
        return longitude_deg - whole


@dataclass(frozen=True)
class HeldCycle:
    """The cycle that a satellite seems to keep best: after `days` days and `turns` turns its track closes."""

    turns: int
    days: int
    longitude_deg: float
    """Where the track lay, the middle of all sets: 0 to 360 / `turns`."""
    band_deg: float
    """Width of the band of longitudes that it stayed in for 96 % of the sets."""
    chance: float

    @property
    def distance_between_tracks_deg(self) -> float:
        """Return how far apart in longitude neighbouring passes of the track cross the equator."""
        return 360 / self.turns


def sidereal_angle_deg(day: np.ndarray) -> np.ndarray:
    """Return how far the Earth has turned, from the axis of the element sets' nodes to Greenwich, whole
    turns included. `day` counts from 1970-01-01."""
    since_J2000 = day + JULIAN_DATE_1970 - J2000_JULIAN_DATE
    return SIDEREAL_ANGLE_AT_J2000_deg + SIDEREAL_RATE_deg_per_day * since_J2000


def track_history(sets: ElementSets) -> TrackHistory:
    """Follow one satellite through its element sets, which must be `in_order`.

    From each set to the next the angles grow by what the rates of both sets say, corrected by less than half
    a turn to what the later set gives.
    """
    node_deg, node_rate = sets.node_deg, sets.node_rate_deg_per_day()
    place_deg, place_rate = sets.argument_of_latitude_deg(), sets.argument_rate_deg_per_day()
    if np.median(sets.inclination_deg) < NO_NODE_BELOW_deg:
        # Count the place from a fixed direction instead of from the node, and leave the node where it is.
        place_deg, place_rate = place_deg + node_deg, place_rate + node_rate
        node_deg = node_rate = np.zeros(len(sets))
    return TrackHistory(
        sets.day,
        _followed_deg(sets.day, place_deg, place_rate),
        sidereal_angle_deg(sets.day) - _followed_deg(sets.day, node_deg, node_rate),
    )


def _followed_deg(day: np.ndarray, angle_deg: np.ndarray, rate_deg_per_day: np.ndarray) -> np.ndarray:
    expected = (rate_deg_per_day[1:] + rate_deg_per_day[:-1]) / 2 * np.diff(day)
    steps = expected + wrapped_deg(np.diff(angle_deg) - expected)
    return angle_deg[0] + np.concatenate([[0], np.cumsum(steps)])


@cache
def cycles_per_turn(longest_days: int) -> int:
    """Return how many different fractions N / D with D up to `longest_days` lie between two whole numbers."""
    return sum(gcd(turns, days) == 1 for days in range(1, longest_days + 1) for turns in range(1, days + 1))


def best_held_cycle(history: TrackHistory) -> HeldCycle:
    """Return the cycle of up to `LONGEST_CYCLE_DAYS` whose being held is least likely to be chance."""
    turns_per_day = history.turns_per_day
    days_seen = np.ptp(history.earth_turned_deg) / 360
    found = []
    for days in range(1, LONGEST_CYCLE_DAYS + 1):
        turns = max(1, round(turns_per_day * days))
        if gcd(turns, days) > 1:
            continue
        longitude_deg = history.longitude_deg(turns, days)
        low_deg, high_deg = np.percentile(longitude_deg, (2, 98))
        band_deg = float(high_deg - low_deg)
        # A satellite stays within the band if its turns per day are this close to the cycle's, on either side
        reach = band_deg / 360 / days_seen * turns_per_day
        chance = min(1.0, 2 * reach * cycles_per_turn(days))
        found.append(HeldCycle(turns, days, float(np.median(longitude_deg)), band_deg, chance))
    return min(found, key=lambda cycle: cycle.chance)


def largest_step_m(sets: ElementSets) -> float:
    """Return the largest change of the semi-major axis between the five sets before a moment and the five
    after it, beyond the usual change over that time: what an engine does, and the Moon does more slowly."""
    step_m = _steps_m(sets)
    return float(np.abs(step_m - np.median(step_m)).max()) if len(step_m) else float("nan")


def largest_rise_m(sets: ElementSets) -> float:
    """Return the largest growth of the semi-major axis in the same sense. Air drag can only lower an orbit,
    by sudden large steps in a storm, so in low orbits a rise shows an engine where a step does not."""
    step_m = _steps_m(sets)
    return float(step_m.max()) if len(step_m) else float("nan")


def _steps_m(sets: ElementSets) -> np.ndarray:
    axis_m = sets.semi_major_axis_m()
    if len(axis_m) < 3 * SETS_BEFORE_AND_AFTER:
        return np.array([])
    windows = np.lib.stride_tricks.sliding_window_view(axis_m, SETS_BEFORE_AND_AFTER)
    middle_m = np.median(windows, axis=1)
    return middle_m[SETS_BEFORE_AND_AFTER:] - middle_m[:-SETS_BEFORE_AND_AFTER]


def longitude_of_apogee_deg(sets: ElementSets) -> np.ndarray:
    """Return the longitude below the highest point of each orbit when the satellite is there, `[set]`, 0 to
    360.

    That is for its next passage after the moment of each set. A satellite that goes around twice a day has
    another apogee 180 degrees away.
    """
    days_to_apogee = ((180 - sets.mean_anomaly_deg) % 360) / (360 * sets.mean_motion_turns_per_day)
    place = np.radians(sets.argument_of_perigee_deg + 180)
    east_of_node_deg = np.degrees(
        np.arctan2(np.cos(np.radians(sets.inclination_deg)) * np.sin(place), np.cos(place))
    )
    node_deg = sets.node_deg + sets.node_rate_deg_per_day() * days_to_apogee
    return (node_deg + east_of_node_deg - sidereal_angle_deg(sets.day + days_to_apogee)) % 360
