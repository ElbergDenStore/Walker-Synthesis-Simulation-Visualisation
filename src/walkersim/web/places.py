"""The places a visitor can choose, and the latitudes between which each one lies.

The list is data/places.csv, made from the borders of Natural Earth (1:50 million) by

    python -m walkersim.web.places

A constellation covers a band of latitudes all around the Earth, so of a place only its southernmost and
northernmost points count. Overseas territories are places of their own: the band of France ends in Corsica,
not in French Guiana. A small part far from the rest, such as Australia's Macquarie Island half way to the
Antarctic, is left out: it would widen the band by 11 degrees.
"""

import csv
import math
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

PLACES_FILE = Path(__file__).parent / "data/places.csv"
SMALL_SHARE, FAR_AWAY_DEG = 1e-3, 5.0
"""A part with less than this share of the area and more than this many degrees of latitude from the rest is
left out."""
POLAR_CIRCLE_DEG = 66.6
TROPIC_DEG = 23.4
AREAS, COUNTRIES = "Large areas", "Countries and territories"
KINDS_OF_COUNTRY = ("Sovereign country", "Country", "Geo unit", "Dependency", "Disputed")


@dataclass(frozen=True)
class Place:
    """A place in the list."""

    name: str
    group: str
    south_deg: float
    north_deg: float
    """The band of latitudes, rounded outwards to a tenth of a degree."""
    view_latitude_deg: float
    view_longitude_deg: float
    """Where to look at when the globe is drawn."""


@lru_cache(maxsize=1)
def all_places() -> dict[str, Place]:
    """Return the places by name, in the order of the list."""
    with open(PLACES_FILE, newline="", encoding="utf-8") as file:
        rows = csv.DictReader(line for line in file if not line.startswith("#"))
        places = [
            Place(row["name"], row["group"], *(float(row[name]) for name in list(row)[2:])) for row in rows
        ]
    return {place.name: place for place in places}


def view_point_of(name: str | None) -> tuple[float, float] | None:
    """Return the latitude and longitude to look at for a place, or None if no place was chosen."""
    place = all_places().get(name or "")
    return None if place is None else (place.view_latitude_deg, place.view_longitude_deg)


def make_places_file() -> None:
    """Write data/places.csv. Cartopy downloads the borders the first time."""
    from cartopy.io import shapereader

    records = list(
        shapereader.Reader(shapereader.natural_earth("50m", "cultural", "admin_0_map_units")).records()
    )
    countries = _countries(records)
    areas = [
        Place("The whole Earth", AREAS, -90, 90, 20, 10),
        Place("The Arctic, from the polar circle", AREAS, POLAR_CIRCLE_DEG, 90, 80, 0),
        Place("The tropics", AREAS, -TROPIC_DEG, TROPIC_DEG, 0, 20),
        *_continents(records),
    ]
    with open(PLACES_FILE, "w", newline="", encoding="utf-8") as file:
        file.write(
            "# Made by: python -m walkersim.web.places, from Natural Earth 1:50 million (public domain)\n"
        )
        writer = csv.DictWriter(file, list(asdict(areas[0])), lineterminator="\n")
        writer.writeheader()
        writer.writerows(asdict(place) for place in [*areas, *countries])


def _countries(records: Iterable[Any]) -> list[Place]:
    """Return a place per country and per territory far from its country.

    Natural Earth splits some countries into units, such as England and Wales. Units on the continent where
    most of the country lies are put together again; the others keep their own name.
    """
    units: dict[str, dict[str, list[Any]]] = defaultdict(lambda: defaultdict(list))
    for record in records:
        facts = record.attributes
        if facts["TYPE"] in KINDS_OF_COUNTRY:
            is_apart = facts["TYPE"] in ("Dependency", "Disputed")
            part = facts["GEOUNIT"] if is_apart else facts["CONTINENT"]
            units[facts["ADMIN"]][part].append(record)
    places = {}
    for country, parts in units.items():
        homeland = max(parts, key=lambda part: sum(record.geometry.area for record in parts[part]))
        for part, records_of_part in parts.items():
            if part == homeland:
                places[country] = _place(country, records_of_part)
            else:
                for record in records_of_part:
                    name = record.attributes["GEOUNIT"]
                    places.setdefault(name, _place(name, [record]))
    return [places[name] for name in sorted(places, key=_sorting_key)]


def _sorting_key(name: str) -> str:
    return name.replace("Å", "A").replace("Ç", "C").replace("São", "Sao").lower()


def _continents(records: Iterable[Any]) -> list[Place]:
    names = ("Africa", "Asia", "Europe", "North America", "Oceania", "South America")
    members: dict[str, list[Any]] = defaultdict(list)
    for record in records:
        facts = record.attributes
        if facts["ADMIN"] != "Russia" and facts["TYPE"] != "Dependency":
            members[facts["CONTINENT"]].append(record)
    called = {name: name for name in names} | {
        "Europe": "Europe without Russia",
        "Asia": "Asia without Russia",
    }
    return [_place(called[name], members[name], AREAS) for name in names]


def _place(name: str, records: list[Any], group: str = COUNTRIES) -> Place:
    parts = [part for record in records for part in getattr(record.geometry, "geoms", [record.geometry])]
    south_deg, north_deg = _band(parts)
    largest = max(records, key=lambda record: record.geometry.area).attributes
    return Place(
        name,
        group,
        south_deg=math.floor(south_deg * 10) / 10,
        north_deg=math.ceil(north_deg * 10) / 10,
        view_latitude_deg=round(largest["LABEL_Y"], 1),
        view_longitude_deg=round(largest["LABEL_X"], 1),
    )


def _band(parts: list[Any]) -> tuple[float, float]:
    """Return the southernmost and northernmost latitude of the parts that count."""
    total_area = sum(map(_true_area, parts))
    large = [part.bounds for part in parts if _true_area(part) >= SMALL_SHARE * total_area]
    south_deg, north_deg = min(bound[1] for bound in large), max(bound[3] for bound in large)
    near = [
        part.bounds
        for part in parts
        if part.bounds[1] >= south_deg - FAR_AWAY_DEG and part.bounds[3] <= north_deg + FAR_AWAY_DEG
    ]
    return min(bound[1] for bound in near), max(bound[3] for bound in near)


def _true_area(polygon: Any) -> float:
    """Return the area of a polygon in degrees, corrected for the meridians that converge to the poles."""
    _, south, _, north = polygon.bounds
    return polygon.area * math.cos(math.radians((south + north) / 2))


if __name__ == "__main__":
    make_places_file()
