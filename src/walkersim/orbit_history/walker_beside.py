"""`beside_walker.csv`: the satellites of real systems beside a low Walker constellation for the same latitudes.

Each band is one that the system serves today at the elevation given: all around the Earth, or between two
longitudes. Beside it stands the fewest satellites with which a Walker constellation from 1000 km always keeps
one at that elevation at those latitudes, which it then does all around the Earth.
"""

from dataclasses import dataclass
from pathlib import Path

from walkersim.orbit_history.csv_table import read_rows, write_rows

WALKER_HEIGHT_km = 1000


@dataclass(frozen=True)
class Band:
    """Latitudes served at an elevation, and the fewest satellites of a Walker constellation for them."""

    system: str
    south_deg: float
    north_deg: float
    min_elevation_deg: float
    walker_sats: int
    is_fewest: bool = True
    """False where the search ran out of time: then so many are enough, and fewer may be."""
    west_deg: float = -180.0
    east_deg: float = 180.0


BANDS = (
    Band("ASBM", 65.0, 90.0, 20.0, 36),
    Band("Meridian", 40.0, 90.0, 20.0, 82),
    Band("O3b", 0.0, 40.0, 20.0, 75),
    Band("Michibiki", 30.0, 45.0, 50.0, 561, is_fewest=False, west_deg=125.0, east_deg=150.0),
)
"""The counts are proven by `walkersim synthesize numerical`, which is a higher layer than this one. So they are
written down here, and tests/orbit_history/test_real_regional_tables.py asks for the quickest again."""


def write_beside_walker(output: Path) -> list[Path]:
    """Write the table into the folder in which `service.csv` is."""
    num_sats = {row["system"]: int(row["num_sats"]) for row in read_rows(output / "service.csv")}
    rows = [
        {
            "system": band.system,
            "south_deg": band.south_deg,
            "north_deg": band.north_deg,
            "west_deg": band.west_deg,
            "east_deg": band.east_deg,
            "min_elevation_deg": band.min_elevation_deg,
            "num_sats": num_sats[band.system],
            "walker_height_km": WALKER_HEIGHT_km,
            "walker_sats": band.walker_sats,
            "walker_sats_are_fewest": band.is_fewest,
        }
        for band in BANDS
    ]
    about = "A real system, and the fewest satellites of a Walker constellation for the same latitudes."
    return [write_rows(output / "beside_walker.csv", rows, about)]
