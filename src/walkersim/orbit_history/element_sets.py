"""Published element sets, and what their numbers mean.

The numbers are *mean elements*: the orbit without the variation of some kilometres within each turn, averaged
the way SGP4 averages it. They must not be read as the position of the satellite at that moment.

- **Mean motion** is Kozai's: how fast the satellite moves from one perigee to the next, in turns per day. The
  flattened Earth changes that rate a little, so Kepler's third law does not give the height from it directly.
  SGP4 first converts it to Brouwer's mean motion, and `mean_semi_major_axis_m` repeats that.
- **The node** is an angle in the axes of SGP4 (TEME), at the moment of the set. These axes follow the
  Earth's, which move. Their turn about the pole, 0.013 degrees a year, is the same for all nodes. The tilt of
  the equator, 0.0056 degrees a year, is not: it shifts a node by that times cot(i) cos(node). But J2 carries
  a plane around the equator, so the shift changes its sign and does not add up.
  `largest_node_shift_by_axes_deg` is a limit for it: 0.0007 degrees between any two planes of a shell looked
  at here.
- On a nearly round orbit, perigee and mean anomaly are both poorly known, but their sum, the **argument of
  latitude**, is well known. It says where on its orbit the satellite is, counted from the northward crossing
  of the equator.
"""

import csv
from dataclasses import dataclass, fields
from datetime import date, datetime
from pathlib import Path

import numpy as np
from numpy.typing import ArrayLike

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import apogee_drift_deg_per_day, node_drift_deg_per_day

# WGS72, the constants with which two-line elements are made (third_party/sgp4, `getgravconst`)
WGS72_GRAVITATIONAL_PARAMETER_m3_s2 = 3.986008e14
WGS72_EARTH_RADIUS_m = 6_378_135.0
WGS72_J2 = 1.082616e-3

EQUATOR_TILT_deg_per_year = 20.04 / 3600

CELESTRAK_COLUMNS = (
    "MEAN_MOTION",
    "ECCENTRICITY",
    "INCLINATION",
    "RA_OF_ASC_NODE",
    "ARG_OF_PERICENTER",
    "MEAN_ANOMALY",
)
"""In the order of the fields of `ElementSets`."""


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
        # The same set can come from two files that round its time differently. 1e-6 of a day is 86 ms.
        is_new = np.ones(len(order), dtype=bool)
        is_new[1:] = (np.diff(satellite) != 0) | (np.diff(day) > 1e-6)
        return self.select(order[is_new])

    def semi_major_axis_m(self) -> np.ndarray:
        """Return the mean semi-major axis, as SGP4 takes it from the mean motion."""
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


def largest_node_shift_by_axes_deg(orbit_height_m: float, inclination_deg: float) -> float:
    """Return by how much, at most, the tilting of the Earth's equator moves the node of one plane against
    that of another of the same shell, however long one waits.

    The node moves by -n cot(i) cos(node), with n = 20.04 seconds of arc a year (Meeus, Astronomical
    Algorithms, chapter 21), while J2 turns the node at a steady rate. The sum of this swings between -1 and 1
    times n cot(i) / rate. Counted from any day on that is at most twice as much for one plane, and four times
    for two. The nodding of the axis (nutation) is left out; it is about a fifth as fast.
    """
    rate_rad_per_day = np.radians(
        abs(node_drift_deg_per_day(EARTH_RADIUS_EQUATOR_m + orbit_height_m, 0, inclination_deg))
    )
    cotangent = abs(1 / np.tan(np.radians(inclination_deg)))
    return float(4 * EQUATOR_TILT_deg_per_year / 365.25 * cotangent / rate_rad_per_day)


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


def read_celestrak_csv(path: Path) -> ElementSets:
    """Read the element sets of a group as CelesTrak gives them with `FORMAT=csv`.

    Not the older two-line format: it has room for five digits of the catalogue number. Since about July 2026
    new satellites have six, and CelesTrak leaves them out of it without a word.
    """
    with path.open(encoding="utf-8", newline="") as file:
        rows = [
            [
                int(row["NORAD_CAT_ID"]),
                days_since_1970(datetime.fromisoformat(row["EPOCH"])),
                *(float(row[name]) for name in CELESTRAK_COLUMNS),
            ]
            for row in csv.DictReader(file)
        ]
    columns = np.array(rows, dtype=float).T
    return ElementSets(columns[0].astype(int), *columns[1:])


def days_since_1970(moment: datetime) -> float:
    """Return a UTC moment, given without a time zone, in days since 1970-01-01 00:00."""
    return (moment - datetime(1970, 1, 1)).total_seconds() / 86400


def day_number(day: str | date) -> int:
    """Return a date as whole days since 1970-01-01."""
    return int(np.datetime64(day, "D").astype(int))


def date_text(day: float) -> str:
    """Return the date of a day number, as 2024-05-11."""
    return str(np.datetime64(int(day), "D"))
