"""Which latitudes decide how many satellites a region needs. Two tables, from the rows of `outlines.csv`:

- `edges.csv`: the band's minimum if the band began further north, or ended further south. It shows what the
  narrow ends of a country would be worth at most, if they needed no satellites at all.
- `gap_latitudes.csv`, for each design that saves satellites: its lowest margin in each strip of latitude, in
  the longitudes of the region and in all longitudes. Where the second one is negative, the strip is covered
  only because the tracks lie where they do. If they are moved, the gap comes over the region there.
"""

import math
from collections.abc import Iterator

from walkersim.exact_coverage.region_check import Region, StackOfStrips
from walkersim.orbit_history.csv_table import Row
from walkersim.synthesis.regional.band_minimum import BandSearch
from walkersim.synthesis.regional.tables import design_of, region_of

REGIONS_OF_EDGES = ("Greenland", "The paper's region")
TRACKS_OF_EDGES = ("15/1", "13/1")
FURTHER_NORTH_deg = (0, 1, 2, 4, 6, 8, 10)
FURTHER_SOUTH_deg = (2, 4)
TOLERANCE_deg = 1e-3


def has_edges(row: dict[str, str]) -> bool:
    """Return whether `edges.csv` has rows for a row of `outlines.csv`."""
    return row["region"] in REGIONS_OF_EDGES and row["track"] in TRACKS_OF_EDGES


def edge_rows(row: dict[str, str]) -> Iterator[Row]:
    """Give the rows of `edges.csv` for a row of `outlines.csv`, all at the height of its design."""
    south_deg, north_deg, min_elevation_deg = (
        float(row[name]) for name in ("south_deg", "north_deg", "min_elevation_deg")
    )
    edges_deg = [(south_deg + further, north_deg) for further in FURTHER_NORTH_deg]
    edges_deg += [(south_deg, north_deg - further) for further in FURTHER_SOUTH_deg]
    for latitudes_deg in edges_deg:
        band = Region(latitudes_deg, (-180.0, 180.0), min_elevation_deg)
        minimum = BandSearch(band).at(float(row["orbit_height_km"]) * 1e3)
        yield {
            **{name: row[name] for name in ("region", "min_elevation_deg", "track", "orbit_height_km")},
            "south_deg": round(latitudes_deg[0], 6),
            "north_deg": round(latitudes_deg[1], 6),
            "band_sats": minimum.num_sats,
            "is_proven": minimum.is_proven,
        }


def gap_latitude_rows(row: dict[str, str]) -> Iterator[Row]:
    """Give the rows of `gap_latitudes.csv` for a row of `outlines.csv`, one for each strip."""
    design, region = design_of(row), region_of(row)
    assert isinstance(region, StackOfStrips)
    for strip in region.strips:
        everywhere = Region(strip.latitude_range_deg, (-180.0, 180.0), strip.min_elevation_deg)
        in_region, anywhere = (design.worst_point(part, TOLERANCE_deg) for part in (strip, everywhere))
        yield {
            **{name: row[name] for name in ("region", "min_elevation_deg", "track", "walker")},
            "south_deg": strip.latitude_range_deg[0],
            "north_deg": strip.latitude_range_deg[1],
            "width_deg": round(strip.width_deg, 1),
            "margin_deg": _rounded_down(in_region.lower_bound),
            "margin_at_all_longitudes_deg": _rounded_down(anywhere.lower_bound),
        }


def _rounded_down(angle_rad: float) -> float:
    return math.floor(math.degrees(angle_rad) * 1e3) / 1e3
