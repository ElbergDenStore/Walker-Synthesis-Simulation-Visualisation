"""The tables of the satellites whose track is held, and of the systems they form.

`held_counts.csv`: how many payloads there are of each kind of orbit, and how many keep a track.
`held_satellites.csv`: each payload that does.
`held_systems.csv`: the same, put together by owner, name and cycle; without geostationary and low satellites.
"""

import re
from collections import defaultdict
from collections.abc import Callable, Hashable, Iterable, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.orbit_history.csv_table import Row, write_rows
from walkersim.orbit_history.held_tracks import (
    GEOSTATIONARY,
    LONG_ELLIPSE,
    LOW,
    SUN_SYNCHRONOUS,
    TrackedSatellite,
)

LOW_KINDS = (LOW, SUN_SYNCHRONOUS)


def write_held(satellites: Sequence[TrackedSatellite], output: Path) -> list[Path]:
    """Write the three tables into a folder."""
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
            output / "held_satellites.csv",
            [_satellite_row(one) for one in held],
            "One payload that kept a ground track that repeats, May 2024 to March 2025.",
        ),
        write_rows(
            output / "held_systems.csv",
            system_rows(held),
            "Payloads of one owner, name and cycle that kept their tracks, without geostationary and low ones.",
        ),
    ]


def count_rows(satellites: Sequence[TrackedSatellite]) -> list[Row]:
    """Return a row per kind of orbit."""
    by_kind = grouped(satellites, lambda one: one.kind)
    return [
        {
            "kind": kind,
            "num_payloads": len(members),
            "num_flown": sum(one.is_flown for one in members),
            "num_flown_and_held": sum(one.is_flown and one.is_held for one in members),
            "num_left_alone": sum(not one.is_flown for one in members),
            "num_left_alone_and_held": sum(not one.is_flown and one.is_held for one in members),
        }
        for kind, members in sorted(by_kind.items())
    ]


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
        "flown": one.is_flown,
        "status_2027": one.payload.status,
        "perigee_km": round(perigee_km),
        "apogee_km": round(apogee_km),
        "inclination_deg": round(one.inclination_deg, 2),
        "track_longitude_deg": round(one.cycle.longitude_deg, 3),
        "band_deg": round(one.cycle.band_deg, 3),
        "distance_between_tracks_deg": round(one.cycle.distance_between_tracks_deg, 3),
        "chance": float(f"{one.cycle.chance:.1e}"),
        "apogee_longitude_deg": round(one.longitude_of_apogee_deg, 1) if one.eccentricity >= 0.05 else "",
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
            one.is_flown,
        ),
    )
    return [_system_row(key, members) for key, members in sorted(groups.items())]


def _system_row(key: tuple, members: Sequence[TrackedSatellite]) -> Row:
    kind, days, turns, owner, name, flown = key
    track_deg = np.array([one.cycle.longitude_deg for one in members])
    bands = [one.cycle.band_deg for one in members]
    return {
        "kind": kind,
        "turns": turns,
        "days": days,
        "owner": owner,
        "name": name,
        "flown": flown,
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
