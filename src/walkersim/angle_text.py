"""How an angle of a design is written in text: a title, a message, a log, a note.

A reader who types the text in again must get the same design. A few digits are not always enough for that:
171 satellites at 770 km cover the region above a minimum elevation of 30 degrees at an inclination of 76.983
degrees, and leave a gap at 76.98. So text states the stored value and rounds nothing.

A table that has no room for this gets its designs from `plotting/stated_design.py`, which rounds an
inclination only as far as the exact check still proves coverage.
"""

import numpy as np


def full_angle(angle_deg: float) -> str:
    """Return the shortest text that reads back as the same number: "77.45454545454545", or "90"."""
    return np.format_float_positional(angle_deg, trim="-")


def angle_in_title(angle_deg: float) -> str:
    """Return an angle with at most two decimals, for the title of a picture that is to be looked at.

    Nobody can read the design back from it. So this is only for a figure whose JSON file holds the design in
    full.
    """
    return full_angle(round(angle_deg, 2))


def latitude_text(latitude_deg: float) -> str:
    """Return a latitude without rounding it: in degrees and minutes if that is exact, else in degrees.

    The edge of the paper's region is 54°35'. Written as 54.6° it would be another region.
    """
    minutes = round(abs(latitude_deg) * 60)
    if abs(minutes - abs(latitude_deg) * 60) > 1e-6:
        return f"{full_angle(latitude_deg)}°"
    sign = "-" if latitude_deg < 0 else ""
    degrees, minutes = divmod(minutes, 60)
    return f"{sign}{degrees}°{minutes:02d}'" if minutes else f"{sign}{degrees}°"
