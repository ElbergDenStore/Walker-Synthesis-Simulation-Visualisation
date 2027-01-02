"""Which latitudes, and which heights, decide how many satellites a region needs. Four tables, from the rows
of `outlines.csv`:

- `edges.csv`: the band's minimum for fewer latitudes, at the height of the row. It shows what the narrow
  ends of a country cost the band, and what a few islands far away from it do.
- `gap_latitudes.csv`, for each design that saves satellites: its lowest margin in each strip of latitude,
  in the longitudes of the region and in all longitudes. Where the second one is negative, the strip is
  covered only because the tracks lie where they do. If they are moved, the gap comes over the region there.
- `kinds.csv`, for each design of a box or an outline that saves satellites: where its gaps are
  (`saving_kinds.py`).
- `steps.csv`, for two such designs: the band's minimum at heights about that of the design.
"""

import math
from collections.abc import Iterator

from walkersim.exact_coverage.region_check import Region
from walkersim.orbit_history.csv_table import Row
from walkersim.synthesis.regional.band_minimum import BandSearch
from walkersim.synthesis.regional.tables import design_of, is_saving, region_of, rounded_down

REGIONS_OF_EDGES = ("Greenland", "The paper's region")
TRACKS_OF_EDGES = ("15/1", "13/1")
SOUTHERN_EDGE_MOVED_NORTH_deg = (0, 1, 2, 4, 6, 8, 10)
NORTHERN_EDGE_MOVED_SOUTH_deg = (2, 4)
WITHOUT_FAR_ENDS_deg = {
    "Greenland": (60.3, 83.6),
    "New Zealand": (-47.3, -34.4),
    "Indonesia": (-10.4, 6.0),
}
"""Latitudes without the end that costs most: Greenland without its tip, New Zealand without the Auckland and
Campbell Islands, Indonesia without Rote and Savu."""
KM_OF_STEPS = {
    ("Greenland", "20.0", "15/1"): [number / 2 for number in range(-10, 41)],
    ("New Zealand's main islands", "25.0", "13/1"): list(range(-20, 91)),
}
"""For two designs, by how many km the heights of `steps.csv` are above that of the design."""
TOLERANCE_deg = 1e-3
"""How far the margins of `gap_latitudes.csv` may be below the true ones."""


def has_edges(row: dict[str, str]) -> bool:
    """Return whether `edges.csv` has rows for a row of `outlines.csv`."""
    is_narrowed = row["region"] in REGIONS_OF_EDGES and row["track"] in TRACKS_OF_EDGES
    return is_narrowed or (row["region"] in WITHOUT_FAR_ENDS_deg and is_saving(row))


def edge_rows(table: str, row: dict[str, str]) -> Iterator[Row]:
    """Give the rows of `edges.csv` for a row of `outlines.csv`, all at the height of its design."""
    south_deg, north_deg = region_of(table, row).latitude_range_deg
    edges_deg = [(south_deg, north_deg)]
    if row["region"] in REGIONS_OF_EDGES and row["track"] in TRACKS_OF_EDGES:
        edges_deg = [(south_deg + further, north_deg) for further in SOUTHERN_EDGE_MOVED_NORTH_deg]
        edges_deg += [(south_deg, north_deg - further) for further in NORTHERN_EDGE_MOVED_SOUTH_deg]
    if is_saving(row) and row["region"] in WITHOUT_FAR_ENDS_deg:
        edges_deg.append(WITHOUT_FAR_ENDS_deg[row["region"]])
    for latitudes_deg in edges_deg:
        minimum = BandSearch(_all_longitudes(latitudes_deg, row)).at(float(row["orbit_height_km"]) * 1e3)
        yield {
            **{name: row[name] for name in ("region", "min_elevation_deg", "track", "orbit_height_km")},
            "south_deg": round(latitudes_deg[0], 6),
            "north_deg": round(latitudes_deg[1], 6),
            "band_sats": minimum.num_sats,
            "is_proven": minimum.is_proven,
        }


def gap_latitude_rows(table: str, row: dict[str, str]) -> Iterator[Row]:
    """Give the rows of `gap_latitudes.csv` for a row of `outlines.csv`, one for each strip."""
    design = design_of(row)
    for strip in region_of(table, row).strips:
        everywhere = _all_longitudes(strip.latitude_range_deg, row)
        in_region, anywhere = (design.worst_point(part, TOLERANCE_deg) for part in (strip, everywhere))
        yield {
            **{name: row[name] for name in ("region", "min_elevation_deg", "track", "walker")},
            "south_deg": strip.latitude_range_deg[0],
            "north_deg": strip.latitude_range_deg[1],
            "width_deg": round(strip.width_deg, 1),
            "margin_deg": rounded_down(math.degrees(in_region.lower_bound), 3),
            "margin_at_all_longitudes_deg": rounded_down(math.degrees(anywhere.lower_bound), 3),
        }


def has_steps(row: dict[str, str]) -> bool:
    """Return whether `steps.csv` has rows for a row of `outlines.csv`."""
    return (row["region"], row["min_elevation_deg"], row["track"]) in KM_OF_STEPS


def step_rows(table: str, row: dict[str, str]) -> Iterator[Row]:
    """Give the rows of `steps.csv` for a row of `outlines.csv`, one for each height, the greatest first."""
    search = BandSearch(region_of(table, row))
    for km_higher in reversed(KM_OF_STEPS[row["region"], row["min_elevation_deg"], row["track"]]):
        orbit_height_m = design_of(row).orbit_height_m + km_higher * 1e3
        yield {
            **{name: row[name] for name in ("region", "min_elevation_deg", "track", "regional_sats")},
            "km_higher": km_higher,
            "orbit_height_km": round(orbit_height_m / 1e3, 2),
            "band_sats": search.at(orbit_height_m).num_sats,
        }


def _all_longitudes(latitudes_deg: tuple[float, float], row: dict[str, str]) -> Region:
    return Region(latitudes_deg, (-180.0, 180.0), float(row["min_elevation_deg"]))
