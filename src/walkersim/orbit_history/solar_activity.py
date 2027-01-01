"""The record of the Sun and of the Earth's magnetic field, per day: `SW-All.csv` of CelesTrak.

- **F10.7** is how strongly the Sun shines at a wavelength of 10.7 cm, in solar flux units. It stands for the
  ultraviolet light that heats the upper air, makes it swell, and so slows satellites. 70 is a quiet Sun,
  above 200 a very active one.
- **Ap** says how much the Earth's magnetic field is disturbed, averaged over a day, from 0 to 400. A storm
  heats the upper air within hours.
"""

import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from walkersim.orbit_history.element_sets import day_number

MEASURED_KINDS = ("OBS", "INT")
"""Observed, and filled in between observed days. Predictions follow them in the record: PRD and PRM."""


@dataclass(frozen=True)
class SolarActivity:
    """F10.7 and Ap of the UTC days that begin at `day` (days since 1970-01-01), all `[day]`."""

    day: np.ndarray
    f107_sfu: np.ndarray
    ap: np.ndarray


def read_solar_activity(path: Path, days: np.ndarray) -> SolarActivity:
    """Return the observed values for `days`. A day without one, also one that is only predicted, raises
    KeyError."""
    with path.open(encoding="utf-8", newline="") as file:
        by_day = {
            day_number(row["DATE"]): row
            for row in csv.DictReader(file)
            if row["F10.7_DATA_TYPE"] in MEASURED_KINDS
        }
    rows = [by_day[int(day)] for day in days]
    return SolarActivity(
        np.asarray(days),
        np.array([float(row["F10.7_OBS"]) for row in rows]),
        np.array([float(row["AP_AVG"]) for row in rows]),
    )
