"""Finds the satellites whose ground track repeats and is held, among all payloads, without a list of names.

**The rule.** A track counts as held if, over all the time that the satellite was seen (150 days at least),

- it stayed within a band of `WIDEST_BAND_deg` of longitude and within a quarter of the distance to the next
  pass of the same track, and
- a satellite with any odd number of turns per day would do so by chance in less than 1 % of cases
  (`track_hold.HeldCycle.chance`).

**Left alone or not.** A dead satellite can keep its track too, if nothing much disturbs its orbit. So each
one is called *flown* if the catalogue says that it works, or if its orbit made a step in the year that only
an engine makes; otherwise it is *left alone*. The limits for a step (`LEAST_STEP_BY_ENGINE_m`) are above what
95 % of the satellites that the catalogue calls dead make on each kind of orbit (but for the few inclined ones
of 24 hours, where a third of those dead today were still flown in the year). Small pushes stay below them,
but show in another way: a satellite that stands still over the equator anywhere but at the two longitudes
where the Earth's shape lets it (`RESTING_LONGITUDES_deg`) is being held there.

The kind of orbit (`orbit_kind`) is given by its numbers alone.
"""

from dataclasses import dataclass

import numpy as np

from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.payloads import Payload
from walkersim.orbit_history.track_hold import (
    HeldCycle,
    TrackHistory,
    best_held_cycle,
    largest_rise_m,
    largest_step_m,
    longitude_of_apogee_deg,
    track_history,
)

LEAST_SETS = 30
LEAST_DAYS = 150
WIDEST_BAND_deg = 10.0
MOST_CHANCE = 0.01

GEOSTATIONARY = "over the equator, 24 hours"
INCLINED_24_HOURS = "inclined, 24 hours"
LONG_ELLIPSE = "long ellipse"
MEDIUM = "medium height, round"
SUN_SYNCHRONOUS = "low, Sun-synchronous"
LOW = "low, other"

LEAST_STEP_BY_ENGINE_m = {
    GEOSTATIONARY: 5000.0,
    INCLINED_24_HOURS: 5000.0,
    LONG_ELLIPSE: 1000.0,
    MEDIUM: 1000.0,
    SUN_SYNCHRONOUS: 100.0,
    LOW: 100.0,
}
LOWERED_BY_DRAG = (LONG_ELLIPSE, SUN_SYNCHRONOUS, LOW)
"""Here only a step upwards counts. Ellipses are among them because many dip into the air at every perigee."""
RESTING_LONGITUDES_deg = (75.1, 254.7)
"""The Earth's equator is not quite round. It pulls satellites of 24 hours slowly towards these longitudes."""
NEAR_REST_deg = 3.0
NARROW_BAND_deg = 1.0
HIGHEST_NATURAL_INCLINATION_deg = 15.5
"""Sun and Moon tilt the orbit of a geostationary satellite that is no longer corrected up to 15 degrees and
back. What is steeper was launched so."""
LEAST_LONG_ECCENTRICITY = 0.05
LEAST_LOW_TURNS_PER_DAY = 11
SUN_RATE_deg_per_day = 360 / 365.2422
SUN_RATE_WINDOW_deg_per_day = 0.02
"""Within this a plane keeps its angle to the Sun to 7 degrees a year, half an hour of local time."""


@dataclass(frozen=True)
class TrackedSatellite:
    """One payload through the year: its middle orbit, and the track it keeps best."""

    number: int
    payload: Payload
    kind: str
    days_seen: float
    turns_per_day: float
    semi_major_axis_m: float
    eccentricity: float
    inclination_deg: float
    largest_step_m: float
    largest_rise_m: float
    longitude_of_apogee_deg: float
    """Where the highest point of the orbit is, the middle of the year. Means something for ellipses only."""
    cycle: HeldCycle
    history: TrackHistory

    @property
    def is_held(self) -> bool:
        """Return whether the track counts as held, by the rule above."""
        quarter_deg = self.cycle.distance_between_tracks_deg / 4
        return self.cycle.band_deg <= min(WIDEST_BAND_deg, quarter_deg) and self.cycle.chance < MOST_CHANCE

    @property
    def is_flown(self) -> bool:
        """Return whether somebody flew it during the year, by the rule above."""
        step_m = self.largest_rise_m if self.kind in LOWERED_BY_DRAG else self.largest_step_m
        made_a_step = step_m > LEAST_STEP_BY_ENGINE_m[self.kind]
        return self.payload.is_working or made_a_step or self._stands_where_nothing_holds_it

    @property
    def _stands_where_nothing_holds_it(self) -> bool:
        if self.kind not in (GEOSTATIONARY, INCLINED_24_HOURS) or self.cycle.band_deg > NARROW_BAND_deg:
            return False
        away_deg = [
            abs((self.cycle.longitude_deg - rest + 180) % 360 - 180) for rest in RESTING_LONGITUDES_deg
        ]
        return min(away_deg) > NEAR_REST_deg


def orbit_kind(
    turns_per_day: float, eccentricity: float, inclination_deg: float, node_rate_deg_per_day: float
) -> str:
    """Return the kind of an orbit."""
    if abs(turns_per_day - 1) < 0.1:
        is_round_and_flat = (
            eccentricity < LEAST_LONG_ECCENTRICITY and inclination_deg < HIGHEST_NATURAL_INCLINATION_deg
        )
        return GEOSTATIONARY if is_round_and_flat else INCLINED_24_HOURS
    if eccentricity >= LEAST_LONG_ECCENTRICITY:
        return LONG_ELLIPSE
    if turns_per_day < LEAST_LOW_TURNS_PER_DAY:
        return MEDIUM
    keeps_to_the_sun = abs(node_rate_deg_per_day - SUN_RATE_deg_per_day) < SUN_RATE_WINDOW_deg_per_day
    return SUN_SYNCHRONOUS if keeps_to_the_sun else LOW


def track_satellites(sets: ElementSets, payloads: dict[int, Payload]) -> list[TrackedSatellite]:
    """Return every payload that was seen long enough to tell. `sets` must be `in_order`."""
    numbers, first = np.unique(sets.satellite, return_index=True)
    last = np.append(first[1:], len(sets))
    return [
        _track(sets.select(np.arange(start, end)), payloads[int(number)])
        for number, start, end in zip(numbers, first, last, strict=True)
        if end - start >= LEAST_SETS and sets.day[end - 1] - sets.day[start] >= LEAST_DAYS
    ]


def _track(sets: ElementSets, payload: Payload) -> TrackedSatellite:
    history = track_history(sets)
    eccentricity, inclination_deg, node_rate = (
        float(np.median(values))
        for values in (sets.eccentricity, sets.inclination_deg, sets.node_rate_deg_per_day())
    )
    return TrackedSatellite(
        number=int(sets.satellite[0]),
        payload=payload,
        kind=orbit_kind(history.turns_per_day, eccentricity, inclination_deg, node_rate),
        days_seen=float(np.ptp(sets.day)),
        turns_per_day=history.turns_per_day,
        semi_major_axis_m=float(np.median(sets.semi_major_axis_m())),
        eccentricity=eccentricity,
        inclination_deg=inclination_deg,
        largest_step_m=largest_step_m(sets),
        largest_rise_m=largest_rise_m(sets),
        longitude_of_apogee_deg=middle_longitude_deg(longitude_of_apogee_deg(sets)),
        cycle=best_held_cycle(history),
        history=history,
    )


def middle_longitude_deg(longitude_deg: np.ndarray) -> float:
    """Return the middle of some longitudes, 0 to 360, also where they lie on both sides of 0."""
    direction = np.exp(1j * np.radians(longitude_deg)).mean()
    around_deg = np.degrees(np.angle(np.exp(1j * np.radians(longitude_deg)) / direction))
    return float((np.degrees(np.angle(direction)) + np.median(around_deg)) % 360)
