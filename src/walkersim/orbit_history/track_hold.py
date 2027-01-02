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

**Chance.** Every number of turns is near some N / D. `HeldCycle.chance` is the probability that a satellite
whose turns per day are any number at all, and never change, would seem to hold *some* track of up to
`Limits.longest_cycle_days` as well as this one does (`chance_of_any_cycle`). Trying many cycles makes that
several times larger than for the one cycle that was found.
"""

from dataclasses import dataclass, replace
from functools import cache
from math import gcd

import numpy as np
from numpy.typing import ArrayLike

from walkersim.constants import J2000_JULIAN_DATE
from walkersim.orbit_history.daily import wrapped_deg
from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.ground_tracks import (
    JULIAN_DATE_1970,
    SIDEREAL_ANGLE_AT_J2000_deg,
    SIDEREAL_RATE_deg_per_day,
)

NO_NODE_BELOW_deg = 1.0
"""Over the equator an orbital plane has no node to speak of: a hundredth of a degree moves it by tens."""
SETS_BEFORE_AND_AFTER = 5
PERCENT_IN_BAND = (2, 98)
"""The sets that lie furthest west and east are left out of the band: some are wrong."""


@dataclass(frozen=True)
class Limits:
    """What a track must keep to be called held. `held_limits.csv` shows what each limit decides."""

    widest_band_deg: float = 10.0
    share_of_pass: float = 0.25
    """The band may be at most this part of the distance to the next pass of the same track."""
    longest_cycle_days: int = 30
    """Longer cycles are so many that some of them fits every satellite."""
    most_chance: float = 0.01

    def band_deg(self, turns: ArrayLike) -> np.ndarray:
        """Return how wide the band may be for a cycle of so many turns."""
        return np.minimum(self.widest_band_deg, 360 / np.asarray(turns) * self.share_of_pass)

    def allow(self, cycle: "HeldCycle") -> bool:
        """Return whether the cycle counts as held."""
        return bool(cycle.band_deg <= self.band_deg(cycle.turns)) and cycle.chance < self.most_chance


LIMITS = Limits()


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
    """How likely some cycle is held this well by chance. As only bands that are narrow
    enough are counted, it cannot exceed about 0.029 for a satellite seen for 337 days with `LIMITS`, and more
    for a shorter time: a value near that means "as bad as can be"."""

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


def best_held_cycle(history: TrackHistory, limits: Limits = LIMITS) -> HeldCycle:
    """Return the cycle, of those not longer than the limit, whose being held is least likely to be chance."""
    turns_per_day = history.turns_per_day
    days_seen = float(np.ptp(history.earth_turned_deg) / 360)
    best: HeldCycle | None = None
    smallest_chance = np.inf
    for days in range(1, limits.longest_cycle_days + 1):
        turns = max(1, round(turns_per_day * days))
        if gcd(turns, days) > 1:
            continue
        longitude_deg = history.longitude_deg(turns, days)
        low_deg, high_deg = np.percentile(longitude_deg, PERCENT_IN_BAND)
        band_deg = float(high_deg - low_deg)
        chance = 2 * reach_of_band(band_deg, turns_per_day, days_seen) * cycles_per_turn(days)
        if chance < smallest_chance:
            smallest_chance = chance
            best = HeldCycle(turns, days, float(np.median(longitude_deg)), band_deg, 1.0)
    return replace(best, chance=chance_of_any_cycle(smallest_chance, turns_per_day, days_seen, limits))


def reach_of_band(band_deg: ArrayLike, turns_per_day: ArrayLike, days_seen: float) -> np.ndarray:
    """Return how far from a cycle's the turns per day may be if the track is to stay within a band."""
    low, high = PERCENT_IN_BAND
    days_in_band = days_seen * (high - low) / 100
    return np.asarray(band_deg) / 360 / days_in_band * np.asarray(turns_per_day)


def chance_of_any_cycle(
    smallest_chance: float, turns_per_day: float, days_seen: float, limits: Limits = LIMITS
) -> float:
    """Return how likely it is that, of all cycles, some one is held as well as the best one was.

    `smallest_chance` is that of the best cycle alone, as if no other had been tried. With any other cycle of
    up to D days the same is reached by a satellite whose turns per day are within smallest_chance / (2 x
    number of such cycles) of N / D, and whose band is not too wide. The answer is the share of all turns per
    day, from half a turn below to half a turn above, that lies within reach of at least one cycle.
    """
    turns, days = _cycles_around(round(turns_per_day), limits.longest_cycle_days)
    fraction = turns / days
    reach = np.minimum(
        smallest_chance / 2 / np.array([cycles_per_turn(int(number)) for number in days]),
        reach_of_band(limits.band_deg(turns), fraction, days_seen),
    )
    order = np.argsort(fraction - reach)
    start, end = (fraction - reach)[order], (fraction + reach)[order]
    covered_before = np.concatenate([[-np.inf], np.maximum.accumulate(end)[:-1]])
    return float(np.clip(end - np.maximum(start, covered_before), 0, None).sum())


@cache
def _cycles_around(whole_turns: int, longest_days: int) -> tuple[np.ndarray, np.ndarray]:
    """Return turns and days of every cycle from half a turn a day below a whole number to half above."""
    found = [
        (turns, days)
        for days in range(1, longest_days + 1)
        for turns in range(1, (whole_turns + 1) * days)
        if gcd(turns, days) == 1 and abs(turns / days - whole_turns) <= 0.5
    ]
    return tuple(np.array(found).T)


def largest_step_m(sets: ElementSets) -> float:
    """Return the largest change of the semi-major axis between the five sets before a moment and the five
    after it, beyond the usual change over that time: what an engine does, and the Moon does more slowly."""
    step_m = _steps_m(sets)
    return float(np.abs(step_m - np.median(step_m)).max()) if len(step_m) else float("nan")


def num_steps(sets: ElementSets, least_step_m: float) -> int:
    """Return how many separate times the semi-major axis made a step of at least this size."""
    step_m = _steps_m(sets)
    is_large = np.abs(step_m - np.median(step_m)) > least_step_m if len(step_m) else np.array([], dtype=bool)
    return int(np.diff(is_large.astype(int), prepend=0).clip(0).sum())


def largest_rise_m(sets: ElementSets) -> float:
    """Return the largest growth of the semi-major axis in the same sense. Air drag can only lower an orbit,
    by sudden large steps in a storm, so in low orbits a rise shows an engine where a step does not. The usual
    change is not taken off here."""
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
