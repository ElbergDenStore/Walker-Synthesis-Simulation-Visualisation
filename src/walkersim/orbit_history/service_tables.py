"""What the systems with held tracks serve, calculated from their orbits of today.

`service.csv`: for each system, where the satellite that counts never stands below 10, 20 or 30 degrees.
`service_map.csv`: the same for every place of a grid. `service_tracks.csv`: the tracks over the ground.
`low_tracks.csv`: the tracks of two low satellites, one of them over a part of the Earth only.

The systems are those that the other tables show: `held_systems.csv` in the year, and `ellipses_today.csv`
for those launched since. They are named here so that their satellites of today can be put together. A
satellite belongs if the catalogue calls it operational, its owner and name are those of the system, and its
turns per day are those of the cycle today.
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from walkersim.constants import EARTH_EXTRA_TURNS_PER_DAY
from walkersim.geodesy import ecef_to_geodetic
from walkersim.orbit_history.csv_table import Row, write_rows
from walkersim.orbit_history.daily import wrapped_deg
from walkersim.orbit_history.element_sets import ElementSets, date_text
from walkersim.orbit_history.ground_tracks import SIDEREAL_RATE_deg_per_day
from walkersim.orbit_history.held_tables import system_name
from walkersim.orbit_history.payloads import Payload
from walkersim.orbit_history.service import (
    GRID_STEP_deg,
    Service,
    delay_ms,
    loss_against_1000_km_dB,
    places_served,
    positions_ecef,
    service_over,
    share_of_earth,
    unevenness,
)

MIN_ELEVATIONS_deg = (10.0, 20.0, 30.0)
TURNS_TOLERANCE = 1e-3
"""Share by which the turns per day may differ from the cycle's. At twice a day that is a drift of a third of
a degree a day; satellites that have been given up drift faster."""
TRACK_STEPS_PER_DAY = 144
MOST_TRACKS = 10
LOW_TRACKS = (("TELEOS-2", 3, 60.0, None), ("CSG-1", 16, 20.0, (35.0, 48.0, 5.0, 20.0)))
"""Name, days until the track closes, seconds between two places, and the south, north, west and east edge of
what is kept of it: Italy. A whole track of 16 days would fill the map."""


@dataclass(frozen=True)
class System:
    """Satellites that work together: whose, called what, and after how many turns and days they return."""

    title: str
    owners: tuple[str, ...]
    names: tuple[str, ...]
    """As `system_name` gives them."""
    cycles: tuple[tuple[int, int], ...]
    """Turns and days; with several, the time to look at is that of the longest."""
    num_needed: int = 1
    statuses: str = "+"
    """The catalogue's codes of the satellites that count."""
    is_drawn: bool = True
    """Whether its map and its tracks are stored. One map without features stands for all global systems."""

    @property
    def days(self) -> int:
        return max(days for _, days in self.cycles)


BEIDOU = (("PRC",), ("BEIDOU",))
SYSTEMS = (
    System("Michibiki", ("JPN",), ("QZS",), ((1, 1),)),
    System("Michibiki, four at once", ("JPN",), ("QZS",), ((1, 1),), num_needed=4, is_drawn=False),
    System("NavIC, four at once", ("IND",), ("IRNSS", "NVS"), ((1, 1),), num_needed=4),
    System("BeiDou, 24 hours only, four at once", *BEIDOU, ((1, 1),), num_needed=4),
    System("BeiDou, medium only, four at once", *BEIDOU, ((13, 7),), num_needed=4, is_drawn=False),
    System("BeiDou, all, four at once", *BEIDOU, ((1, 1), (13, 7)), num_needed=4),
    System("GPS, four at once", ("US",), ("NAVSTAR",), ((2, 1),), num_needed=4, is_drawn=False),
    System("GLONASS, four at once", ("CIS",), ("GLONASS",), ((17, 8),), num_needed=4),
    System("Galileo, four at once", ("ESA",), ("GSAT",), ((17, 10),), num_needed=4, is_drawn=False),
    System("ASBM", ("NOR",), ("ASBM",), ((3, 2),)),
    System("Arktika-M", ("CIS",), ("ARKTIKA-M",), ((2, 1),)),
    System("Meridian", ("CIS",), ("MERIDIAN", "MERIDIAN-M"), ((2, 1),), statuses="+P"),
    System("EKS", ("CIS",), ("EKS",), ((2, 1),)),
    System("Shiyan-10 and TJS", ("PRC",), ("SHIYAN", "TJS"), ((2, 1),)),
    System("O3b", ("O3B",), ("O",), ((5, 1),), statuses="+P"),
)
O3B_TURNS_PER_DAY = 4.9828
"""O3b has no track that repeats: over the equator there is only one track. Its satellites are found by the
rate that all of them share."""


def write_service(today: ElementSets, payloads: dict[int, Payload], output: Path) -> list[Path]:
    """Write the three tables. `today` has the latest element set of every satellite."""
    service_rows, map_rows, track_rows = [], [], []
    day = float(np.median(today.day))
    for system in SYSTEMS:
        sets = members_today(system, today, payloads)
        duration = system.days / (1 + EARTH_EXTRA_TURNS_PER_DAY)
        steps_per_day = 288 if system.days < 7 else 144
        days = day + np.arange(0, duration, 1 / steps_per_day)
        service = service_over(positions_ecef(sets, days), system.num_needed)
        names = [payloads[int(number)].name for number in sets.satellite]
        service_rows += _service_rows(system, names, service, date_text(day))
        if system.is_drawn:
            map_rows += _map_rows(system, service)
            track_rows += _track_rows(system, sets, names, day, duration)
    return [
        write_rows(
            output / "service.csv",
            service_rows,
            "Calculated with SGP4 from the orbits of the day: where the satellite that counts (the highest, "
            "or the one that makes up the number needed at once) never stands lower than "
            "min_elevation_deg, over a whole repeat of the tracks.",
        ),
        write_rows(
            output / "service_map.csv",
            map_rows,
            "One place and one system: the lowest elevation over a repeat of the satellite that counts, and "
            "the mean number of satellites at 10 degrees or higher.",
        ),
        write_rows(
            output / "service_tracks.csv",
            track_rows,
            "Places below a satellite every ten minutes, over a repeat of its track.",
        ),
        write_rows(
            output / "low_tracks.csv",
            _low_track_rows(today, payloads, day),
            "Places below a low satellite over a repeat of its track; of CSG-1 only those around Italy.",
        ),
    ]


def members_today(system: System, today: ElementSets, payloads: dict[int, Payload]) -> ElementSets:
    """Return the element sets of the satellites of a system."""
    earth_rate = SIDEREAL_RATE_deg_per_day - today.node_rate_deg_per_day()
    turns_per_day = today.argument_rate_deg_per_day() / earth_rate
    wanted = [turns / days for turns, days in system.cycles]
    if system.title == "O3b":
        wanted = [O3B_TURNS_PER_DAY]
    is_member = np.array(
        [
            (payload := payloads.get(int(number))) is not None
            and payload.owner in system.owners
            and system_name(payload.name) in system.names
            and payload.status in system.statuses
            and any(abs(rate / turns - 1) < TURNS_TOLERANCE for turns in wanted)
            for number, rate in zip(today.satellite, turns_per_day, strict=True)
        ]
    )
    return today.select(is_member)


def _service_rows(system: System, names: list[str], service: Service, date: str) -> list[Row]:
    best = np.unravel_index(service.lowest_elevation_deg.argmax(), service.lowest_elevation_deg.shape)
    common = {
        "system": system.title,
        "date": date,
        "num_sats": len(names),
        "num_needed": system.num_needed,
        "repeat_days": system.days,
        "fewest_over_most_by_longitude": round(unevenness(service), 2),
        "best_lowest_elevation_deg": round(float(service.lowest_elevation_deg[best]), 1),
        "best_latitude_deg": service.latitude_deg[best[0]],
        "best_longitude_deg": service.longitude_deg[best[1]],
    }
    return [
        common
        | {"min_elevation_deg": elevation}
        | _region_columns(service, places_served(service, elevation))
        | {"satellites": "; ".join(names)}
        for elevation in MIN_ELEVATIONS_deg
    ]


def _region_columns(service: Service, is_served: np.ndarray) -> Row:
    """Return how large the region is, its edges, and how far the satellites are."""
    if not is_served.any():
        return dict.fromkeys(_REGION_COLUMNS, "")
    latitudes = service.latitude_deg[is_served.any(axis=1)]
    all_around = service.latitude_deg[is_served.all(axis=1)]
    west, east = longitude_edges_deg(service.longitude_deg[is_served.any(axis=0)])
    range_m = float(np.median(service.middle_range_m[is_served]))
    values = (
        round(100 * share_of_earth(is_served, service.latitude_deg), 1),
        latitudes.min(),
        latitudes.max(),
        west,
        east,
        all_around.min() if len(all_around) else "",
        all_around.max() if len(all_around) else "",
        round(range_m / 1000, -2),
        round(delay_ms(range_m), 1),
        round(loss_against_1000_km_dB(range_m), 1),
    )
    return dict(zip(_REGION_COLUMNS, values, strict=True))


_REGION_COLUMNS = (
    "served_pct_of_earth",
    "south_deg",
    "north_deg",
    "west_deg",
    "east_deg",
    "all_around_south_deg",
    "all_around_north_deg",
    "range_km",
    "delay_ms",
    "loss_against_1000_km_dB",
)


def longitude_edges_deg(longitudes_deg: np.ndarray) -> tuple[float, float]:
    """Return the western and the eastern edge of some longitudes of the grid: where the widest stretch
    without any ends and begins. All around is -180 to 180."""
    in_order = np.sort(longitudes_deg)
    gaps = np.diff(in_order, append=in_order[0] + 360)
    widest = int(gaps.argmax())
    if gaps[widest] <= GRID_STEP_deg:
        return -180.0, 180.0
    return float(in_order[(widest + 1) % len(in_order)]), float(in_order[widest])


def _map_rows(system: System, service: Service) -> list[Row]:
    return [
        {
            "system": system.title,
            "latitude_deg": int(latitude),
            "longitude_deg": int(longitude),
            "lowest_elevation_deg": round(float(service.lowest_elevation_deg[row, column]), 1),
            "mean_in_view": round(float(service.mean_in_view[row, column]), 2),
        }
        for row, latitude in enumerate(service.latitude_deg)
        for column, longitude in enumerate(service.longitude_deg)
    ]


def _track_rows(
    system: System, sets: ElementSets, names: list[str], day: float, duration: float
) -> list[Row]:
    """Return the track of every satellite of a small system, and of the first one of a large."""
    shown = sets if len(sets) <= MOST_TRACKS else sets.select(np.arange(1))
    days = day + np.linspace(0, duration, round(duration * TRACK_STEPS_PER_DAY) + 1)
    latitude, longitude, height_m = ecef_to_geodetic(positions_ecef(shown, days))
    return [
        {
            "system": system.title,
            "name": name,
            "minute": round((moment - day) * 1440),
            "latitude_deg": round(float(latitude[step, number]), 2),
            "longitude_deg": round(float(wrapped_deg(longitude[step, number])), 2),
            "height_km": round(float(height_m[step, number]) / 1000),
        }
        for number, name in enumerate(names[: len(shown)])
        for step, moment in enumerate(days)
    ]


def _low_track_rows(today: ElementSets, payloads: dict[int, Payload], day: float) -> list[Row]:
    rows = []
    for name, num_days, step_s, edges_deg in LOW_TRACKS:
        is_it = [int(n) in payloads and payloads[int(n)].name == name for n in today.satellite]
        days = day + np.arange(0, num_days * 86400, step_s) / 86400
        latitude, longitude, _ = ecef_to_geodetic(positions_ecef(today.select(np.array(is_it)), days)[:, 0])
        is_kept = np.ones(len(days), dtype=bool)
        if edges_deg:
            south, north, west, east = edges_deg
            is_kept = (latitude > south) & (latitude < north) & (longitude > west) & (longitude < east)
        rows += [
            {
                "name": name,
                "minute": round(float(days[index] - day) * 1440, 2),
                "latitude_deg": round(float(latitude[index]), 2),
                "longitude_deg": round(float(longitude[index]), 2),
            }
            for index in np.flatnonzero(is_kept)
        ]
    return rows
