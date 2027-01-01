"""`matching_planes.csv` and `shells_in_step.csv`: what it costs to keep two shells of different inclination
together. Calculated with J2, not measured; the formulas are in `synchronising.py`.
"""

from pathlib import Path

import numpy as np

from walkersim.orbit_history.csv_table import Row, write_rows
from walkersim.orbit_history.synchronising import (
    height_beside_m,
    matching_height_m,
    plane_drift_deg_per_day,
    shell_in_step,
    turning_rate_deg_per_day,
)

SHELLS = ((547.44e3, 53.054), (1000e3, 75.0), (1198.88e3, 87.905))
"""Height (m) and inclination (degrees): a Starlink shell, one such as this program finds for Greenland, and
one of OneWeb's planes."""
STEEPER_BY_deg = (-20, -10, -5, -2, -1, -0.5, 0, 0.163, 0.5, 1, 2, 5, 10, 20)
"""Inclinations of the second shell, against the first. 0.163 is the matched Starlink pair."""
TURNS_OF_BOTH = (
    (1, 1),
    *((turns, turns + 1) for turns in range(15, 7, -1)),
    *((turns + 1, turns) for turns in range(15, 7, -1)),
)
"""Turns of a satellite of the second shell, and of the first, after which both begin again."""
HEIGHTS_LOOKED_AT_m = (300e3, 2000e3)


def write_matching(output: Path) -> list[Path]:
    """Write both tables into a folder."""
    return [
        write_rows(
            output / "matching_planes.csv",
            [matching_row(*shell, by_deg) for shell in SHELLS for by_deg in STEEPER_BY_deg],
            "Calculated: at which height planes of another inclination turn as fast as those of a shell, and "
            "at which height satellites go around as fast.",
        ),
        write_rows(
            output / "shells_in_step.csv",
            [row for shell in SHELLS for row in in_step_rows(*shell)],
            "Calculated: the one second shell, from 300 to 2000 km, whose planes turn as fast as those of "
            "the first and whose satellites make 'turns_second' turns in 'turns_first' of the first.",
        ),
    ]


def matching_row(height_m: float, inclination_deg: float, by_deg: float) -> Row:
    """Return the heights for planes and for satellites of a second shell. The first is empty where planes
    turn the other way, or the height would be inside the Earth."""
    other_deg = round(inclination_deg + by_deg, 3)
    for_planes_m = float(matching_height_m(height_m, inclination_deg, other_deg))
    for_satellites_m = float(height_beside_m(height_m, inclination_deg, other_deg))
    row = {
        "orbit_height_km": height_m / 1000,
        "inclination_deg": inclination_deg,
        "other_inclination_deg": other_deg,
        "height_for_planes_km": "",
        "higher_by_km": "",
        "satellites_run_ahead_there_deg_per_day": "",
        "height_for_satellites_km": round(for_satellites_m / 1000, 1),
        "planes_drift_there_deg_per_day": round(
            plane_drift_deg_per_day(height_m, inclination_deg, for_satellites_m, other_deg), 4
        ),
    }
    if np.isfinite(for_planes_m) and for_planes_m > 0:
        ahead = turning_rate_deg_per_day(for_planes_m, other_deg) - turning_rate_deg_per_day(
            height_m, inclination_deg
        )
        row |= {
            "height_for_planes_km": round(for_planes_m / 1000, 1),
            "higher_by_km": round((for_planes_m - height_m) / 1000, 1),
            "satellites_run_ahead_there_deg_per_day": round(float(ahead), 1),
        }
    return row


def in_step_rows(height_m: float, inclination_deg: float) -> list[Row]:
    """Return a row for each shell that keeps step with a given one in whole turns of both."""
    rows = []
    for turns_second, turns_first in TURNS_OF_BOTH:
        found = shell_in_step(height_m, inclination_deg, turns_second / turns_first)
        if found and HEIGHTS_LOOKED_AT_m[0] <= found[0] <= HEIGHTS_LOOKED_AT_m[1]:
            rows.append(
                {
                    "orbit_height_km": height_m / 1000,
                    "inclination_deg": inclination_deg,
                    "turns_second": turns_second,
                    "turns_first": turns_first,
                    "second_height_km": round(found[0] / 1000, 1),
                    "second_inclination_deg": round(found[1], 3),
                }
            )
    return rows
