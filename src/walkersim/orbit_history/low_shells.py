"""Low shells of today whose planes turn alike.

`planes_in_step.csv`: the shells of one name (`shells.find_shells`) in pairs: how fast the planes of one turn
against those of the other. That is calculated from J2, which was right to 0.009 degrees a day between
inclinations ten degrees apart, where it could be measured (docs/real_constellations.md, section 7). Between
nearly equal inclinations most of that error cancels. Pairs in which both planes follow the Sun are left out:
they turn alike because of the Sun.

`planes_by_height.csv`: the planes of OneWeb, each at a height of its own, with the inclination that J2 asks
for if all are to turn like the middle one.
"""

from collections.abc import Iterator, Sequence
from itertools import combinations
from pathlib import Path

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import node_drift_deg_per_day
from walkersim.orbit_history.csv_table import Row, write_rows
from walkersim.orbit_history.daily import wrapped_deg
from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.ground_tracks import SIDEREAL_RATE_deg_per_day
from walkersim.orbit_history.held_tables import system_name
from walkersim.orbit_history.held_tracks import (
    LEAST_LOW_TURNS_PER_DAY,
    LOW,
    SUN_RATE_deg_per_day,
    SUN_RATE_WINDOW_deg_per_day,
    TrackedSatellite,
    middle_longitude_deg,
)
from walkersim.orbit_history.payloads import Payload
from walkersim.orbit_history.shells import HEIGHT_WINDOW_m, INCLINATION_WINDOW_deg, Shell, find_shells
from walkersim.orbit_history.synchronising import turning_rate_deg_per_day
from walkersim.orbit_history.systems import turns_per_day

LEAST_SATS_IN_SHELL = 5
LEAST_SHARE_IN_SHELL = 0.01
"""Of all satellites of the name, whichever of the two is more. Smaller groups are mostly on their way."""
ALIKE_WITHIN_deg_per_day = 0.003
"""About a degree in a year."""
NAME_WITH_PLANES_AT_HEIGHTS = "ONEWEB"
LEAST_SATS_IN_PLANE = 15
MOST_SPREAD_IN_PLANE_m = 2000.0


def write_low_shells(
    satellites: Sequence[TrackedSatellite], today: ElementSets, payloads: dict[int, Payload], output: Path
) -> list[Path]:
    """Write both tables into a folder."""
    shells = [(name, shell) for name, shell, _ in named_shells(today, payloads)]
    return [
        write_rows(
            output / "planes_in_step.csv",
            plane_pair_rows(shells),
            "Two low shells of one name today: how fast the planes of the second turn against those of the "
            "first, and how far its satellites run ahead along the orbit, from J2.",
        ),
        write_rows(
            output / "planes_by_height.csv",
            [*_planes_in_year(satellites), *_planes_today(today, payloads)],
            "The planes of OneWeb at one height, in the year and today: how fast they turn, and the "
            "inclination that J2 asks for at that height if they are to turn like the middle plane.",
        ),
    ]


def named_shells(
    today: ElementSets,
    payloads: dict[int, Payload],
    least_sats: int = LEAST_SATS_IN_SHELL,
    least_share: float = LEAST_SHARE_IN_SHELL,
) -> Iterator[tuple[str, Shell, ElementSets]]:
    """Yield every low shell of satellites with a common name, and its members.

    A shell has at least `least_sats` satellites and at least `least_share` of all that have the name. Names
    that satellites have in common without belonging together, "OBJECT" and "COSMOS", are left out.
    """
    names = np.array(
        [system_name(payloads[int(n)].name) if int(n) in payloads else "" for n in today.satellite]
    )
    is_low = turns_per_day(today) > LEAST_LOW_TURNS_PER_DAY
    for name in sorted(set(names[is_low]) - {""}):
        if name.startswith(("OBJECT", "COSMOS")):
            continue
        members = today.select(is_low & (names == name))
        least_here = max(least_sats, int(least_share * len(members)))
        height_m = members.orbit_height_m()
        for shell in find_shells(height_m, members.inclination_deg, least_here):
            is_in = (np.abs(height_m - shell.orbit_height_m) <= HEIGHT_WINDOW_m) & (
                np.abs(members.inclination_deg - shell.inclination_deg) <= INCLINATION_WINDOW_deg
            )
            yield name, shell, members.select(is_in)


def plane_pair_rows(shells: Sequence[tuple[str, Shell]]) -> list[Row]:
    """Return a row per pair of shells of one name, without the pairs that both follow the Sun."""
    return [
        _pair_row(name, first, second)
        for (name, first), (other_name, second) in combinations(shells, 2)
        if name == other_name and not (_follows_the_sun(first) and _follows_the_sun(second))
    ]


def _pair_row(name: str, first: Shell, second: Shell) -> Row:
    drift_deg_per_day = _node_rate_deg_per_day(second) - _node_rate_deg_per_day(first)
    first_turns, second_turns = (
        float(turning_rate_deg_per_day(one.orbit_height_m, one.inclination_deg)) for one in (first, second)
    )
    return {
        "name": name,
        "first": first.name,
        "num_first": first.num_sats,
        "second": second.name,
        "num_second": second.num_sats,
        "height_apart_km": round(abs(second.orbit_height_m - first.orbit_height_m) / 1000, 1),
        "inclination_apart_deg": round(abs(second.inclination_deg - first.inclination_deg), 3),
        "planes_drift_deg_per_day": round(drift_deg_per_day, 4),
        "satellites_run_ahead_deg_per_day": round(float(wrapped_deg(second_turns - first_turns)), 1),
        "planes_alike": abs(drift_deg_per_day) < ALIKE_WITHIN_deg_per_day,
    }


def _node_rate_deg_per_day(shell: Shell) -> float:
    axis_m = EARTH_RADIUS_EQUATOR_m + shell.orbit_height_m
    return float(node_drift_deg_per_day(axis_m, 0, shell.inclination_deg))


def _follows_the_sun(shell: Shell) -> bool:
    return abs(_node_rate_deg_per_day(shell) - SUN_RATE_deg_per_day) < SUN_RATE_WINDOW_deg_per_day


def _planes_in_year(satellites: Sequence[TrackedSatellite]) -> list[Row]:
    """Return the planes with the node rate that was measured, from the first set of each satellite to its
    last."""
    members = [
        one
        for one in satellites
        if one.kind == LOW
        and system_name(one.payload.name) == NAME_WITH_PLANES_AT_HEIGHTS
        and one.axis_spread_m < MOST_SPREAD_IN_PLANE_m
    ]
    node_rate = [
        SIDEREAL_RATE_deg_per_day - np.ptp(one.history.earth_turned_deg) / np.ptp(one.history.day)
        for one in members
    ]
    return plane_rows(
        "year",
        np.array([one.semi_major_axis_m - EARTH_RADIUS_EQUATOR_m for one in members]),
        np.array([one.inclination_deg for one in members]),
        np.array(node_rate),
    )


def _planes_today(today: ElementSets, payloads: dict[int, Payload]) -> list[Row]:
    is_it = [
        int(n) in payloads and system_name(payloads[int(n)].name) == NAME_WITH_PLANES_AT_HEIGHTS
        for n in today.satellite
    ]
    members = today.select(np.array(is_it))
    elapsed_days = float(np.median(members.day)) - members.day
    node_deg = (members.node_deg + members.node_rate_deg_per_day() * elapsed_days) % 360
    return plane_rows("today", members.orbit_height_m(), members.inclination_deg, None, node_deg)


def plane_rows(
    period: str,
    orbit_height_m: np.ndarray,
    inclination_deg: np.ndarray,
    measured_deg_per_day: np.ndarray | None = None,
    node_deg: np.ndarray | None = None,
) -> list[Row]:
    """Return a row per height, the lowest first. The arrays have a value per satellite.

    The inclination asked for follows from the rate of J2, cos(i) / a^3.5, which must be the same for all. It
    is counted from the middle height, whose own inclination is taken as right.
    """
    shells = sorted(
        find_shells(orbit_height_m, inclination_deg, LEAST_SATS_IN_PLANE), key=lambda one: one.orbit_height_m
    )
    if not shells:
        return []
    middle = shells[len(shells) // 2]
    middle_axis_m = EARTH_RADIUS_EQUATOR_m + middle.orbit_height_m
    turning_deg_per_day = [
        float(turning_rate_deg_per_day(one.orbit_height_m, one.inclination_deg)) for one in shells
    ]
    members = [
        (np.abs(orbit_height_m - one.orbit_height_m) <= HEIGHT_WINDOW_m)
        & (np.abs(inclination_deg - one.inclination_deg) <= INCLINATION_WINDOW_deg)
        for one in shells
    ]
    nodes_deg = None if node_deg is None else [middle_longitude_deg(node_deg[is_in]) for is_in in members]
    rows = []
    for index, shell in enumerate(shells):
        axis_m = EARTH_RADIUS_EQUATOR_m + shell.orbit_height_m
        cosine = np.cos(np.radians(middle.inclination_deg)) * (axis_m / middle_axis_m) ** 3.5
        rows.append(
            {
                "period": period,
                "orbit_height_km": round(shell.orbit_height_m / 1000, 2),
                "num_sats": shell.num_sats,
                "inclination_deg": round(shell.inclination_deg, 4),
                "inclination_asked_deg": round(float(np.degrees(np.arccos(cosine))), 4),
                "node_rate_J2_deg_per_day": round(_node_rate_deg_per_day(shell), 5),
                "node_rate_measured_deg_per_day": ""
                if measured_deg_per_day is None
                else round(float(np.median(measured_deg_per_day[members[index]])), 5),
                "satellites_run_ahead_of_plane_below_deg_per_day": round(
                    turning_deg_per_day[index] - turning_deg_per_day[max(index - 1, 0)], 2
                ),
            }
            | _beside_in_space(index, shells, nodes_deg, turning_deg_per_day)
        )
    return rows


def _beside_in_space(
    index: int,
    shells: Sequence[Shell],
    nodes_deg: Sequence[float] | None,
    turning_deg_per_day: Sequence[float],
) -> Row:
    """Return the node of a plane, and what separates it from the next plane east around the equator."""
    if nodes_deg is None:
        return dict.fromkeys(_BESIDE_COLUMNS, "")
    east_deg = (np.array(nodes_deg) - nodes_deg[index]) % 360
    east_deg[index] = 360
    other = int(east_deg.argmin())
    values = (
        round(nodes_deg[index], 2),
        round(float(east_deg[other]), 2),
        round((shells[index].orbit_height_m - shells[other].orbit_height_m) / 1000, 1),
        round(turning_deg_per_day[index] - turning_deg_per_day[other], 2),
    )
    return dict(zip(_BESIDE_COLUMNS, values, strict=True))


_BESIDE_COLUMNS = (
    "node_deg",
    "next_plane_east_deg",
    "above_next_plane_east_km",
    "satellites_run_ahead_of_next_plane_east_deg_per_day",
)
