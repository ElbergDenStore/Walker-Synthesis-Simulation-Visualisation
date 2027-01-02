"""The tables of the satellites whose track is held, and of the systems they form.

`held_counts.csv`: how many payloads there are of each kind of orbit, and how many keep a track.
`held_by_height.csv`: the same for low orbits by height. Where there is air, nothing that is left alone can
keep a track, so those that are left alone say something about the rule only above it.
`held_limits.csv`: how many low satellites count as held if one of the limits is half or twice as large.
`held_satellites.csv`: each payload that keeps a track.
`high_not_held.csv`: each working payload on a medium, a long or an inclined 24-hour orbit that does
not.
`navigation_steps.csv`: how often, and by how much, navigation satellites changed height.
`held_systems.csv`: the satellites that keep a track, put together by owner, name and cycle; without
geostationary and low ones.
"""

import re
from collections import Counter, defaultdict
from collections.abc import Callable, Hashable, Iterable, Sequence
from dataclasses import asdict, replace
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.orbit_history.csv_table import Row, write_rows
from walkersim.orbit_history.held_tracks import (
    GEOSTATIONARY,
    INCLINED_24_HOURS,
    LEAST_LONG_ECCENTRICITY,
    LONG_ELLIPSE,
    LOW,
    MEDIUM,
    SUN_SYNCHRONOUS,
    WORKING,
    SMALL_STEP_m,
    TrackedSatellite,
)
from walkersim.orbit_history.track_hold import LIMITS, Limits, best_held_cycle

LOW_KINDS = (LOW, SUN_SYNCHRONOUS)
HEIGHTS_km = (0, 600, 840, 2500)
"""Above about 840 km there is so little air that an orbit that is left alone hardly changes its height."""


def write_held(satellites: Sequence[TrackedSatellite], output: Path) -> list[Path]:
    """Write the tables into a folder."""
    held = sorted(
        (satellite for satellite in satellites if satellite.is_held),
        key=lambda one: (one.kind, one.cycle.days, one.cycle.turns, one.cycle.longitude_deg, one.number),
    )
    return [
        write_rows(
            output / "held_counts.csv",
            count_rows(satellites),
            "Payloads of one kind of orbit, May 2024 to March 2025: how many, how many were flown, and how "
            "many of both kept a ground track that repeats.",
        ),
        write_rows(
            output / "held_by_height.csv",
            height_rows(satellites),
            "Low payloads by mean height: flown and left alone, and how many of both held a track.",
        ),
        write_rows(
            output / "held_limits.csv",
            limit_rows(satellites),
            "Low payloads that count as held if limits of the rule are changed, and the name that is most "
            "common among those that were flown.",
        ),
        write_rows(
            output / "navigation_steps.csv",
            step_rows(satellites),
            "Working navigation satellites on station: steps of the semi-major axis, May 2024 to March 2025.",
        ),
        write_rows(
            output / "high_not_held.csv",
            [
                _satellite_row(one)
                for one in satellites
                if one.kind in (INCLINED_24_HOURS, LONG_ELLIPSE, MEDIUM)
                and one.state == WORKING
                and not one.is_held
            ],
            "One payload above the low orbits that works and did not keep a track by the rule.",
        ),
        write_rows(
            output / "held_satellites.csv",
            [_satellite_row(one) for one in held],
            "One payload that kept a ground track that repeats, May 2024 to March 2025.",
        ),
        write_rows(
            output / "held_systems.csv",
            system_rows(held),
            "Payloads of one owner, name and cycle that kept their tracks; no geostationary and low ones.",
        ),
    ]


def count_rows(satellites: Sequence[TrackedSatellite]) -> list[Row]:
    """Return a row per kind of orbit."""
    by_kind = grouped(satellites, lambda one: one.kind)
    return [{"kind": kind} | _counts(members) for kind, members in sorted(by_kind.items())]


def height_rows(satellites: Sequence[TrackedSatellite]) -> list[Row]:
    """Return a row per range of heights of the low orbits."""
    low = [one for one in satellites if one.kind in LOW_KINDS]
    height_km = np.array([(one.semi_major_axis_m - EARTH_RADIUS_EQUATOR_m) / 1000 for one in low])
    rows = []
    for lowest_km, highest_km in pairwise(HEIGHTS_km):
        here = [low[index] for index in np.flatnonzero((height_km >= lowest_km) & (height_km < highest_km))]
        rows.append({"from_km": lowest_km, "to_km": highest_km} | _counts(here))
    return rows


def _counts(members: Sequence[TrackedSatellite]) -> Row:
    return {
        "num_payloads": len(members),
        "num_flown": sum(one.is_flown for one in members),
        "num_flown_and_held": sum(one.is_flown and one.is_held for one in members),
        "num_left_alone": sum(not one.is_flown for one in members),
        "num_left_alone_and_held": sum(not one.is_flown and one.is_held for one in members),
    }


def step_rows(satellites: Sequence[TrackedSatellite]) -> list[Row]:
    """Return a row per navigation system: how often, and by how much, its working satellites on station
    changed height. Only systems of ten or more."""
    here = [one for one in satellites if one.kind == MEDIUM and one.state == WORKING and one.is_on_station]
    groups = grouped(here, lambda one: (system_name(one.payload.name), one.cycle.turns, one.cycle.days))
    return [
        {
            "name": name,
            "turns": turns,
            "days": days,
            "num_sats": len(members),
            "num_held": sum(one.is_held for one in members),
            "num_with_step_over_100_m": sum(one.largest_step_m > SMALL_STEP_m for one in members),
            "num_with_step_over_1_km": sum(one.largest_step_m > 1000 for one in members),
            "num_steps_over_100_m": sum(one.num_steps for one in members),
            "largest_step_m": round(max(one.largest_step_m for one in members)),
            "years_seen_together": round(sum(one.days_seen for one in members) / 365.25, 1),
        }
        for (name, turns, days), members in sorted(groups.items())
        if len(members) >= 10 and any(one.is_held for one in members)
    ]


def limit_rows(satellites: Sequence[TrackedSatellite]) -> list[Row]:
    """Return a row for each limit halved and doubled: how many low satellites then count as held."""
    low = [one for one in satellites if one.kind in LOW_KINDS]
    variants = [("as stated", LIMITS)] + [
        (f"{name} x {factor:g}", replace(LIMITS, **{name: type(value)(value * factor)}))
        for name, value in asdict(LIMITS).items()
        for factor in (0.5, 2)
    ]
    both = replace(LIMITS, share_of_pass=0.5, most_chance=0.03)
    variants.append(("share_of_pass x 2 and most_chance x 3", both))
    return [{"limits": text} | _held_under(limits, low) for text, limits in variants]


def _held_under(limits: Limits, low: Sequence[TrackedSatellite]) -> Row:
    cycles = [(one, best_held_cycle(one.history, limits)) for one in low]
    held = [(one, cycle) for one, cycle in cycles if limits.allow(cycle)]
    flown = [(one, cycle) for one, cycle in held if one.is_flown]
    names = Counter(system_name(one.payload.name) for one, _ in flown)
    name, num = names.most_common(1)[0] if names else ("", 0)
    bands_deg = [cycle.band_deg for one, cycle in flown if system_name(one.payload.name) == name]
    return {
        "num_flown_and_held": len(flown),
        "num_left_alone_and_held": len(held) - len(flown),
        "most_common_name": name,
        "num_of_that_name": num,
        "median_band_of_that_name_deg": round(float(np.median(bands_deg)), 3) if flown else "",
    }


def _satellite_row(one: TrackedSatellite) -> Row:
    perigee_km, apogee_km = (
        (one.semi_major_axis_m * (1 + sign * one.eccentricity) - EARTH_RADIUS_EQUATOR_m) / 1000
        for sign in (-1, 1)
    )
    return {
        "kind": one.kind,
        "turns": one.cycle.turns,
        "days": one.cycle.days,
        "number": one.number,
        "name": one.payload.name,
        "owner": one.payload.owner,
        "launched": one.payload.launch_date[:4],
        "state": one.state,
        "on_station": one.is_on_station if one.kind not in LOW_KINDS else "",
        "status_2027": one.payload.status,
        "perigee_km": round(perigee_km),
        "apogee_km": round(apogee_km),
        "inclination_deg": round(one.inclination_deg, 2),
        "track_longitude_deg": round(one.cycle.longitude_deg, 3),
        "band_deg": round(one.cycle.band_deg, 3),
        "distance_between_tracks_deg": round(one.cycle.distance_between_tracks_deg, 3),
        "chance": float(f"{one.cycle.chance:.1e}"),
        "apogee_longitude_deg": round(one.longitude_of_apogee_deg, 1)
        if one.eccentricity >= LEAST_LONG_ECCENTRICITY
        else "",
        "largest_step_m": round(one.largest_step_m),
        "days_seen": round(one.days_seen),
    }


def system_name(name: str) -> str:
    """Return what the names of a system have in common: "NAVSTAR 43 (USA 132)" gives NAVSTAR.

    Cosmos is the name of all kinds of satellites; for those it is what stands in brackets, if anything does.
    """
    in_brackets = re.search(r"[(\[]([A-Z]+)", name)
    if name.startswith("COSMOS") and in_brackets:
        return in_brackets[1]
    return re.match(r"[^\d(\[]*", name)[0].strip(" -") or name


def system_rows(held: Sequence[TrackedSatellite]) -> list[Row]:
    """Return a row per system, and for each how wide a part of the globe its tracks lie in."""
    others = [one for one in held if one.kind not in (GEOSTATIONARY, *LOW_KINDS)]
    groups = grouped(
        others,
        lambda one: (
            one.kind,
            one.cycle.days,
            one.cycle.turns,
            one.payload.owner,
            system_name(one.payload.name),
            one.state,
        ),
    )
    return [_system_row(key, members) for key, members in sorted(groups.items())]


def _system_row(key: tuple, members: Sequence[TrackedSatellite]) -> Row:
    kind, days, turns, owner, name, state = key
    track_deg = np.array([one.cycle.longitude_deg for one in members])
    bands = [one.cycle.band_deg for one in members]
    return {
        "kind": kind,
        "turns": turns,
        "days": days,
        "owner": owner,
        "name": name,
        "state": state,
        "num_sats": len(members),
        "semi_major_axis_km": round(float(np.median([one.semi_major_axis_m for one in members])) / 1000),
        "eccentricity": _range_text([one.eccentricity for one in members], 3),
        "inclination_deg": _range_text([one.inclination_deg for one in members], 1),
        "band_deg_median": round(float(np.median(bands)), 2),
        "band_deg_largest": round(max(bands), 2),
        "largest_step_m": _range_text([one.largest_step_m for one in members], 0),
        "track_longitudes_deg": " ".join(f"{value:.1f}" for value in np.sort(track_deg)),
        "apogee_longitudes_deg": " ".join(
            f"{one.longitude_of_apogee_deg:.0f}" for one in members if kind == LONG_ELLIPSE
        ),
        "tracks_within_share": round(smallest_arc_deg(track_deg, 360 / turns) * turns / 360, 2),
    }


def _range_text(values: Iterable[float], decimals: int) -> str:
    low, high = (f"{value:.{decimals}f}" for value in (min(values), max(values)))
    return low if low == high else f"{low} to {high}"


def smallest_arc_deg(angles_deg: np.ndarray, full_circle_deg: float) -> float:
    """Return how wide an arc has to be to hold all the angles, where `full_circle_deg` is back at 0.

    0 is one track for all satellites. Tracks without any order fill nearly the whole circle.
    """
    in_order = np.sort(np.asarray(angles_deg) % full_circle_deg)
    gaps = np.diff(in_order, append=in_order[0] + full_circle_deg)
    return float(full_circle_deg - gaps.max())


def grouped(
    satellites: Iterable[TrackedSatellite], key: Callable[[TrackedSatellite], Hashable]
) -> dict[Any, list[TrackedSatellite]]:
    """Return the satellites by what `key` says of each, in the order in which they come."""
    groups = defaultdict(list)
    for one in satellites:
        groups[key(one)].append(one)
    return groups
