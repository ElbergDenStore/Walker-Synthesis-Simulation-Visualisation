"""Element sets of shells that never flew, to see whether the measures give back what was put in.

The satellites are flown with SGP4 in the `sgp4` package, which is code from outside this repository. Its
averaged elements over time, with the turning of the plane and with air drag, become the element sets. So the
formulas of `orbit_history` are not tested against themselves.
"""

from collections.abc import Sequence

import numpy as np
from sgp4.api import WGS72, Satrec
from walkersim._core import CircularOrbit

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.orbit_history.element_sets import (
    ElementSets,
    day_number,
    published_mean_motion_turns_per_day,
)
from walkersim.orbit_history.payloads import Payload
from walkersim.orbit_history.repeating_tracks import RepeatingOrbit

FIRST_DAY = day_number("2024-05-01")
DAYS_1949_TO_1970 = 7306
"""SGP4 counts days from 1949-12-31."""
SGP4_RADIUS_m = 6_378_135.0
DAILY_CYCLE = RepeatingOrbit(14, 1, 142.0)
BEHIND_days = np.array([0.0, 0.3, 0.55, 0.6, 0.8])


def fly(
    orbits: Sequence[CircularOrbit],
    num_days: int,
    drag_terms: float | np.ndarray = 0.0,
    push_up_after_m: float = np.inf,
    sets_per_day: int = 1,
    seed: int = 1,
) -> ElementSets:
    """Return element sets at random times of each day, from one day before the first midnight to one after.

    `drag_terms` is SGP4's B*, for all or per satellite. Once a satellite has lost `push_up_after_m`, an
    engine lifts it back to the height where it began.
    """
    random = np.random.default_rng(seed)
    drag_terms = np.broadcast_to(drag_terms, len(orbits))
    rows = []
    for number, (orbit, drag_term) in enumerate(zip(orbits, drag_terms, strict=True)):
        hours = random.uniform(0, 1 / sets_per_day, (num_days + 2) * sets_per_day)
        times = FIRST_DAY - 1 + np.arange(len(hours)) / sets_per_day + hours
        state = [
            orbit.inclination_rad,
            orbit.ascending_node_rad,
            0.0,
            orbit.argument_of_latitude_rad,
        ]
        record = _start(number, FIRST_DAY, orbit.radius_m, state, drag_term)
        start_day = float(FIRST_DAY)
        for time in times:
            record.sgp4_tsince((time - start_day) * 1440)
            radius_m = record.am * SGP4_RADIUS_m
            state = [record.im, record.Om, record.om, record.mm]
            if orbit.radius_m - radius_m > push_up_after_m:
                radius_m, start_day = orbit.radius_m, time
                record = _start(number, time, radius_m, state, drag_term)
            rows.append([number, time, _published(radius_m, state[0]), 1e-5, *np.degrees(state) % 360])
    columns = np.array(rows).T
    return ElementSets(columns[0].astype(int), *columns[1:]).in_order()


def _start(number: int, day: float, radius_m: float, state: Sequence[float], drag_term: float) -> Satrec:
    """Return SGP4's record of a satellite, whose state is inclination, node, perigee and mean anomaly."""
    inclination, node, perigee, mean_anomaly = state
    record = Satrec()
    record.sgp4init(
        WGS72,
        "i",
        number,
        day + DAYS_1949_TO_1970,
        drag_term,
        0.0,
        0.0,
        1e-5,
        perigee,
        inclination,
        mean_anomaly,
        _published(radius_m, inclination) * 2 * np.pi / 1440,
        node,
    )
    return record


def _published(radius_m: float, inclination_rad: float) -> float:
    return float(published_mean_motion_turns_per_day(radius_m, 1e-5, np.degrees(inclination_rad)))


def height_m(orbit: CircularOrbit) -> float:
    return orbit.radius_m - EARTH_RADIUS_EQUATOR_m


def on_one_track(beside_deg: float = 0.0, higher_m: float = 0.0) -> ElementSets:
    """Five satellites in five planes, each `BEHIND_days` after the first on its track, or each further east
    than the one before. One set each."""
    nodes_rad = 1.0 + 2 * np.pi * BEHIND_days + np.radians(beside_deg) * np.arange(5)
    places_rad = 0.5 - 2 * np.pi * 14 * BEHIND_days
    radius_m = EARTH_RADIUS_EQUATOR_m + DAILY_CYCLE.orbit_height_m + higher_m
    sets = fly(
        [CircularOrbit(radius_m, np.radians(142), *each) for each in zip(nodes_rad, places_rad, strict=True)],
        0,
    )
    return sets.select(np.append(np.diff(sets.satellite) != 0, True))


def five_payloads(name: str = "GROUP") -> dict[int, Payload]:
    return {k: Payload(f"{name}-{k}", "NOBODY", "+", "2026-01-01") for k in range(5)}
