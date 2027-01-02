"""Low satellites that follow each other on one ground track.

`same_track.csv` has them as they were in the year, where the element sets of months say that each track was
held. `same_track_today.csv` looks again today: who flies on one of those tracks now, also of the satellites
launched since. For these a single element set has to do. So they only count if their turns per day agree with
the cycle to `TURNS_TOLERANCE`, their inclination is that of a satellite that held the cycle in the year, and
the track is one that was held in the year, or a satellite that held its own is on it.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.orbit_history.csv_table import Row, write_rows
from walkersim.orbit_history.daily import wrapped_deg
from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.ground_tracks import SIDEREAL_RATE_deg_per_day
from walkersim.orbit_history.held_tables import LOW_KINDS
from walkersim.orbit_history.held_tracks import TrackedSatellite
from walkersim.orbit_history.payloads import Payload
from walkersim.orbit_history.track_hold import sidereal_angle_deg

SAME_TRACK_SHARE = 0.05
"""Tracks are the same if each lies closer to the next than this share of the distance between passes."""
TURNS_TOLERANCE = 2e-5
"""Share by which the turns per day may differ from the cycle's: a drift of 0.007 degrees a day. The rate is
that of J2, which is as good as this for steep orbits but not for low inclinations: TeLEOS-2, at 10 degrees,
is off by 16 times as much and is not found again."""
SAME_INCLINATION_deg = 0.3


@dataclass(frozen=True)
class OnTrack:
    """A satellite at one moment: the two angles of `track_hold.TrackHistory`, in degrees."""

    payload: Payload
    turned_deg: float
    earth_turned_deg: float
    orbit_height_km: float
    inclination_deg: float

    def longitude_deg(self, cycle: tuple[int, int]) -> float:
        """Return the longitude of its track, 0 to the distance between tracks."""
        turns, days = cycle
        return (self.turned_deg * days / turns - self.earth_turned_deg) % (360 / turns)


def write_same_track(
    satellites: Sequence[TrackedSatellite], today: ElementSets, payloads: dict[int, Payload], output: Path
) -> list[Path]:
    """Write both tables into a folder."""
    held = [one for one in satellites if one.kind in LOW_KINDS and one.is_held and one.is_flown]
    cycles = sorted({(one.cycle.turns, one.cycle.days) for one in held}, key=lambda cycle: cycle[::-1])
    of_year = {cycle: _in_year(held, cycle) for cycle in cycles}
    of_today = {cycle: _today(today, payloads, cycle, of_year[cycle]) for cycle in cycles}
    about = (
        "Low satellites on one ground track, and how many days after the first each passes the same places"
    )
    return [
        write_rows(
            output / "same_track.csv",
            [
                row
                for cycle in cycles
                for train in on_one_track(of_year[cycle], cycle)
                for row in _rows(train, cycle)
            ],
            f"{about}, May 2024 to March 2025.",
        ),
        write_rows(
            output / "same_track_today.csv",
            [
                row
                for cycle in cycles
                for train in on_one_track(of_today[cycle], cycle)
                if _is_a_track_of_the_year(train, of_year[cycle], cycle)
                for row in _rows(train, cycle)
            ],
            f"{about}, from one element set each.",
        ),
    ]


def _in_year(held: Sequence[TrackedSatellite], cycle: tuple[int, int]) -> list[OnTrack]:
    members = [one for one in held if (one.cycle.turns, one.cycle.days) == cycle]
    if not members:
        return []
    day = min(one.history.day[-1] for one in members)
    found = []
    for one in members:
        history = one.history
        index = int(np.searchsorted(history.day, day, side="right")) - 1
        earth_rate_deg_per_day = np.ptp(history.earth_turned_deg) / np.ptp(history.day)
        elapsed = day - history.day[index]
        found.append(
            OnTrack(
                one.payload,
                float(history.turned_deg[index] + earth_rate_deg_per_day * history.turns_per_day * elapsed),
                float(history.earth_turned_deg[index] + earth_rate_deg_per_day * elapsed),
                (one.semi_major_axis_m - EARTH_RADIUS_EQUATOR_m) / 1000,
                one.inclination_deg,
            )
        )
    return found


def _today(
    today: ElementSets, payloads: dict[int, Payload], cycle: tuple[int, int], in_year: Sequence[OnTrack]
) -> list[OnTrack]:
    earth_rate_deg_per_day = SIDEREAL_RATE_deg_per_day - today.node_rate_deg_per_day()
    turn_rate_deg_per_day = today.argument_rate_deg_per_day()
    is_near = (
        np.abs(turn_rate_deg_per_day / earth_rate_deg_per_day / (cycle[0] / cycle[1]) - 1) < TURNS_TOLERANCE
    )
    is_working = np.array(
        [(one := payloads.get(int(n))) is not None and one.is_working for n in today.satellite]
    )
    is_alike = np.zeros(len(today), dtype=bool)
    for one in in_year:
        is_alike |= np.abs(today.inclination_deg - one.inclination_deg) < SAME_INCLINATION_deg
    which = np.flatnonzero(is_near & is_working & is_alike)
    day = float(np.median(today.day))
    elapsed = day - today.day
    turned = today.argument_of_latitude_deg() + turn_rate_deg_per_day * elapsed
    earth = sidereal_angle_deg(today.day) - today.node_deg + earth_rate_deg_per_day * elapsed
    height_km = today.orbit_height_m() / 1000
    return [
        OnTrack(
            payloads[int(today.satellite[index])],
            float(turned[index]),
            float(earth[index]),
            float(height_km[index]),
            float(today.inclination_deg[index]),
        )
        for index in which
    ]


def _is_a_track_of_the_year(
    train: Sequence[OnTrack], in_year: Sequence[OnTrack], cycle: tuple[int, int]
) -> bool:
    allowed_deg = SAME_TRACK_SHARE * 360 / cycle[0]
    return any(
        one.payload == other.payload or abs(_beside_deg(other, one, cycle)) < allowed_deg
        for one in train
        for other in in_year
    )


def _beside_deg(first: OnTrack, second: OnTrack, cycle: tuple[int, int]) -> float:
    """Return how far east of the first track the second is, at most half the distance between passes."""
    east_deg = second.longitude_deg(cycle) - first.longitude_deg(cycle)
    return float(wrapped_deg(east_deg * cycle[0])) / cycle[0]


def _rows(train: Sequence[OnTrack], cycle: tuple[int, int]) -> list[Row]:
    """Return a row per satellite on one track."""
    first = train[0]
    return [
        {
            "turns": cycle[0],
            "days": cycle[1],
            "first": first.payload.name,
            "name": one.payload.name,
            "owner": one.payload.owner,
            "launched": one.payload.launch_date[:4],
            "orbit_height_km": round(one.orbit_height_km, 1),
            "inclination_deg": round(one.inclination_deg, 2),
            "beside_first_km": round(
                np.radians(_beside_deg(first, one, cycle)) * EARTH_RADIUS_EQUATOR_m / 1000, 1
            ),
            "days_behind_first": round(days_behind(first, one, cycle), 3),
        }
        for one in train
    ]


def on_one_track(members: Sequence[OnTrack], cycle: tuple[int, int]) -> list[list[OnTrack]]:
    """Return the groups of two or more satellites whose tracks lie together, each in order of launch."""
    if not members:
        return []
    spacing_deg = 360 / cycle[0]
    in_order = sorted(members, key=lambda one: one.longitude_deg(cycle))
    groups = [[in_order[0]]]
    for one, other in pairwise(in_order):
        if other.longitude_deg(cycle) - one.longitude_deg(cycle) < SAME_TRACK_SHARE * spacing_deg:
            groups[-1].append(other)
        else:
            groups.append([other])
    # The longitudes go around: what lies just below the full distance is beside what lies just above 0.
    around_deg = in_order[0].longitude_deg(cycle) + spacing_deg - in_order[-1].longitude_deg(cycle)
    if len(groups) > 1 and around_deg < SAME_TRACK_SHARE * spacing_deg:
        groups[0] = groups.pop() + groups[0]
    return [
        sorted(group, key=lambda one: (one.payload.launch_date, one.payload.name))
        for group in groups
        if len(group) > 1
    ]


def days_behind(first: OnTrack, second: OnTrack, cycle: tuple[int, int]) -> float:
    """Return how long after the first satellite the second passes the same places, in turns of the Earth
    under the plane. Negative if it is sooner ahead; never more than half a cycle.

    The second is at the place of the first after it has gone some part of a turn and some whole turns. Of
    these, the one is looked for at which the Earth stands under its plane as it stood under the first's.
    """
    turns, days = cycle
    to_go_turns = ((first.turned_deg - second.turned_deg) % 360) / 360 + np.arange(turns)
    elapsed_days = to_go_turns * days / turns
    miss_deg = np.abs(wrapped_deg(second.earth_turned_deg + 360 * elapsed_days - first.earth_turned_deg))
    behind = float(elapsed_days[miss_deg.argmin()])
    return behind if behind <= days / 2 else behind - days
