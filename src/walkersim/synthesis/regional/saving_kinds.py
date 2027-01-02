"""Where the gaps of a design are that serves a region and not its whole band.

Such a design has gaps, and they pass beside the region. At some latitudes it has none at any longitude.
There it serves the band, and how many satellites the band of just those latitudes needs says how much of
the saving is only that: a shorter band, placed so that it takes the rest of the region with it.
`kinds.csv` has this for each design of a box or an outline that saves satellites. A single place has one
latitude, so the question is empty.
"""

from collections.abc import Iterator
from enum import StrEnum
from itertools import groupby

from walkersim.exact_coverage.region_check import Region
from walkersim.orbit_history.csv_table import Row
from walkersim.synthesis.regional.band_minimum import BandSearch
from walkersim.synthesis.regional.designs import RegionalWalker
from walkersim.synthesis.regional.tables import design_of, is_saving, region_of

STEP_deg = 0.1
"""Height of the strips of latitude that are looked at, each at all longitudes."""
LatitudeRange = tuple[float, float]


class SavingKind(StrEnum):
    """Where the gaps are."""

    AT_AN_END = "at an end"
    """Only at the southern or the northern end of the region, or at both. More than half of its latitudes
    have none."""
    IN_THE_MIDDLE = "in the middle"
    """Also between latitudes that have none."""
    AT_MOST_LATITUDES = "at most latitudes"
    """At half of the latitudes or more, and not in the middle."""


def has_kind(row: dict[str, str]) -> bool:
    """Return whether `kinds.csv` has a row for a stored row: for a saving, but not of a single place."""
    return is_saving(row) and float(row["south_deg"]) < float(row["north_deg"])


def kind_rows(table: str, row: dict[str, str]) -> Iterator[Row]:
    """Give the row of `kinds.csv` for a design."""
    design, region = design_of(row), region_of(table, row)
    min_elevation_deg = region.min_elevation_deg
    without_gap, with_gap = latitudes_by_gap(design, region.latitude_range_deg, min_elevation_deg)
    covered: LatitudeRange | None = max(without_gap, key=_height_deg, default=None)
    band = None
    if covered is not None:
        band = BandSearch(_all_longitudes(covered, min_elevation_deg)).at(design.orbit_height_m)
    yield {
        "table": table,
        **{name: row[name] for name in ("region", "width_deg", "min_elevation_deg", "track")},
        "regional_sats": design.num_sats,
        "band_sats": row["band_sats"],
        "gaps": str(kind_of(without_gap, with_gap)),
        "gap_latitudes_deg": " ".join(f"{south:g}:{north:g}" for south, north in with_gap),
        "covered_from_deg": "" if covered is None else covered[0],
        "covered_to_deg": "" if covered is None else covered[1],
        "band_sats_of_covered": "" if band is None else band.num_sats,
        "is_proven": "" if band is None else band.is_proven,
    }


def latitudes_by_gap(
    design: RegionalWalker, latitudes_deg: LatitudeRange, min_elevation_deg: float
) -> tuple[list[LatitudeRange], list[LatitudeRange]]:
    """Return the ranges of latitude at which a design has no gap at any longitude, and those at which it has
    one somewhere, both from south to north and in strips of `STEP_deg`."""
    south_deg, north_deg = latitudes_deg
    num_strips = max(round((north_deg - south_deg) / STEP_deg), 1)
    edges = [round(south_deg + number * STEP_deg, 6) for number in range(num_strips)] + [north_deg]
    strips = list(zip(edges[:-1], edges[1:], strict=True))

    def is_covered(strip: LatitudeRange) -> bool:
        everywhere = _all_longitudes(strip, min_elevation_deg)
        return design.worst_point(everywhere, tolerance_deg=1.0, stop_at_gap=True).lower_bound >= 0

    ranges: dict[bool, list[LatitudeRange]] = {True: [], False: []}
    for has_none, group in groupby(strips, key=is_covered):
        first, *more = group
        ranges[has_none].append((first[0], more[-1][1] if more else first[1]))
    return ranges[True], ranges[False]


def kind_of(without_gap: list[LatitudeRange], with_gap: list[LatitudeRange]) -> SavingKind:
    """Return where the gaps are, from the two lists of `latitudes_by_gap`."""
    if len(without_gap) > 1:
        return SavingKind.IN_THE_MIDDLE
    if sum(map(_height_deg, without_gap)) > sum(map(_height_deg, with_gap)):
        return SavingKind.AT_AN_END
    return SavingKind.AT_MOST_LATITUDES


def _height_deg(latitudes_deg: LatitudeRange) -> float:
    return latitudes_deg[1] - latitudes_deg[0]


def _all_longitudes(latitudes_deg: LatitudeRange, min_elevation_deg: float) -> Region:
    return Region(latitudes_deg, (-180.0, 180.0), min_elevation_deg)
