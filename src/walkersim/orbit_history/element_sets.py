"""Published element sets, and what their numbers mean.

The numbers are *mean elements*: the orbit without the variation of some kilometres within each turn, averaged
the way SGP4 averages it. They must not be read as the position of the satellite at that moment.

- **Mean motion** is Kozai's: how fast the satellite moves from one perigee to the next, in turns per day. The
  flattened Earth changes that rate a little, so Kepler's third law does not give the height from it directly.
  SGP4 first converts it to Brouwer's mean motion, and `mean_semi_major_axis_m` repeats that.
- **The node** is an angle in the axes of SGP4 (TEME), at the moment of the set. It can be compared between
  moments: the axes move by less than 0.02 degrees in a year, for all satellites alike.
- On a nearly round orbit, perigee and mean anomaly are both poorly known, but their sum, the **argument of
  latitude**, is well known. It says where on its orbit the satellite is, counted from the northward crossing
  of the equator.
"""

from collections.abc import Iterable
from dataclasses import dataclass, fields
from datetime import date

import numpy as np
from numpy.typing import ArrayLike

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import apogee_drift_deg_per_day, node_drift_deg_per_day

# WGS72, the constants with which two-line elements are made (third_party/sgp4, `getgravconst`)
WGS72_GRAVITATIONAL_PARAMETER_m3_s2 = 3.986008e14
WGS72_EARTH_RADIUS_m = 6_378_135.0
WGS72_J2 = 1.082616e-3


@dataclass(frozen=True)
class ElementSets:
    """Many element sets of many satellites; all arrays are `[set]`."""

    satellite: np.ndarray
    """Catalogue number."""
    day: np.ndarray
    """When the set holds, in days since 1970-01-01 00:00 UTC. Whole numbers are midnight."""
    mean_motion_turns_per_day: np.ndarray
    """Kozai's mean motion."""
    eccentricity: np.ndarray
    inclination_deg: np.ndarray
    node_deg: np.ndarray
    argument_of_perigee_deg: np.ndarray
    mean_anomaly_deg: np.ndarray

    def __len__(self) -> int:
        return len(self.satellite)

    def select(self, which: np.ndarray) -> "ElementSets":
        """Return some of the sets, given as a mask or as indices."""
        return ElementSets(**{field.name: getattr(self, field.name)[which] for field in fields(self)})

    def in_order(self) -> "ElementSets":
        """Return the sets sorted by satellite and then by time, each moment of a satellite once."""
        order = np.lexsort((self.day, self.satellite))
        satellite, day = self.satellite[order], self.day[order]
        # Times are published to a millionth of a day or to a millisecond; the same set can come in both.
        is_new = np.ones(len(order), dtype=bool)
        is_new[1:] = (np.diff(satellite) != 0) | (np.diff(day) > 1e-6)
        return self.select(order[is_new])

    def semi_major_axis_m(self) -> np.ndarray:
        return mean_semi_major_axis_m(self.mean_motion_turns_per_day, self.eccentricity, self.inclination_deg)

    def orbit_height_m(self) -> np.ndarray:
        """Return the mean height above the equatorial radius."""
        return self.semi_major_axis_m() - EARTH_RADIUS_EQUATOR_m

    def argument_of_latitude_deg(self) -> np.ndarray:
        """Return the place on the orbit, from the northward crossing of the equator."""
        return (self.argument_of_perigee_deg + self.mean_anomaly_deg) % 360

    def node_rate_deg_per_day(self) -> np.ndarray:
        """Return how fast J2 turns each orbital plane."""
        return node_drift_deg_per_day(self.semi_major_axis_m(), self.eccentricity, self.inclination_deg)

    def argument_rate_deg_per_day(self) -> np.ndarray:
        """Return how fast the argument of latitude grows: from perigee to perigee, and with the perigee."""
        perigee_rate = apogee_drift_deg_per_day(
            self.semi_major_axis_m(), self.eccentricity, self.inclination_deg
        )
        return 360 * self.mean_motion_turns_per_day + perigee_rate


def mean_semi_major_axis_m(
    mean_motion_turns_per_day: ArrayLike, eccentricity: ArrayLike, inclination_deg: ArrayLike
) -> np.ndarray:
    """Return the semi-major axis that SGP4 uses for a published (Kozai) mean motion.

    The steps are those of `initl` in SGP4 (Hoots and Roehrich, Spacetrack Report No. 3, 1980, section 6).
    Without them the height is wrong by up to 2.5 km at 1200 km and 88 degrees.
    """
    kozai_rad_s = np.asarray(mean_motion_turns_per_day) * 2 * np.pi / 86400
    strength = _flattening_strength_m2(eccentricity, inclination_deg)

    first_guess_m = _third_law_axis_m(kozai_rad_s)
    delta = strength / first_guess_m**2
    better_guess_m = first_guess_m * (1 - delta**2 - delta * (1 / 3 + 134 * delta**2 / 81))
    brouwer_rad_s = kozai_rad_s / (1 + strength / better_guess_m**2)
    return _third_law_axis_m(brouwer_rad_s)


def published_mean_motion_turns_per_day(
    semi_major_axis_m: ArrayLike, eccentricity: ArrayLike, inclination_deg: ArrayLike
) -> np.ndarray:
    """Return the mean motion that a published element set would give: the reverse of
    `mean_semi_major_axis_m`."""
    axis_m = np.asarray(semi_major_axis_m)
    brouwer_rad_s = np.sqrt(WGS72_GRAVITATIONAL_PARAMETER_m3_s2 / axis_m**3)
    change = _flattening_strength_m2(eccentricity, inclination_deg) / axis_m**2
    turns_per_day = brouwer_rad_s * (1 + change) * 86400 / (2 * np.pi)
    # SGP4's own steps differ from this by some metres of height; one correction takes them out.
    axis_found_m = mean_semi_major_axis_m(turns_per_day, eccentricity, inclination_deg)
    return turns_per_day * (axis_found_m / axis_m) ** 1.5


def _flattening_strength_m2(eccentricity: ArrayLike, inclination_deg: ArrayLike) -> np.ndarray:
    """Return what, divided by a^2, is the share by which the flattened Earth changes the mean motion."""
    cos_inclination = np.cos(np.radians(inclination_deg))
    roundness = (1 - np.asarray(eccentricity) ** 2) ** 1.5
    return 0.75 * WGS72_J2 * WGS72_EARTH_RADIUS_m**2 * (3 * cos_inclination**2 - 1) / roundness


def _third_law_axis_m(mean_motion_rad_s: np.ndarray) -> np.ndarray:
    return (WGS72_GRAVITATIONAL_PARAMETER_m3_s2 / mean_motion_rad_s**2) ** (1 / 3)


def read_two_line_elements(lines: Iterable[str]) -> ElementSets:
    """Read a two-line element file. Lines with names are skipped."""
    element_lines = [line.rstrip() for line in lines if line.startswith(("1 ", "2 "))]
    rows = [_numbers_in(*pair) for pair in zip(element_lines[::2], element_lines[1::2], strict=True)]
    columns = np.array(rows, dtype=float).reshape(-1, len(fields(ElementSets))).T
    return ElementSets(columns[0].astype(int), *columns[1:])


def _numbers_in(line1: str, line2: str) -> list[float]:
    """Return the values of one element set, in the order of the fields of `ElementSets`."""
    two_digit_year = int(line1[18:20])
    year = two_digit_year + (1900 if two_digit_year >= 57 else 2000)
    day = date(year, 1, 1).toordinal() - date(1970, 1, 1).toordinal() + float(line1[20:32]) - 1
    return [
        int(line1[2:7]),
        day,
        float(line2[52:63]),
        float("0." + line2[26:33]),
        float(line2[8:16]),
        float(line2[17:25]),
        float(line2[34:42]),
        float(line2[43:51]),
    ]


def day_number(day: str | date) -> int:
    """Return a date as whole days since 1970-01-01."""
    return int(np.datetime64(day, "D").astype(int))


def date_text(day: float) -> str:
    """Return the date of a day number, as 2024-05-11."""
    return str(np.datetime64(int(day), "D"))
