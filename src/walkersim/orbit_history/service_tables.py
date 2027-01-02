"""What the systems of `systems.py` serve, calculated from their orbits of today.

`service.csv`: for each system, where the satellite that counts never stands below 10, 20 or 30 degrees.
`service_by_latitude.csv`: how unlike the longitudes of a latitude are, and which of them are served.
`service_map.csv`: the same for every place of a grid. `service_tracks.csv`: the tracks over the ground, of a
large system only that of its first satellite. `low_tracks.csv`: the tracks of two low satellites.
`members_today.csv`: the satellites of each system, and the orbits that the document names beside them.
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from walkersim.constants import EARTH_EXTRA_TURNS_PER_DAY, EARTH_RADIUS_EQUATOR_m
from walkersim.geodesy import ecef_to_geodetic
from walkersim.orbit_history.csv_table import Row, write_rows
from walkersim.orbit_history.daily import wrapped_deg
from walkersim.orbit_history.element_sets import ElementSets, date_text
from walkersim.orbit_history.payloads import Payload
from walkersim.orbit_history.service import (
    GRID_STEP_deg,
    Service,
    delay_ms,
    places_served,
    positions_ecef,
    service_over,
    share_of_earth,
    unevenness,
)
from walkersim.orbit_history.systems import SINGLES, SYSTEMS, System, members_today, turns_per_day

MIN_ELEVATIONS_deg = (10.0, 20.0, 30.0)
SHOWN_LATITUDES_deg = (-60, -40, -20, 0, 20, 40, 60, 70, 80)
SHOWN_MIN_ELEVATION_deg = 20.0
TRACK_STEPS_PER_DAY = 144
MOST_TRACKS = 10


@dataclass(frozen=True)
class LowTrack:
    """A low satellite whose track is drawn, and the part of the Earth over which it is kept."""

    name: str
    days: int
    step_s: float
    latitudes_deg: tuple[float, float] = (-90.0, 90.0)
    longitudes_deg: tuple[float, float] = (-180.0, 180.0)


LOW_TRACKS = (
    LowTrack("TELEOS-2", days=3, step_s=60.0),
    # Around Italy, wider than the map. The whole track of 16 days would fill it.
    LowTrack("CSG-1", days=16, step_s=20.0, latitudes_deg=(32.0, 51.0), longitudes_deg=(0.0, 25.0)),
)


def write_service(today: ElementSets, payloads: dict[int, Payload], output: Path) -> list[Path]:
    """Write the tables. `today` has the latest element set of every satellite."""
    service_rows, latitudes, map_rows, track_rows, members = [], [], [], [], []
    day = float(np.median(today.day))
    for system in SYSTEMS:
        sets = members_today(system, today, payloads)
        service = service_of(system, sets, day)
        names = [payloads[int(number)].name for number in sets.satellite]
        service_rows += _service_rows(system, len(sets), service, date_text(day))
        latitudes += latitude_rows(system.title, service)
        members += _member_rows(system.title, sets, names)
        if system.is_drawn:
            map_rows += _map_rows(system, service)
            track_rows += _track_rows(system, sets, names, day)
    singles = today.select(
        np.array([int(n) in payloads and payloads[int(n)].name in SINGLES for n in today.satellite])
    )
    members += _member_rows("", singles, [payloads[int(number)].name for number in singles.satellite])
    tables = {
        "service": (
            service_rows,
            "Calculated with SGP4 from the orbits of the day: where the satellite that counts (the highest, "
            "or the one that makes up the number needed at once) never stands lower than min_elevation_deg, "
            "over a repeat. South, north, west and east are the outermost places served, not a box.",
        ),
        "service_by_latitude": (
            latitudes,
            "One system at one latitude: mean number of satellites at 10 degrees or higher where fewest and "
            "where most are seen, and how many of the 72 longitudes always have the satellite that counts at "
            "20 degrees or higher. From and to leave out the widest gap between these longitudes only.",
        ),
        "service_map": (
            map_rows,
            "One place and one system: the lowest elevation over a repeat of the satellite that counts, and "
            "the mean number of satellites at 10 degrees or higher.",
        ),
        "service_tracks": (
            track_rows,
            "Places below a satellite every ten minutes, over a repeat of its track.",
        ),
        "low_tracks": (
            _low_track_rows(today, payloads, day),
            "Places below a low satellite over a repeat of its track; of CSG-1 only those around Italy.",
        ),
        "members_today": (
            members,
            "One satellite of a system whose service is calculated, or one named beside them, on that day.",
        ),
    }
    return [write_rows(output / f"{name}.csv", rows, about) for name, (rows, about) in tables.items()]


def service_of(system: System, sets: ElementSets, day: float) -> Service:
    """Return what the satellites of a system give from a day on, over a whole repeat."""
    steps_per_day = 288 if system.days < 7 else 144
    days = day + np.arange(0, _repeat_days(system), 1 / steps_per_day)
    return service_over(positions_ecef(sets, days), system.num_needed)


def _repeat_days(system: System) -> float:
    """Return the length of a repeat in days of 24 hours."""
    return system.days / (1 + EARTH_EXTRA_TURNS_PER_DAY)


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
)


def _service_rows(system: System, num_sats: int, service: Service, date: str) -> list[Row]:
    best = np.unravel_index(service.lowest_elevation_deg.argmax(), service.lowest_elevation_deg.shape)
    common = {
        "system": system.title,
        "date": date,
        "num_sats": num_sats,
        "num_needed": system.num_needed,
        "repeat_days": system.days,
        "best_lowest_elevation_deg": round(float(service.lowest_elevation_deg[best]), 1),
        "best_latitude_deg": service.latitude_deg[best[0]],
        "best_longitude_deg": service.longitude_deg[best[1]],
    }
    return [
        common | {"min_elevation_deg": elevation} | _region_columns(service, elevation)
        for elevation in MIN_ELEVATIONS_deg
    ]


def _region_columns(service: Service, min_elevation_deg: float) -> Row:
    """Return how large the region is, its outermost places, and how far the satellites are."""
    is_served = places_served(service, min_elevation_deg)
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
    )
    return dict(zip(_REGION_COLUMNS, values, strict=True))


def longitude_edges_deg(longitudes_deg: np.ndarray) -> tuple[float, float]:
    """Return the western and the eastern edge of some longitudes of the grid: where the widest stretch
    without any ends and begins. All around is -180 to 180."""
    in_order = np.sort(longitudes_deg)
    gaps = np.diff(in_order, append=in_order[0] + 360)
    widest = int(gaps.argmax())
    if gaps[widest] <= GRID_STEP_deg:
        return -180.0, 180.0
    return float(in_order[(widest + 1) % len(in_order)]), float(in_order[widest])


def latitude_rows(title: str, service: Service) -> list[Row]:
    """Return a row for each shown latitude at which a satellite is ever in view."""
    is_served = places_served(service, SHOWN_MIN_ELEVATION_deg)
    uneven = unevenness(service.mean_in_view)
    rows = []
    for latitude_deg in SHOWN_LATITUDES_deg:
        index = service.latitude_deg.tolist().index(latitude_deg)
        in_view = service.mean_in_view[index]
        if in_view.max() == 0:
            continue
        served_deg = service.longitude_deg[is_served[index]]
        west, east = longitude_edges_deg(served_deg) if len(served_deg) else ("", "")
        rows.append(
            {
                "system": title,
                "latitude_deg": latitude_deg,
                "fewest_in_view": round(float(in_view.min()), 2),
                "most_in_view": round(float(in_view.max()), 2),
                "fewest_over_most": round(float(uneven[index]), 2),
                "num_longitudes_never_in_view": int((in_view == 0).sum()),
                "num_longitudes_served": len(served_deg),
                "served_from_deg": west,
                "served_to_deg": east,
            }
        )
    return rows


def _member_rows(title: str, sets: ElementSets, names: list[str]) -> list[Row]:
    axis_m, turns = sets.semi_major_axis_m(), turns_per_day(sets)
    perigee_km, apogee_km = (
        (axis_m * (1 + sign * sets.eccentricity) - EARTH_RADIUS_EQUATOR_m) / 1000 for sign in (-1, 1)
    )
    return [
        {
            "system": title,
            "name": name,
            "turns_per_day": round(float(turns[index]), 5),
            "perigee_km": round(float(perigee_km[index])),
            "apogee_km": round(float(apogee_km[index])),
            "orbit_height_km": round(float(sets.orbit_height_m()[index]) / 1000, 1),
            "inclination_deg": round(float(sets.inclination_deg[index]), 1),
        }
        for index, name in enumerate(names)
    ]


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


def _track_rows(system: System, sets: ElementSets, names: list[str], day: float) -> list[Row]:
    """Return the track of every satellite of a small system, and of the first one of a large."""
    shown = sets if len(sets) <= MOST_TRACKS else sets.select(np.arange(1))
    duration_days = _repeat_days(system)
    days = day + np.linspace(0, duration_days, round(duration_days * TRACK_STEPS_PER_DAY) + 1)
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
    for track in LOW_TRACKS:
        is_it = [int(n) in payloads and payloads[int(n)].name == track.name for n in today.satellite]
        days = day + np.arange(0, track.days * 86400, track.step_s) / 86400
        latitude, longitude, _ = ecef_to_geodetic(positions_ecef(today.select(np.array(is_it)), days)[:, 0])
        (south, north), (west, east) = track.latitudes_deg, track.longitudes_deg
        is_kept = (latitude >= south) & (latitude <= north) & (longitude >= west) & (longitude <= east)
        rows += [
            {
                "name": track.name,
                "minute": round(float(days[index] - day) * 1440, 2),
                "latitude_deg": round(float(latitude[index]), 2),
                "longitude_deg": round(float(longitude[index]), 2),
            }
            for index in np.flatnonzero(is_kept)
        ]
    return rows
