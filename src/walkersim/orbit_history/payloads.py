"""Every payload in the public catalogue of objects in space, and its element sets through the year.

The catalogue is CelesTrak's `satcat.csv`. It says of each object whether it is a payload, a rocket body or
debris, who owns it, when it was launched, and whether it is known to work. Nothing in the element sets says
that, so this is what removes rocket bodies and debris. Dead satellites are still payloads: see `is_working`.
"""

import csv
from array import array
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.space_track_series import series_rows

WORKING_CODES = frozenset("+PBSX")
"""CelesTrak's codes for operational, partly operational, backup or standby, spare, and extended mission. "-"
is not operational, "D" decayed, and nothing is unknown."""


@dataclass(frozen=True)
class Payload:
    """What the catalogue says of one payload. `status` is as of the day on which the catalogue was read."""

    name: str
    owner: str
    status: str
    launch_date: str

    @property
    def is_working(self) -> bool:
        """Return whether the catalogue calls it working, fully or in part."""
        return self.status in WORKING_CODES


def read_payloads(path: Path) -> dict[int, Payload]:
    """Return the payloads of `satcat.csv` by catalogue number."""
    with path.open(encoding="utf-8", newline="") as file:
        return {
            int(row["NORAD_CAT_ID"]): Payload(
                row["OBJECT_NAME"].strip(), row["OWNER"], row["OPS_STATUS_CODE"], row["LAUNCH_DATE"]
            )
            for row in csv.DictReader(file)
            if row["OBJECT_TYPE"] == "PAY"
        }


def read_payload_series(folder: Path, payloads: dict[int, Payload]) -> ElementSets:
    """Return the element sets of all payloads in the daily files of the public year."""
    numbers = array("d")  # a list of lists would take some gigabytes
    for _, values in series_rows(folder, lambda row: _number_of(row) in payloads):
        numbers.extend(values)
    columns = np.frombuffer(numbers).reshape(-1, 8).T
    return ElementSets(columns[0].astype(int), *columns[1:]).in_order()


def _number_of(row: dict[str, str]) -> int | None:
    """Return the catalogue number, None for the few rows that have something else there."""
    text = row["Satellite_Number"].strip()
    return int(text) if text.isdigit() else None
