"""The places a visitor can choose, and the latitudes between which each one lies.

The list is data/places.csv, which make_places.py makes from the borders and capitals of Natural Earth. A
constellation covers a band all around the Earth, so of a place only its southernmost and northernmost points
count; latitude_bands.py puts the bands of several places together.

Overseas territories are places of their own: the band of France ends in Corsica, not in French Guiana. A
small part far from the rest, such as Australia's Macquarie Island half way to the Antarctic, is left out too:
it would widen the band by 11 degrees. Each place knows the names of what was left out (`far_parts`), and
these are in the list as well.
"""

import csv
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PLACES_FILE = Path(__file__).parent / "data/places.csv"
SEPARATOR = "; "
"""Between the names in one field of the file."""
AREAS, COUNTRIES, REGIONS, SEAS = GROUPS = (
    "Large areas",
    "Countries and territories",
    "Parts of countries, and landscapes",
    "Seas and oceans",
)
COMMON = "Common choices"
NORDIC = "The Nordic countries up to the North Pole"
OTHER_NAMES = {
    NORDIC: "Scandinavia",
    "Austria": "Österreich",
    "Cabo Verde": "Cape Verde",
    "Czechia": "Czech Republic, Česko",
    "Denmark": "Danmark",
    "East Timor": "Timor-Leste",
    "eSwatini": "Swaziland",
    "Finland": "Suomi",
    "Germany": "Deutschland",
    "Greenland": "Kalaallit Nunaat, Grønland",
    "Iceland": "Ísland",
    "Ivory Coast": "Côte d'Ivoire",
    "Myanmar": "Burma",
    "Netherlands": "Holland, Nederland",
    "Norway": "Norge",
    "Spain": "España",
    "Sweden": "Sverige",
    "Switzerland": "Schweiz, Suisse, Svizzera",
    "Turkey": "Türkiye",
    "United Arab Emirates": "UAE",
    "United Kingdom": "UK, Great Britain",
    "United States of America": "USA, US",
}
"""What people may type for a place beside its name in the list."""
COMMON_PLACES = (
    "The whole Earth",
    NORDIC,
    "Europe without Russia",
    "United States of America",
    "Africa",
    "India",
    "Australia",
    "The tropics",
)
"""What the first page offers before anything is typed: the largest question, and regions that people are
likely to ask for, whose bands differ from each other."""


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
    far_parts: tuple[str, ...] = ()
    """The places in the list that belong to this one but reach beyond its band, largest first."""
    includes: str = ""
    """What the place consists of, where the name does not say it."""
    capitals: tuple[str, ...] = ()
    """Of a country: the towns that lead to it when somebody types them. No other town does."""


@lru_cache(maxsize=1)
def all_places() -> dict[str, Place]:
    """Return the places by name, in the order of the list."""
    with open(PLACES_FILE, newline="", encoding="utf-8") as file:
        rows = csv.DictReader(line for line in file if not line.startswith("#"))
        places = [_place_in(row) for row in rows]
    return {place.name: place for place in places}


def _place_in(row: dict[str, str]) -> Place:
    """Return the place in a row of the file."""
    names = ("south_deg", "north_deg", "view_latitude_deg", "view_longitude_deg")
    several = {name: tuple(filter(None, row[name].split(SEPARATOR))) for name in ("far_parts", "capitals")}
    numbers = {name: float(row[name]) for name in names}
    return Place(row["name"], row["group"], **numbers, **several, includes=row["includes"])


def places_by_group() -> dict[str, list[Place]]:
    """Return the places by the heading under which the list shows them: the common ones first, and then the
    others in the order of `GROUPS`."""
    others = [place for place in all_places().values() if place.name not in COMMON_PLACES]
    by_group = {group: [place for place in others if place.group == group] for group in GROUPS}
    return {COMMON: [all_places()[name] for name in COMMON_PLACES], **by_group}
