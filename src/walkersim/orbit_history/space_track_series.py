"""Reads the public year of element sets: "SpaceTrack-TimeSeries", Figshare article 29067764 (arXiv
2506.13034).

The archive `data.zip` has a CSV file for each of 329 days from 28 April 2024 to 31 March 2025, with one
element set for nearly every catalogued object, and a second file, of the other kind, for seven of them.
`tools/fetch_orbit_history.py` fetches these files. Two kinds differ in the order and the names of their
columns. What their description does not say, found by looking:

- angles are in radians and the mean motion in radians per minute;
- the mean motion is Kozai's, as in the lines themselves: it predicts the next day's place on the orbit to
  0.02 degrees, where Brouwer's would be off by 0.3 (Starlink) to 3 degrees (OneWeb, Iridium);
- some sets hold for a moment days after the file: they are predictions, and are left out here.
"""

import csv
import re
from collections.abc import Callable, Iterator, Sequence
from datetime import datetime
from pathlib import Path

import numpy as np

from walkersim.orbit_history.element_sets import ElementSets, day_number, days_since_1970

MINUTES_PER_DAY = 1440.0


def read_series(folder: Path, name_prefixes: Sequence[str]) -> tuple[ElementSets, dict[int, str]]:
    """Return the element sets of all satellites whose name begins so, and the satellites' names by number."""
    rows, names = [], {}
    for row, numbers in series_rows(
        folder, lambda row: row["Satellite_Name"].startswith(tuple(name_prefixes))
    ):
        rows.append(numbers)
        names[numbers[0]] = row["Satellite_Name"].strip()
    columns = np.array(rows).T
    return ElementSets(columns[0].astype(int), *columns[1:]).in_order(), names


def series_rows(
    folder: Path, is_wanted: Callable[[dict[str, str]], bool]
) -> Iterator[tuple[dict[str, str], list[float]]]:
    """Yield the wanted rows of all daily files, each as text by column name and as numbers.

    The numbers are in the order of the fields of `ElementSets`. Predictions, which hold for a day after their
    file, are left out.
    """
    paths = sorted(folder.glob("*space_track_data.csv"))
    if not paths:
        raise FileNotFoundError(f"{folder} has no file *space_track_data.csv")
    for path in paths:
        if not (dates := re.search(r"(\d{4}-\d{2}-\d{2})_\d{4}-\d{2}-\d{2}_space", path.name)):
            raise ValueError(f"{path} has no dates in its name as full_data_2024-05-10_2024-05-11_space_...")
        end_of_file_day = day_number(dates[1]) + 1
        with path.open(encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file):
                if is_wanted(row) and (numbers := _numbers_in(row))[1] <= end_of_file_day:
                    yield row, numbers


def _numbers_in(row: dict[str, str]) -> list[float]:
    """Return the values of one line of a file, in the order of the fields of `ElementSets`."""
    moment = datetime.fromisoformat(row.get("Timestamp") or row["Epoch"])
    angles_rad = [
        float(row[name])
        for name in ("Inclination", "Right_Ascension_of_Node", "Argument_of_Perigee", "Mean_Anomaly")
    ]
    return [
        int(row["Satellite_Number"]),
        days_since_1970(moment),
        float(row["Mean_Motion"]) * MINUTES_PER_DAY / (2 * np.pi),
        float(row["Eccentricity"]),
        *np.degrees(angles_rad).tolist(),
    ]
