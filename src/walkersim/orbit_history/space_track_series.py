"""Reads the public year of element sets: "SpaceTrack-TimeSeries", Figshare article 29067764 (arXiv
2506.13034).

The archive `data.zip` has one CSV file per day, 28 April 2024 to 31 March 2025, with one element set for
nearly every catalogued object. `tools/fetch_orbit_history.py` fetches these files. Two kinds differ in the
order and the names of their columns. What their description does not say, found by looking:

- angles are in radians and the mean motion in radians per minute;
- the mean motion is Kozai's, as in the lines themselves: it predicts the next day's place on the orbit to
  0.02 degrees, where Brouwer's would be off by 0.3 (Starlink) to 3 degrees (OneWeb, Iridium);
- some sets hold for a moment days after the file: they are predictions, and are left out here.
"""

import csv
import re
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

import numpy as np

from walkersim.orbit_history.element_sets import ElementSets, day_number

MINUTES_PER_DAY = 1440.0
UNIX_START = datetime(1970, 1, 1)


def read_series(folder: Path, name_prefixes: Sequence[str]) -> tuple[ElementSets, dict[int, str]]:
    """Return the element sets of all satellites whose name begins so, and the satellites' names by number."""
    rows, names = [], {}
    paths = sorted(folder.glob("*space_track_data.csv"))
    if not paths:
        raise FileNotFoundError(f"{folder} has no file *space_track_data.csv")
    for path in paths:
        if not (dates := re.search(r"(\d{4}-\d{2}-\d{2})_\d{4}-\d{2}-\d{2}_space", path.name)):
            continue
        end_of_file_day = day_number(dates[1]) + 1
        with path.open(encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file):
                if row["Satellite_Name"].startswith(tuple(name_prefixes)):
                    numbers = _numbers_in(row)
                    if numbers[1] <= end_of_file_day:
                        rows.append(numbers)
                        names[numbers[0]] = row["Satellite_Name"].strip()
    columns = np.array(rows).T
    return ElementSets(columns[0].astype(int), *columns[1:]).in_order(), names


def _numbers_in(row: dict[str, str]) -> list[float]:
    """Return the values of one line of a file, in the order of the fields of `ElementSets`."""
    moment = datetime.fromisoformat(row.get("Timestamp") or row["Epoch"])
    angles_rad = [
        float(row[name])
        for name in ("Inclination", "Right_Ascension_of_Node", "Argument_of_Perigee", "Mean_Anomaly")
    ]
    return [
        int(row["Satellite_Number"]),
        (moment - UNIX_START).total_seconds() / 86400,
        float(row["Mean_Motion"]) * MINUTES_PER_DAY / (2 * np.pi),
        float(row["Eccentricity"]),
        *np.degrees(angles_rad).tolist(),
    ]
