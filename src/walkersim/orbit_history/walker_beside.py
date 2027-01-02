"""`beside_walker.csv`: real systems beside a low Walker constellation for the same latitudes.

Each band is one that the system serves today at the elevation given: all around the Earth, or between two
longitudes. Beside it stands the fewest satellites with which a Walker constellation from 1000 km always keeps
one at that elevation at those latitudes, which it then does all around the Earth, and in the south as well.

The distances are those to the highest satellite, from every place of the grid in the band: in the middle of
all places and times, and where it is farthest. Each is compared with its like.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from walkersim.orbit_history.csv_table import Row, write_rows
from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.payloads import Payload
from walkersim.orbit_history.service import Service, delay_ms, loss_against_dB, service_over
from walkersim.orbit_history.service_tables import service_of
from walkersim.orbit_history.systems import SYSTEMS, members_today
from walkersim.propagation import kepler_propagator, walker_delta_orbits

WALKER_HEIGHT_km = 1000
WALKER_EPOCH = datetime(2025, 6, 1, tzinfo=UTC)
SECONDS_PER_DAY = 86400


@dataclass(frozen=True)
class SmallestDelta:
    """The Walker Delta with the fewest satellites, one in each plane, and how many it takes in few planes."""

    num_sats: int
    phasing: int
    inclination_deg: float
    margin_deg: float
    """How much higher than asked the highest satellite stands at the worst moment."""
    in_few_planes: tuple[int, int]
    """Satellites and planes of the design with the fewest planes that the search lists."""


@dataclass(frozen=True)
class Band:
    """Latitudes served at an elevation, and the smallest Walker constellation for them."""

    system: str
    south_deg: float
    north_deg: float
    min_elevation_deg: float
    smallest: SmallestDelta | None
    """None where the search ran out of time."""
    enough_sats: int
    """So many are enough; the fewest, if `smallest` is known."""
    west_deg: float = -180.0
    east_deg: float = 180.0


BANDS = (
    Band("ASBM", 65.0, 90.0, 20.0, SmallestDelta(36, 23, 78.93, 0.244, (38, 2)), 36),
    Band("Meridian", 40.0, 90.0, 20.0, SmallestDelta(82, 19, 75.37, 0.036, (95, 5)), 82),
    Band("O3b", 0.0, 40.0, 20.0, SmallestDelta(75, 27, 34.26, 0.042, (80, 8)), 75),
    Band("Michibiki", 30.0, 45.0, 50.0, None, 561, west_deg=125.0, east_deg=150.0),
)
"""Found and proven by `walkersim synthesize numerical CONFIG --orbit-height-km 1000`, where CONFIG is the
preset `greenland` with the latitudes and the elevation of the band; for Michibiki stopped after
`--max-minutes 6`. That is a higher layer than this one, so its answers are written down here, and
tests/orbit_history/test_real_regional_tables.py asks for the quickest again."""


def write_beside_walker(today: ElementSets, payloads: dict[int, Payload], output: Path) -> list[Path]:
    """Write the table into a folder."""
    about = (
        "A real system, and the fewest satellites of a Walker constellation from 1000 km for the same "
        "latitudes; and the distance to the highest satellite of both."
    )
    return [write_rows(output / "beside_walker.csv", [_row(b, today, payloads) for b in BANDS], about)]


def _row(band: Band, today: ElementSets, payloads: dict[int, Payload]) -> Row:
    system = next(one for one in SYSTEMS if one.title == band.system)
    sets = members_today(system, today, payloads)
    middle_m, farthest_m = _ranges_m(service_of(system, sets, float(np.median(today.day))), band)
    row = {
        "system": band.system,
        "south_deg": band.south_deg,
        "north_deg": band.north_deg,
        "west_deg": band.west_deg,
        "east_deg": band.east_deg,
        "min_elevation_deg": band.min_elevation_deg,
        "num_sats": len(sets),
        "range_km_middle": round(middle_m / 1000),
        "range_km_farthest": round(farthest_m / 1000),
        "delay_ms_middle": round(delay_ms(middle_m), 1),
        "delay_ms_farthest": round(delay_ms(farthest_m), 1),
        "walker_sats": band.enough_sats,
        "walker_sats_are_fewest": band.smallest is not None,
    }
    if band.smallest is None:
        return row | dict.fromkeys(_WALKER_COLUMNS, "")
    low_middle_m, low_farthest_m = _ranges_m(_service_of_walker(band.smallest), band)
    values = (
        band.smallest.margin_deg,
        *band.smallest.in_few_planes,
        round(low_middle_m / 1000),
        round(low_farthest_m / 1000),
        round(delay_ms(low_middle_m), 1),
        round(delay_ms(low_farthest_m), 1),
        round(loss_against_dB(middle_m, low_middle_m), 1),
        round(loss_against_dB(farthest_m, low_farthest_m), 1),
    )
    return row | dict(zip(_WALKER_COLUMNS, values, strict=True))


_WALKER_COLUMNS = (
    "walker_margin_deg",
    "walker_sats_in_few_planes",
    "walker_few_planes",
    "walker_range_km_middle",
    "walker_range_km_farthest",
    "walker_delay_ms_middle",
    "walker_delay_ms_farthest",
    "more_loss_dB_middle",
    "more_loss_dB_farthest",
)


def _service_of_walker(design: SmallestDelta) -> Service:
    orbits = walker_delta_orbits(
        WALKER_HEIGHT_km * 1000, design.inclination_deg, design.num_sats, 1, design.phasing
    )
    seconds = np.arange(0, SECONDS_PER_DAY, 60.0)
    return service_over(kepler_propagator(orbits, WALKER_EPOCH).positions_ecef(seconds), num_needed=1)


def _ranges_m(service: Service, band: Band) -> tuple[float, float]:
    """Return the distance to the highest satellite in the band: in the middle, and at most."""
    latitude_deg, longitude_deg = np.meshgrid(service.latitude_deg, service.longitude_deg, indexing="ij")
    is_in = (latitude_deg >= band.south_deg) & (latitude_deg <= band.north_deg)
    is_in &= (longitude_deg >= band.west_deg) & (longitude_deg <= band.east_deg)
    return float(np.median(service.middle_range_m[is_in])), float(service.farthest_range_m[is_in].max())
