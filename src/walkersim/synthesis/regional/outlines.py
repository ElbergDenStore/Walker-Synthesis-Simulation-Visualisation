"""The outlines of countries, as strips of latitude and as widths.

    python -m walkersim.synthesis.regional.outlines

This writes two tables from the outlines of the website's places (Natural Earth, 1:50 million; Cartopy
downloads them the first time):

- `outline_strips.csv`, beside this file, which `outline` reads: for each region of `OUTLINES` strips of
  `STRIP_deg` of latitude, each as wide as from its westernmost to its easternmost land. So a strip contains
  the land, and the sea between two parts of it. Where a strip has no land it is left out. Only the region up
  to the Pole goes on beyond the land, with the longitudes of its box.
- `data/regional_designs/outline_widths.csv`: how wide the land of `COUNTRIES` is at each latitude. The
  argument that a wide region sees all that its band sees (`walker_search.py`) asks for the width at every
  latitude.
"""

import math
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from walkersim.exact_coverage.region_check import Region, StackOfStrips
from walkersim.orbit_history.csv_table import Row, read_rows, write_rows
from walkersim.synthesis.regional.cases import REGIONS

if TYPE_CHECKING:
    from shapely import Geometry

NORDIC = ("Denmark", "Norway", "Sweden", "Finland", "Aland", "Iceland", "Faroe Islands", "Greenland")
TO_THE_POLE = "Nordic countries to the Pole"
MAIN_ISLANDS = "New Zealand's main islands"
BOXES = REGIONS | {MAIN_ISLANDS: ((-47.3, -34.4), (166.4, 178.6))}
"""Latitudes and longitudes within which an outline is taken. The main islands are New Zealand without the
Auckland and Campbell Islands, which lie 3 to 5 degrees further south. Strips are counted from the southern
edge of the box, so the strips of the two are not the same ones."""
OUTLINES = {
    "Greenland": ("Greenland",),
    TO_THE_POLE: NORDIC,
    "The paper's region": NORDIC,
    "New Zealand": ("New Zealand",),
    MAIN_ISLANDS: ("New Zealand",),
    "Denmark": ("Denmark",),
    "Uganda": ("Uganda",),
    "Indonesia": ("Indonesia",),
}
"""Whose land makes the outline of a region, by the names of Natural Earth (Norway has Svalbard
and Jan Mayen). Land outside the box of the region is left out."""
STRIP_deg = 0.5
STRIPS_TABLE = Path(__file__).with_name("outline_strips.csv")
ABOUT_STRIPS = (
    "One strip of latitude of a region: from its westernmost to its easternmost land, rounded outwards to "
    "0.1 degrees (Natural Earth, 1:50 million). Strips without land are left out. Made by: python -m "
    "walkersim.synthesis.regional.outlines, in the folder of the repository."
)

COUNTRIES = ("Greenland", "Indonesia")
"""Two countries whose boxes are wide enough for the argument, and whose land is not."""
STEP_deg = 0.1
"""From one latitude to the next."""
WIDTHS_TABLE = Path("data/regional_designs/outline_widths.csv")
ABOUT_WIDTHS = (
    "One country at one latitude: degrees of longitude from its westernmost to its easternmost land, and how "
    "many of them are land (Natural Earth, 1:50 million)."
)


def outline(name: str, min_elevation_deg: float) -> StackOfStrips:
    """Return one of `OUTLINES` as a stack of strips."""
    strips = _strips_of(name)
    if not strips:
        raise ValueError(f"no outline is called {name!r}, only {', '.join(OUTLINES)}")
    return StackOfStrips(tuple(Region(*ranges_deg, min_elevation_deg) for ranges_deg in strips))


@lru_cache
def _strips_of(name: str) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Return latitudes and longitudes of the strips of an outline."""
    return [
        ((float(row["south_deg"]), float(row["north_deg"])), (float(row["west_deg"]), float(row["east_deg"])))
        for row in read_rows(STRIPS_TABLE)
        if row["region"] == name
    ]


def strip_rows(name: str) -> list[Row]:
    """Return a row for each strip of an outline, from the south of its box to the north."""
    from shapely.geometry import box

    (south_deg, north_deg), (west_deg, east_deg) = BOXES[name]
    land = land_of(*OUTLINES[name]).intersection(box(west_deg, south_deg, east_deg, north_deg))
    edges = [
        south_deg + number * STRIP_deg for number in range(math.ceil((north_deg - south_deg) / STRIP_deg))
    ]
    rows = []
    for lower, upper in zip(edges, [*edges[1:], north_deg], strict=True):
        in_strip = land.intersection(box(west_deg, lower, east_deg, upper))
        if not in_strip.is_empty:
            first, _, last, _ = in_strip.bounds
            first, last = math.floor(first * 10) / 10, math.ceil(last * 10) / 10
        elif name == TO_THE_POLE and lower >= land.bounds[3]:
            first, last = west_deg, east_deg
        else:
            continue
        rows.append(
            {
                "region": name,
                "south_deg": round(lower, 6),
                "north_deg": round(upper, 6),
                "west_deg": first,
                "east_deg": last,
            }
        )
    return rows


def width_rows(country: str) -> list[Row]:
    """Return a row for each latitude, whole steps of `STEP_deg`, at which a country has land."""
    from shapely.geometry import LineString

    land = land_of(country)
    _, south_deg, _, north_deg = land.bounds
    rows = []
    for step in range(round(south_deg / STEP_deg) - 1, round(north_deg / STEP_deg) + 2):
        latitude_deg = round(step * STEP_deg, 1)
        there = land.intersection(LineString([(-180, latitude_deg), (180, latitude_deg)]))
        if there.length > 0:
            west_deg, _, east_deg, _ = there.bounds
            rows.append(
                {
                    "country": country,
                    "latitude_deg": latitude_deg,
                    "west_to_east_deg": round(east_deg - west_deg, 1),
                    "land_deg": round(there.length, 1),
                }
            )
    return rows


def land_of(*countries: str) -> "Geometry":
    """Return the land of some countries as one shape in degrees of longitude and latitude."""
    from cartopy.io import shapereader
    from shapely.ops import unary_union

    records = list(
        shapereader.Reader(shapereader.natural_earth("50m", "cultural", "admin_0_map_units")).records()
    )
    unknown = set(countries) - {record.attributes["ADMIN"] for record in records}
    if unknown:
        raise ValueError(f"Natural Earth knows no {', '.join(sorted(unknown))}")
    return unary_union([record.geometry for record in records if record.attributes["ADMIN"] in countries])


if __name__ == "__main__":
    write_rows(STRIPS_TABLE, [row for name in OUTLINES for row in strip_rows(name)], ABOUT_STRIPS)
    write_rows(WIDTHS_TABLE, [row for country in COUNTRIES for row in width_rows(country)], ABOUT_WIDTHS)
