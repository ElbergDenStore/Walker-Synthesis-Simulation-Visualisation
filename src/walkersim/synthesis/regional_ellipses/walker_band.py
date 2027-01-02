"""The smallest Walker constellations in low orbit for the same regions, to stand beside the ellipses.

They cover the whole band of latitudes of the region (docs/regional_designs.md says why a region narrower than
that saves little). The answers are those of the main search (`synthesis/smallest/`) and proven. Where
thousands of layouts would have to be settled, which takes an hour or more, two proven limits stand instead: a
number below which nothing covers, and one that is enough. The second is the smallest Walker Star of the
street-of-coverage formula, or for a place on the equator a ring above it.
"""

import math
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, replace
from itertools import count

import numpy as np

from walkersim.exact_coverage.exact_check import Design, ZoneRequirement, check_exactly
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.orbit_drift import SECONDS_PER_DAY
from walkersim.geometry.plane_spacing import latitude_nearest_equator_deg
from walkersim.orbit_history.csv_table import Row
from walkersim.propagation import create_propagator, walker_delta_orbits
from walkersim.synthesis.analytical import design_walker_star
from walkersim.synthesis.regional.band_minimum import BandSearch
from walkersim.synthesis.regional_ellipses.cost import satellites_that_serve
from walkersim.synthesis.regional_ellipses.flown import EPOCH
from walkersim.synthesis.regional_ellipses.questions import REGIONS, MIN_ELEVATIONS_deg
from walkersim.synthesis.regional_ellipses.tables import region_columns, region_of
from walkersim.synthesis.smallest.size_bound import fewest_satellites

ORBIT_HEIGHTS_km = (1200.0, 1000.0, 550.0)
LARGEST_BOUND = 160
"""Above this proven lower limit, the search is not run. Just below, it takes some minutes."""

LARGEST_BOUND_ON_EQUATOR = 34
"""The same for a place on the equator. Its best constellation is one ring above the equator, under which all
places and moments are equally bad. That makes every proof slow."""

MOMENTS_IN_USE = 4000


@dataclass(frozen=True)
class BandQuestion:
    """One region and minimum elevation, for every orbit height."""

    name: str
    region: Region


def band_questions() -> Iterator[BandQuestion]:
    """Give every region with every minimum elevation."""
    for elevation_deg in MIN_ELEVATIONS_deg:
        for name, region in REGIONS.items():
            yield BandQuestion(name, replace(region, min_elevation_deg=elevation_deg))


def band_rows(question: BandQuestion) -> list[Row]:
    """Return one row for each orbit height."""
    search = BandSearch(question.region)
    zone = ZoneRequirement(question.region.latitude_range_deg, question.region.min_elevation_deg)
    return [
        region_columns(question.name, question.region)
        | {"orbit_height_km": height_km}
        | _columns(search, zone, height_km * 1e3)
        for height_km in ORBIT_HEIGHTS_km
    ]


def _columns(search: BandSearch, zone: ZoneRequirement, orbit_height_m: float) -> Row:
    """Return the smallest constellation, or the limits between which its size lies."""
    at_least = math.ceil(fewest_satellites(zone, orbit_height_m, (0.0, 180.0)) - 1e-9)
    is_on_equator = zone.latitude_range_deg == (0.0, 0.0)
    if at_least <= (LARGEST_BOUND_ON_EQUATOR if is_on_equator else LARGEST_BOUND):
        minimum = search.at(orbit_height_m)
        design = minimum.design
        return {
            "num_sats": design.num_sats,
            "at_least": design.num_sats if minimum.is_proven else at_least,
            "kind": design.kind,
            "walker": design.walker_notation,
            "inclination_deg": design.inclination_deg,
        }
    known = (_ring if is_on_equator else _smallest_star)(zone, orbit_height_m, at_least)
    return {
        "num_sats": "" if known is None else known.num_planes * known.sats_per_plane,
        "at_least": at_least,
        "kind": "" if known is None else known.kind,
        "walker": "" if known is None else f"{known.num_planes * known.sats_per_plane}/{known.num_planes}",
        "inclination_deg": "" if known is None else known.inclination_deg,
    }


def _smallest_star(zone: ZoneRequirement, orbit_height_m: float, _: int) -> Design | None:
    """Return the Star of the formula, proven to cover the zone, or None if the formula has none."""
    nearest_equator_deg = latitude_nearest_equator_deg(zone.latitude_range_deg)
    found = design_walker_star(orbit_height_m, nearest_equator_deg, zone.min_elevation_deg)
    if found is None:
        return None
    star = Design("star", orbit_height_m, 90.0, found.num_planes, found.sats_per_plane, found.phasing)
    if not check_exactly(star, zone).is_covered:
        raise ArithmeticError(f"the formula's {star} has a gap")
    return star


def _ring(zone: ZoneRequirement, orbit_height_m: float, at_least: int) -> Design:
    """Return the smallest single ring above the equator that is proven to cover it."""
    rings = (Design("delta", orbit_height_m, 0.0, 1, num_sats, 0) for num_sats in count(at_least))
    return next(ring for ring in rings if check_exactly(ring, zone).is_covered)


def in_use_row(walker: Mapping[str, str]) -> Row:
    """Return how much of its time a satellite of a Walker Delta in `walker.csv` serves the region, to stand
    beside `serving_pct` of the other tables.

    From random moments of 30 days, in which the Earth turns under the constellation.
    """
    region = region_of(walker)
    num_sats, num_planes, phasing = map(int, walker["walker"].split("/"))
    orbit_height_m = float(walker["orbit_height_km"]) * 1e3
    orbits = walker_delta_orbits(
        orbit_height_m, float(walker["inclination_deg"]), num_planes, num_sats // num_planes, phasing
    )
    moments_s = np.sort(np.random.default_rng(0).uniform(0, 30 * SECONDS_PER_DAY, MOMENTS_IN_USE))
    positions_m = create_propagator("kepler", orbits, EPOCH).positions_ecef(moments_s)
    share = float(satellites_that_serve(positions_m, region).mean())
    return region_columns(walker["region"], region) | {
        "orbit_height_km": float(walker["orbit_height_km"]),
        "num_sats": num_sats,
        "serving_pct": round(100 * share, 1),
        "serving_at_once": round(num_sats * share, 1),
    }
