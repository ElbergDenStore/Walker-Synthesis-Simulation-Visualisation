"""`synchronising.csv`: what it takes to keep unlike orbits in step, calculated for the shells Starlink had in
2024.

Each row reads: holding `what` to `allowed` for `days` needs `needs`.
"""

from pathlib import Path

import numpy as np

from walkersim.orbit_history import synchronising
from walkersim.orbit_history.csv_table import Row, write_rows

HEIGHT_m, INCLINATION_deg = 547.44e3, 53.054
"""The shell that the others are compared with."""
SECOND_HEIGHT_m = 539.97e3
"""Of the shell whose planes stand between those of the first."""
OTHER_INCLINATIONS_deg = (53.217, 43.0, 70.0, 97.66)
LOSS_m_per_day = 60.0
"""What drag took from unpushed satellites at 505 km on a quiet day in May 2024."""
DIFFERENCE_IN_LOSS = 0.1


def write_synchronising(output: Path) -> Path:
    """Write the table into a folder."""
    about = "Calculated, not measured: holding 'what' to 'allowed' for 'days' needs 'needs'."
    return write_rows(output / "synchronising.csv", synchronising_rows(), about)


def synchronising_rows() -> list[Row]:
    """Return the rows of the table, all for the shell at 547.4 km and 53.05 degrees."""
    rows = [_matching_row(other_deg) for other_deg in OTHER_INCLINATIONS_deg]
    for what, error_m, degrees_and_days in (
        (
            "planes of two shells",
            synchronising.height_error_for_planes_m,
            ((1, 365),),
        ),
        (
            "satellites at their places along the orbit",
            synchronising.height_error_for_place_m,
            ((0.1, 30), (1, 30), (1, 365)),
        ),
        (
            "a repeating ground track",
            synchronising.height_error_for_track_m,
            ((1, 30), (1, 365)),
        ),
    ):
        for allowed_deg, days in degrees_and_days:
            needs_m = error_m(HEIGHT_m, INCLINATION_deg, allowed_deg, days)
            rows.append(_row(what, allowed_deg, days, f"mean height right to {_metres(needs_m)}"))
    needs_deg = synchronising.inclination_error_for_planes_deg(HEIGHT_m, INCLINATION_deg, 1, 365)
    rows.append(_row("planes of two shells", 1, 365, f"inclination right to {needs_deg:.3f} deg"))
    slip_deg = synchronising.slip_deg_per_day(HEIGHT_m, SECOND_HEIGHT_m, INCLINATION_deg)
    rows.append(
        _row(
            f"satellites at {SECOND_HEIGHT_m / 1000:.1f} km beside those at {HEIGHT_m / 1000:.1f} km",
            "",
            "",
            f"impossible: they run ahead by {slip_deg:.2f} deg per day",
        )
    )
    for what, difference in (("all alike", 1.0), ("10 % unlike", DIFFERENCE_IN_LOSS)):
        per_day_squared = synchronising.place_lost_to_drag_deg(
            HEIGHT_m, INCLINATION_deg, LOSS_m_per_day * difference, 1
        )
        days = float(np.sqrt(1 / per_day_squared))
        against = "a plan without drag" if difference == 1 else "each other"
        rows.append(
            _row(
                f"satellites that lose {LOSS_m_per_day:.0f} m per day, {what}, against {against}",
                1,
                round(days, 1),
                "no push within these days",
            )
        )
    return rows


def _matching_row(other_deg: float) -> Row:
    height_m = float(synchronising.matching_height_m(HEIGHT_m, INCLINATION_deg, other_deg))
    if np.isnan(height_m):
        needs = "impossible: they turn the other way"
    elif height_m < 0:
        needs = "impossible: the height would be inside the Earth"
    else:
        needs = f"height {height_m / 1000:.1f} km"
    return _row(
        f"planes of {other_deg:.3f} deg beside those of {INCLINATION_deg:.3f} deg", 0, "for ever", needs
    )


def _row(what: str, allowed_deg: float | str, days: float | str, needs: str) -> Row:
    return {"what": what, "allowed_deg": allowed_deg, "days": days, "needs": needs}


def _metres(metres: float) -> str:
    return f"{metres:.0f} m" if metres >= 10 else f"{metres:.1f} m"
