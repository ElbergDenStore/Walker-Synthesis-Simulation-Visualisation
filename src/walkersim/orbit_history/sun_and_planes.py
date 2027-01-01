"""Orbits whose planes are held in step: with the Sun, and with planes of another inclination.

**With the Sun.** A plane that turns eastward as the Sun seems to, by 0.9856 degrees a day, passes every place
at the same local time the year round. That takes a pair of height and inclination. `local_time_h` is the local
mean solar time at which the satellite crosses the equator northward, and it is *kept* if it moved by less than
`KEPT_WITHIN_min` from the first to the last ten sets of the eleven months.

**With each other.** The groups of today's satellites of one name that share a height and an inclination
(`shells.find_shells`) are compared in pairs: how fast do the planes of one turn against those of the other?
That is calculated from J2, which was right to 0.009 degrees a day where it could be measured
(docs/real_constellations.md, section 7). Orbits in step with the Sun are left out: their planes turn alike
because all follow the Sun.
"""

from collections.abc import Sequence
from itertools import combinations
from pathlib import Path

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import node_drift_deg_per_day
from walkersim.orbit_history.csv_table import Row, write_rows
from walkersim.orbit_history.daily import wrapped_deg
from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.held_tables import system_name
from walkersim.orbit_history.held_tracks import (
    SUN_SYNCHRONOUS,
    SUN_RATE_deg_per_day,
    SUN_RATE_WINDOW_deg_per_day,
    TrackedSatellite,
)
from walkersim.orbit_history.payloads import Payload
from walkersim.orbit_history.shells import Shell, find_shells
from walkersim.orbit_history.synchronising import turning_rate_deg_per_day
from walkersim.orbit_history.track_hold import TrackHistory

KEPT_WITHIN_min = 2.0
"""The kind of orbit alone allows half an hour in a year."""
NUM_SETS_AT_ENDS = 10
LEAST_SATS_IN_SHELL = 8
LEAST_SHARE_IN_SHELL = 0.01
"""Of all satellites of the name, whichever of the two is more. Smaller groups are mostly on their way."""
LEAST_LOW_TURNS_deg_per_day = 360 * 11
ALIKE_WITHIN_deg_per_day = 0.003
"""About a degree in a year."""
LEAST_INCLINATION_APART_deg = 0.1


def write_sun_and_planes(
    satellites: Sequence[TrackedSatellite], today: ElementSets, payloads: dict[int, Payload], output: Path
) -> list[Path]:
    """Write `sun_synchronous.csv` and `planes_in_step.csv` into a folder."""
    with_the_sun = [one for one in satellites if one.kind == SUN_SYNCHRONOUS]
    return [
        write_rows(
            output / "sun_synchronous.csv",
            [sun_row(one) for one in with_the_sun],
            "One payload whose plane turns with the Sun, May 2024 to March 2025.",
        ),
        write_rows(
            output / "planes_in_step.csv",
            plane_pair_rows(today, payloads),
            "Two groups of today's satellites of one name, of different inclination: how fast the planes of the "
            "second turn against those of the first, from J2.",
        ),
    ]


def sun_row(one: TrackedSatellite) -> Row:
    """Return the height, the inclination and the local time of one satellite."""
    local_time_h = local_time_of_node_h(one.history)
    first, last = (
        _middle_time_h(part) for part in (local_time_h[:NUM_SETS_AT_ENDS], local_time_h[-NUM_SETS_AT_ENDS:])
    )
    moved_min = 60 * ((last - first + 12) % 24 - 12)
    return {
        "name": one.payload.name,
        "flown": one.is_flown,
        "orbit_height_km": round((one.semi_major_axis_m - EARTH_RADIUS_EQUATOR_m) / 1000, 1),
        "inclination_deg": round(one.inclination_deg, 2),
        "local_time_h": round(last, 2),
        "moved_min": round(moved_min, 1),
        "days_seen": round(one.days_seen),
        "kept": abs(moved_min) < KEPT_WITHIN_min,
        "track_held": one.is_held,
    }


def local_time_of_node_h(history: TrackHistory) -> np.ndarray:
    """Return the local mean solar time below the northward crossing of the equator, `[set]`, 0 to 24.

    `earth_turned_deg` is how far Greenwich is east of the node. So the place below the node is that far west
    of Greenwich, and its clock is behind by an hour for every 15 degrees.
    """
    universal_time_h = 24 * (history.day % 1)
    return (universal_time_h - history.earth_turned_deg / 15) % 24


def _middle_time_h(times_h: np.ndarray) -> float:
    return float((times_h[0] + np.median((times_h - times_h[0] + 12) % 24 - 12)) % 24)


def plane_pair_rows(today: ElementSets, payloads: dict[int, Payload]) -> list[Row]:
    """Return a row per pair of low shells of one name whose inclinations differ."""
    names = np.array(
        [system_name(payloads[int(n)].name) if int(n) in payloads else "" for n in today.satellite]
    )
    is_low = today.argument_rate_deg_per_day() > LEAST_LOW_TURNS_deg_per_day
    rows = []
    for name in sorted(set(names[is_low]) - {""}):
        members = today.select(is_low & (names == name))
        if name.startswith("OBJECT") or len(members) < 2 * LEAST_SATS_IN_SHELL:
            continue  # objects without a name do not belong together
        least_sats = max(LEAST_SATS_IN_SHELL, int(LEAST_SHARE_IN_SHELL * len(members)))
        shells = find_shells(members.orbit_height_m(), members.inclination_deg, least_sats)
        rows += [
            _pair_row(name, first, second)
            for first, second in combinations(shells, 2)
            if abs(first.inclination_deg - second.inclination_deg) >= LEAST_INCLINATION_APART_deg
            and not (_follows_the_sun(first) and _follows_the_sun(second))
        ]
    return rows


def _pair_row(name: str, first: Shell, second: Shell) -> Row:
    drift = _node_rate(second) - _node_rate(first)
    first_turns, second_turns = (
        float(turning_rate_deg_per_day(one.orbit_height_m, one.inclination_deg)) for one in (first, second)
    )
    return {
        "name": name,
        "first": first.name,
        "num_first": first.num_sats,
        "second": second.name,
        "num_second": second.num_sats,
        "planes_drift_deg_per_day": round(drift, 4),
        "satellites_run_ahead_deg_per_day": round(float(wrapped_deg(second_turns - first_turns)), 1),
        "planes_alike": abs(drift) < ALIKE_WITHIN_deg_per_day,
    }


def _node_rate(shell: Shell) -> float:
    axis_m = EARTH_RADIUS_EQUATOR_m + shell.orbit_height_m
    return float(node_drift_deg_per_day(axis_m, 0, shell.inclination_deg))


def _follows_the_sun(shell: Shell) -> bool:
    return abs(_node_rate(shell) - SUN_RATE_deg_per_day) < SUN_RATE_WINDOW_deg_per_day
