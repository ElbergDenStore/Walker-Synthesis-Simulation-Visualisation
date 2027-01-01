"""Low shells of today: whose planes turn alike, and which latitudes a shell of low inclination serves.

`planes_in_step.csv`: the shells of one name (`shells.find_shells`) in pairs: how fast the planes of one turn
against those of the other. That is calculated from J2, which was right to 0.009 degrees a day between
inclinations ten degrees apart, where it could be measured (docs/real_constellations.md, section 7). Between
nearly equal inclinations most of that error cancels. Pairs in which both planes follow the Sun are left out:
they turn alike because of the Sun.

`planes_by_height.csv`: the planes of OneWeb, each at a height of its own, with the inclination that J2 asks
for if all are to turn like the middle one.

`low_bands.csv`: every shell below 50 degrees of inclination, and whether it serves all longitudes alike.
`large_shells.csv`: the cycle nearest to the turns per day of each large shell.
"""

from collections.abc import Iterator, Sequence
from itertools import combinations
from pathlib import Path

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import node_drift_deg_per_day
from walkersim.geometry.satellite_view import highest_served_latitude_deg
from walkersim.orbit_history.csv_table import Row, write_rows
from walkersim.orbit_history.daily import DailyElements, latest_elements, wrapped_deg
from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.ground_tracks import SIDEREAL_RATE_deg_per_day, nearest_repeat, satellites_seen
from walkersim.orbit_history.held_tables import smallest_arc_deg, system_name
from walkersim.orbit_history.held_tracks import (
    LOW,
    SUN_RATE_deg_per_day,
    SUN_RATE_WINDOW_deg_per_day,
    TrackedSatellite,
)
from walkersim.orbit_history.payloads import Payload
from walkersim.orbit_history.service import SEEN_FROM_deg, unevenness
from walkersim.orbit_history.shells import HEIGHT_WINDOW_m, INCLINATION_WINDOW_deg, Shell, find_shells
from walkersim.orbit_history.synchronising import turning_rate_deg_per_day
from walkersim.orbit_history.systems import turns_per_day
from walkersim.orbit_history.track_hold import LIMITS, sidereal_angle_deg

LEAST_SATS_IN_SHELL = 5
LEAST_SHARE_IN_SHELL = 0.01
"""Of all satellites of the name, whichever of the two is more. Smaller groups are mostly on their way."""
LEAST_LOW_TURNS_PER_DAY = 11
ALIKE_WITHIN_deg_per_day = 0.003
"""About a degree in a year."""
NAME_WITH_PLANES_AT_HEIGHTS = "ONEWEB"
LEAST_SATS_IN_PLANE = 15
MOST_SPREAD_IN_PLANE_m = 2000.0
HIGHEST_INCLINATION_OF_BAND_deg = 50.0
SERVED_FROM_deg = 20.0
DAYS_SEEN = 14
SAMPLE_TIME_s = 120.0
LONGITUDES_deg = np.arange(-180, 180, 10.0)
LEAST_SATS_IN_LARGE_SHELL = 100


def write_low_shells(
    satellites: Sequence[TrackedSatellite], today: ElementSets, payloads: dict[int, Payload], output: Path
) -> list[Path]:
    """Write the four tables into a folder."""
    shells = list(named_shells(today, payloads))
    return [
        write_rows(
            output / "planes_in_step.csv",
            plane_pair_rows([(name, shell) for name, shell, _ in shells]),
            "Two low shells of one name today: how fast the planes of the second turn against those of the "
            "first, and how far its satellites run ahead along the orbit, from J2.",
        ),
        write_rows(
            output / "planes_by_height.csv",
            [*_planes_in_year(satellites), *_planes_today(today, payloads)],
            "The planes of OneWeb at one height, in the year and today: how fast they turn, and the "
            "inclination that J2 asks for at that height if they are to turn like the middle plane.",
        ),
        write_rows(
            output / "low_bands.csv",
            [
                _band_row(name, shell, members)
                for name, shell, members in shells
                if min(shell.inclination_deg, 180 - shell.inclination_deg) < HIGHEST_INCLINATION_OF_BAND_deg
            ],
            f"A low shell of today below 50 degrees of inclination: mean satellites at 10 degrees or higher "
            f"over {DAYS_SEEN} days, at the longitude that sees fewest and the one that sees most.",
        ),
        write_rows(
            output / "large_shells.csv",
            [_cycle_row(*each) for each in shells if each[1].num_sats >= LEAST_SATS_IN_LARGE_SHELL],
            "A low shell of 100 satellites or more today, and the cycle of up to 30 days nearest to its turns "
            "per day. One element set each: nothing here says that a track is held.",
        ),
    ]


def named_shells(
    today: ElementSets, payloads: dict[int, Payload]
) -> Iterator[tuple[str, Shell, ElementSets]]:
    """Yield every low shell of satellites with a common name, and its members."""
    names = np.array(
        [system_name(payloads[int(n)].name) if int(n) in payloads else "" for n in today.satellite]
    )
    is_low = turns_per_day(today) > LEAST_LOW_TURNS_PER_DAY
    for name in sorted(set(names[is_low]) - {""}):
        if name.startswith(("OBJECT", "COSMOS")):
            continue  # names given to satellites that do not belong together
        members = today.select(is_low & (names == name))
        least_sats = max(LEAST_SATS_IN_SHELL, int(LEAST_SHARE_IN_SHELL * len(members)))
        height_m = members.orbit_height_m()
        for shell in find_shells(height_m, members.inclination_deg, least_sats):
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
    return plane_rows("today", members.orbit_height_m(), members.inclination_deg, None)


def plane_rows(
    period: str,
    orbit_height_m: np.ndarray,
    inclination_deg: np.ndarray,
    measured_deg_per_day: np.ndarray | None,
) -> list[Row]:
    """Return a row per height, the lowest first. Several planes at one height are one row.

    The inclination asked for follows from the rate of J2, cos(i) / a^3.5: it must be that of the middle plane.
    """
    shells = sorted(
        find_shells(orbit_height_m, inclination_deg, LEAST_SATS_IN_PLANE), key=lambda one: one.orbit_height_m
    )
    if not shells:
        return []
    middle = shells[len(shells) // 2]
    middle_axis_m = EARTH_RADIUS_EQUATOR_m + middle.orbit_height_m
    rows = []
    for index, shell in enumerate(shells):
        axis_m = EARTH_RADIUS_EQUATOR_m + shell.orbit_height_m
        cosine = np.cos(np.radians(middle.inclination_deg)) * (axis_m / middle_axis_m) ** 3.5
        is_in = (np.abs(orbit_height_m - shell.orbit_height_m) <= HEIGHT_WINDOW_m) & (
            np.abs(inclination_deg - shell.inclination_deg) <= INCLINATION_WINDOW_deg
        )
        below = shells[max(index - 1, 0)]
        slip = [
            float(turning_rate_deg_per_day(one.orbit_height_m, one.inclination_deg)) for one in (shell, below)
        ]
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
                else round(float(np.median(measured_deg_per_day[is_in])), 5),
                "satellites_run_ahead_of_plane_below_deg_per_day": round(slip[0] - slip[1], 2),
            }
        )
    return rows


def _band_row(name: str, shell: Shell, members: ElementSets) -> Row:
    """Return what a shell serves. The edge is the highest whole degree that its satellites pass over."""
    daily = carried_on(latest_elements(members.in_order(), float(np.median(members.day))), DAYS_SEEN)
    edge_deg = np.floor(min(shell.inclination_deg, 180 - shell.inclination_deg))
    seen = satellites_seen(
        daily, np.array([0.0, edge_deg]), LONGITUDES_deg, SEEN_FROM_deg, SAMPLE_TIME_s
    ).mean.mean(axis=0)
    at_equator, at_edge = unevenness(seen)
    return {
        "name": name,
        "shell": shell.name,
        "num_sats": shell.num_sats,
        "turns_per_day": round(float(np.median(turns_per_day(members))), 5),
        "served_to_latitude_deg": round(
            highest_served_latitude_deg(shell.orbit_height_m, shell.inclination_deg, SERVED_FROM_deg), 1
        ),
        "fewest_over_most_at_equator": round(float(at_equator), 3),
        "edge_latitude_deg": edge_deg,
        "fewest_over_most_at_edge": round(float(at_edge), 3),
    }


def carried_on(daily: DailyElements, num_days: int) -> DailyElements:
    """Return the orbits of one moment on each of the next days, turned on by J2 alone, without drag."""
    elapsed_days = np.arange(num_days)[:, None]
    height_m, inclination_deg = daily.orbit_height_m[0], daily.inclination_deg[0]
    node_rate_deg_per_day = node_drift_deg_per_day(EARTH_RADIUS_EQUATOR_m + height_m, 0, inclination_deg)
    place_rate_deg_per_day = turning_rate_deg_per_day(height_m, inclination_deg)
    alike = np.ones((num_days, 1))
    return DailyElements(
        daily.day[0] + np.arange(num_days),
        daily.satellite,
        alike * height_m,
        alike * inclination_deg,
        (daily.node_deg[0] + node_rate_deg_per_day * elapsed_days) % 360,
        (daily.argument_of_latitude_deg[0] + place_rate_deg_per_day * elapsed_days) % 360,
    )


def _cycle_row(name: str, shell: Shell, members: ElementSets) -> Row:
    rate = float(np.median(turns_per_day(members)))
    repeat = nearest_repeat(rate, LIMITS.longest_cycle_days)
    day = float(np.median(members.day))
    elapsed_days = day - members.day
    turned_deg = members.argument_of_latitude_deg() + members.argument_rate_deg_per_day() * elapsed_days
    node_deg = members.node_deg + members.node_rate_deg_per_day() * elapsed_days
    earth_turned_deg = sidereal_angle_deg(np.full(len(members), day)) - node_deg
    track_deg = turned_deg * repeat.days / repeat.turns - earth_turned_deg
    spacing_deg = 360 / repeat.turns
    return {
        "name": name,
        "shell": shell.name,
        "num_sats": shell.num_sats,
        "turns_per_day": round(rate, 5),
        "turns": repeat.turns,
        "days": repeat.days,
        "off_by_parts_in_100_000": round(1e5 * (rate / (repeat.turns / repeat.days) - 1), 1),
        "tracks_within_share": round(smallest_arc_deg(track_deg, spacing_deg) / spacing_deg, 2),
    }
