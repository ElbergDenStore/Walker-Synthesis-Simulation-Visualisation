"""The long ellipses that fly today, and how well a position from one element set holds.

`ellipses_today.csv`: every working payload whose height changes a lot within a turn. An ellipse turns within
its own plane, so that its highest point wanders from north to south, unless the inclination is 63.4 or 116.6
degrees (`orbit_drift.CRITICAL_INCLINATION_deg`).

`position_checks.csv`: for a satellite of each kind of orbit, where one element set puts it at the moment of
a later one, against where the later one puts it. What is between them is the error of the orbit, of
SGP4 for it, and anything an engine did.
"""

from collections.abc import Sequence
from pathlib import Path

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import apogee_drift_deg_per_day
from walkersim.orbit_history.csv_table import Row, write_rows
from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.ground_tracks import SIDEREAL_RATE_deg_per_day
from walkersim.orbit_history.held_tracks import (
    LEAST_LONG_ECCENTRICITY,
    LEAST_LOW_TURNS_PER_DAY,
    TrackedSatellite,
)
from walkersim.orbit_history.payloads import Payload
from walkersim.orbit_history.service import positions_ecef
from walkersim.orbit_history.track_hold import longitude_of_apogee_deg

CHECKED = (
    "QZS-2 (MICHIBIKI-2)",
    "IRNSS-1B",
    "ARKTIKA-M 1",
    "MERIDIAN 9",
    "NAVSTAR 68 (USA 242)",
    "COSMOS 2522 [GLONASS-M]",
    "GSAT0219 (GALILEO 23)",
    "BEIDOU-3 M1",
    "XMM-NEWTON",
    "LANDSAT 8",
)
CHECKED_AFTER_DAYS = (1.0, 7.0)


def write_ellipses(
    satellites: Sequence[TrackedSatellite],
    year: ElementSets,
    today: ElementSets,
    payloads: dict[int, Payload],
    output: Path,
) -> list[Path]:
    """Write both tables into a folder."""
    numbers = {payload.name: number for number, payload in payloads.items()}
    of_year = {one.number: one for one in satellites}
    return [
        write_rows(
            output / "ellipses_today.csv",
            ellipse_rows(today, payloads, of_year),
            "One working payload on a long ellipse today, with the longitude below its highest point.",
        ),
        write_rows(
            output / "position_checks.csv",
            [
                check_row(name, year.select(year.satellite == numbers[name]), days)
                for name in CHECKED
                for days in CHECKED_AFTER_DAYS
                if (year.satellite == numbers[name]).any()
            ],
            "Distance between where an element set puts a satellite and where a later one puts it, at the "
            "moment of the later one; over all pairs of the eleven months that are about so many days apart.",
        ),
    ]


def ellipse_rows(
    today: ElementSets, payloads: dict[int, Payload], of_year: dict[int, TrackedSatellite]
) -> list[Row]:
    """Return a row per satellite, in the order of their turns per day."""
    earth_rate = SIDEREAL_RATE_deg_per_day - today.node_rate_deg_per_day()
    turns_per_day = today.argument_rate_deg_per_day() / earth_rate
    apogee_longitude = longitude_of_apogee_deg(today)
    axis_m = today.semi_major_axis_m()
    perigee_rate = apogee_drift_deg_per_day(axis_m, today.eccentricity, today.inclination_deg)
    is_long = (today.eccentricity >= LEAST_LONG_ECCENTRICITY) & (turns_per_day < LEAST_LOW_TURNS_PER_DAY)
    rows = []
    for index in np.flatnonzero(is_long)[np.argsort(turns_per_day[is_long])]:
        number = int(today.satellite[index])
        if number not in payloads or not payloads[number].is_working:
            continue
        payload, before = payloads[number], of_year.get(number)
        perigee_km, apogee_km = (
            (axis_m[index] * (1 + sign * today.eccentricity[index]) - EARTH_RADIUS_EQUATOR_m) / 1000
            for sign in (-1, 1)
        )
        rows.append(
            {
                "name": payload.name,
                "owner": payload.owner,
                "launched": payload.launch_date[:4],
                "turns_per_day": round(float(turns_per_day[index]), 4),
                "perigee_km": round(float(perigee_km)),
                "apogee_km": round(float(apogee_km)),
                "inclination_deg": round(float(today.inclination_deg[index]), 1),
                "argument_of_perigee_deg": round(float(today.argument_of_perigee_deg[index])),
                "perigee_turns_deg_per_year": round(float(perigee_rate[index]) * 365.25, 1),
                "apogee_longitude_deg": round(float(apogee_longitude[index])),
                "apogee_longitude_in_year_deg": round(before.longitude_of_apogee_deg) if before else "",
                "track_held_in_year": before.is_held if before else "",
            }
        )
    return rows


def check_row(name: str, sets: ElementSets, after_days: float) -> Row:
    """Compare each set of one satellite with the first that is at least so many days later."""
    later = np.searchsorted(sets.day, sets.day + after_days)
    is_near = later < len(sets)
    is_near[is_near] = sets.day[later[is_near]] - sets.day[is_near] < after_days + 1
    earlier = np.flatnonzero(is_near)
    distances_km = [
        float(
            np.linalg.norm(
                np.subtract(*(_position_m(sets, which, later[index]) for which in (index, later[index])))
            )
        )
        / 1000
        for index in earlier
    ]
    low, middle, high = np.percentile(distances_km, (10, 50, 90)) if distances_km else [np.nan] * 3
    return {
        "name": name,
        "after_days": after_days,
        "num_pairs": len(distances_km),
        "distance_km_p10": round(float(low), 1),
        "distance_km_median": round(float(middle), 1),
        "distance_km_p90": round(float(high), 1),
    }


def _position_m(sets: ElementSets, from_set: int, at_set: int) -> np.ndarray:
    return positions_ecef(sets.select(np.array([from_set])), sets.day[[at_set]])[0, 0]
