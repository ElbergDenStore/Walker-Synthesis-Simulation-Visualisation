"""Low groups of today whose satellites all fly one ground track that soon repeats.

Nothing is asked about the year, so this finds groups launched since. One element set per satellite says where
its track runs now, not that somebody holds it there. But satellites that were launched months apart, into
several planes, do not come to lie on one track by themselves.

**The rule.** A group is a low shell of `LEAST_SATS` satellites or more of one name
(`low_shells.named_shells`). Its turns per day are near N turns in D days, with D up to `LONGEST_CYCLE_DAYS`.
Each satellite is flown with SGP4 for `DAYS_FLOWN` days, without drag. Its track must stay within
`SHARE_OF_PASS` of the distance between passes, and at least half of the group must lie within as much of each
other.

A satellite with any turns per day is still enough in about 2 % of cases. That enough of a group then lie so
close by chance depends on its size: about 1 % for three satellites, 3 % for four, 7 % for five and 12 % for
six. If all of five do, as in the largest group found, it is 3 in 100 000.

Satellites that were released together can share a track because they are still side by side; `num_planes` and
`days_behind_first` tell them apart.

`common_tracks.csv` has the groups. For those in several planes, `common_tracks_seen.csv` says how long each
place sees their satellites, and `common_tracks_lines.csv` where the track runs.
"""

from dataclasses import dataclass
from math import gcd
from pathlib import Path

import numpy as np

from walkersim.geodesy import ecef_to_geodetic
from walkersim.orbit_history.csv_table import Row, write_rows
from walkersim.orbit_history.daily import latest_elements, wrapped_deg
from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.ground_tracks import SIDEREAL_RATE_deg_per_day, satellites_seen
from walkersim.orbit_history.low_bands import carried_on
from walkersim.orbit_history.low_shells import named_shells
from walkersim.orbit_history.payloads import Payload
from walkersim.orbit_history.same_track import OnTrack, days_behind
from walkersim.orbit_history.service import positions_ecef
from walkersim.orbit_history.shells import planes_from_nodes
from walkersim.orbit_history.systems import turns_per_day
from walkersim.orbit_history.track_hold import sidereal_angle_deg

LEAST_SATS = 3
SATS_THAT_MAKE_A_PLANE = 3
"""`planes_from_nodes` asks for so many, so each satellite is given to it as often."""
LONGEST_CYCLE_DAYS = 5
DAYS_FLOWN = 15
SHARE_OF_PASS = 0.05
NEAR_ENOUGH_TO_FLY = 5e-4
"""Share by which the turns per day, from J2, may differ from the cycle's for the group to be flown at all."""
STEP_s = 20.0
SEEN_AT_LATITUDES_deg = np.arange(-50, 50.1, 2.5)
SEEN_FROM_ELEVATIONS_deg = (10.0, 20.0, 40.0)
LONGITUDES_PER_PASS = 24
LINE_STEP_s = 60.0
CYCLES_SEEN = 10
"""The Earth turns once under a plane in a little more or less than a day, so one cycle counted in days leaves
out a pass or counts one twice. Over ten cycles that hardly matters."""
MINUTES_PER_DAY = 1440


@dataclass(frozen=True)
class CommonTrack:
    """A group whose satellites share a track, and where it crosses the equator northward."""

    name: str
    turns: int
    days: int
    members: ElementSets
    """The satellites on the track, in the order of the catalogue."""
    num_in_group: int
    crossing_deg: np.ndarray
    """Of each satellite, 0 to 360 / `turns`."""
    moved_deg: np.ndarray
    """How far the crossings of each one range over the days that it was flown."""

    @property
    def num_planes(self) -> int:
        """Return in how many orbital planes the satellites are."""
        return len(
            set(planes_from_nodes(np.repeat(_nodes_deg(self.members), SATS_THAT_MAKE_A_PLANE)).tolist())
        )


def write_common_tracks(today: ElementSets, payloads: dict[int, Payload], output: Path) -> list[Path]:
    """Write the three tables into a folder."""
    found = common_tracks(today, payloads)
    in_planes = [track for track in found if track.num_planes > 1]
    return [
        write_rows(
            output / "common_tracks.csv",
            [row for track in found for row in _member_rows(track, payloads)],
            "One satellite of a low group that today shares one repeating track, flown with SGP4 from one "
            "element set: nothing here says that the track is held.",
        ),
        write_rows(
            output / "common_tracks_seen.csv",
            [row for track in in_planes for row in _seen_rows(track)],
            "Minutes per day for which one place has satellites of such a group in view, added over them. "
            "Longitudes cover one distance between passes; then it begins again.",
        ),
        write_rows(
            output / "common_tracks_lines.csv",
            [row for track in in_planes for row in _line_rows(track, payloads)],
            "Places below the first satellite of such a group, during one cycle.",
        ),
    ]


def common_tracks(today: ElementSets, payloads: dict[int, Payload]) -> list[CommonTrack]:
    """Return every group that the rule finds."""
    found = []
    for name, _, members in named_shells(today, payloads, least_sats=LEAST_SATS, least_share=0):
        for turns, days in _cycles_near(float(np.median(turns_per_day(members)))):
            crossing_deg, moved_deg = zip(
                *(_crossing(members.select(np.array([k])), turns, days) for k in range(len(members))),
                strict=True,
            )
            allowed_deg = SHARE_OF_PASS * 360 / turns
            on_it = _most_together(np.array(crossing_deg), np.array(moved_deg), 360 / turns, allowed_deg)
            if len(on_it) >= max(LEAST_SATS, len(members) / 2):
                found.append(
                    CommonTrack(
                        name,
                        turns,
                        days,
                        members.select(on_it),
                        len(members),
                        np.array(crossing_deg)[on_it],
                        np.array(moved_deg)[on_it],
                    )
                )
                break
    return found


def _cycles_near(rate: float) -> list[tuple[int, int]]:
    """Return the cycles close enough to be looked at, the shortest first."""
    cycles = [(round(rate * days), days) for days in range(1, LONGEST_CYCLE_DAYS + 1)]
    return [
        (turns, days)
        for turns, days in cycles
        if gcd(turns, days) == 1 and abs(rate * days / turns - 1) < NEAR_ENOUGH_TO_FLY
    ]


def _crossing(one: ElementSets, turns: int, days: int) -> tuple[float, float]:
    """Return the longitude at which the track of a satellite crosses the equator northward, from 0 to the
    distance between passes, and how far it ranges."""
    moments = float(one.day[0]) + np.arange(0, DAYS_FLOWN, STEP_s / 86400)
    latitude_deg, longitude_deg, _ = ecef_to_geodetic(positions_ecef(one, moments)[:, 0])
    before = np.flatnonzero((latitude_deg[:-1] < 0) & (latitude_deg[1:] >= 0))
    part = -latitude_deg[before] / (latitude_deg[before + 1] - latitude_deg[before])
    step_deg = wrapped_deg(longitude_deg[before + 1] - longitude_deg[before])
    crossings_deg = longitude_deg[before] + part * step_deg
    from_first_deg = _around(crossings_deg - crossings_deg[0], 360 / turns)
    middle_deg = crossings_deg[0] + np.median(from_first_deg)
    return float(middle_deg % (360 / turns)), float(np.ptp(from_first_deg))


def _around(angle_deg: np.ndarray, spacing_deg: float) -> np.ndarray:
    """Return an angle between half the spacing below and above 0."""
    return (angle_deg + spacing_deg / 2) % spacing_deg - spacing_deg / 2


def _most_together(
    crossing_deg: np.ndarray, moved_deg: np.ndarray, spacing_deg: float, allowed_deg: float
) -> np.ndarray:
    """Return the indices of the most satellites that stand still, all within `allowed_deg` of each other."""
    stands_still = moved_deg <= allowed_deg
    best = np.array([], dtype=int)
    for west_deg in crossing_deg[stands_still]:
        east_of_it_deg = (crossing_deg - west_deg) % spacing_deg
        inside = np.flatnonzero(stands_still & (east_of_it_deg <= allowed_deg))
        if len(inside) > len(best):
            best = inside
    return best


def _nodes_deg(members: ElementSets) -> np.ndarray:
    """Return the nodes, all at the middle one of the days of the element sets."""
    elapsed_days = float(np.median(members.day)) - members.day
    return (members.node_deg + members.node_rate_deg_per_day() * elapsed_days) % 360


def _member_rows(track: CommonTrack, payloads: dict[int, Payload]) -> list[Row]:
    members, cycle = track.members, (track.turns, track.days)
    node_deg = _nodes_deg(members)
    day = float(np.median(members.day))
    elapsed_days = day - members.day
    earth_rate_deg_per_day = SIDEREAL_RATE_deg_per_day - members.node_rate_deg_per_day()
    places = [
        OnTrack(
            payloads[int(members.satellite[k])],
            float(
                members.argument_of_latitude_deg()[k]
                + members.argument_rate_deg_per_day()[k] * elapsed_days[k]
            ),
            float(
                sidereal_angle_deg(members.day)[k]
                - members.node_deg[k]
                + earth_rate_deg_per_day[k] * elapsed_days[k]
            ),
            float(members.orbit_height_m()[k]) / 1000,
            float(members.inclination_deg[k]),
        )
        for k in range(len(members))
    ]
    return [
        {
            "group": track.name,
            "name": one.payload.name,
            "launch_date": one.payload.launch_date,
            "num_in_group": track.num_in_group,
            "num_on_track": len(members),
            "num_planes": track.num_planes,
            "turns": track.turns,
            "days": track.days,
            "orbit_height_km": round(one.orbit_height_km, 1),
            "inclination_deg": round(one.inclination_deg, 2),
            "node_deg": round(float(node_deg[k]), 1),
            "crossing_deg": round(float(track.crossing_deg[k]), 2),
            "moved_deg": round(float(track.moved_deg[k]), 3),
            "days_behind_first": round(days_behind(places[0], one, cycle), 3),
        }
        for k, one in enumerate(places)
    ]


def _seen_rows(track: CommonTrack) -> list[Row]:
    """Return a row per elevation, latitude and longitude."""
    daily = carried_on(
        latest_elements(track.members.in_order(), float(np.median(track.members.day))),
        CYCLES_SEEN * track.days,
    )
    longitudes_deg = np.arange(LONGITUDES_PER_PASS) * 360 / track.turns / LONGITUDES_PER_PASS
    rows = []
    for elevation_deg in SEEN_FROM_ELEVATIONS_deg:
        seen = satellites_seen(daily, SEEN_AT_LATITUDES_deg, longitudes_deg, elevation_deg, STEP_s)
        minutes = MINUTES_PER_DAY * seen.mean.mean(axis=0)
        rows += [
            {
                "group": track.name,
                "turns": track.turns,
                "min_elevation_deg": elevation_deg,
                "latitude_deg": latitude_deg,
                "longitude_deg": round(float(longitude_deg), 2),
                "minutes_per_day": round(float(minutes[row, column]), 1),
            }
            for row, latitude_deg in enumerate(SEEN_AT_LATITUDES_deg)
            for column, longitude_deg in enumerate(longitudes_deg)
        ]
    return rows


def _line_rows(track: CommonTrack, payloads: dict[int, Payload]) -> list[Row]:
    first = track.members.select(np.array([0]))
    cycle_days = track.days * 360 / (SIDEREAL_RATE_deg_per_day - float(first.node_rate_deg_per_day()[0]))
    moments = float(first.day[0]) + np.arange(0, cycle_days + LINE_STEP_s / 86400, LINE_STEP_s / 86400)
    latitude_deg, longitude_deg, _ = ecef_to_geodetic(positions_ecef(first, moments)[:, 0])
    return [
        {
            "group": track.name,
            "name": payloads[int(first.satellite[0])].name,
            "minute": round(k * LINE_STEP_s / 60),
            "longitude_deg": round(float(longitude_deg[k]), 2),
            "latitude_deg": round(float(latitude_deg[k]), 2),
        }
        for k in range(len(moments))
    ]
