"""Orbits whose planes are held in step with the Sun.

A plane that turns eastward as the Sun seems to, by 0.9856 degrees a day, passes every place at the same local
time the year round. That takes a pair of height and inclination. `local_time_h` is the local mean solar time
at which the satellite crosses the equator northward. It is *kept* if it moved by less than `KEPT_WITHIN_min`
from the first to the last ten sets of the eleven months; what it did in between is not looked at.
"""

from collections.abc import Sequence
from pathlib import Path

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.orbit_history.csv_table import Row, write_rows
from walkersim.orbit_history.held_tracks import SUN_SYNCHRONOUS, TrackedSatellite
from walkersim.orbit_history.track_hold import TrackHistory

KEPT_WITHIN_min = 2.0
"""The kind of orbit alone allows half an hour in a year."""
NUM_SETS_AT_ENDS = 10


def write_with_the_sun(satellites: Sequence[TrackedSatellite], output: Path) -> list[Path]:
    """Write `sun_synchronous.csv` into a folder."""
    return [
        write_rows(
            output / "sun_synchronous.csv",
            [sun_row(one) for one in satellites if one.kind == SUN_SYNCHRONOUS],
            "One payload whose plane turns with the Sun, May 2024 to March 2025.",
        )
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
