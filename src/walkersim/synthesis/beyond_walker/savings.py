"""What the irregular designs are worth: orbital planes, height, and SGP4. Each row of `savings.csv` is one
design of `irregular.csv` or `locked.csv`, next to the smallest Walker constellation for its whole band.

A saving is stated against the band at the height of the design and 5 km higher (decision D71 in PLAN.md),
because the band's minimum falls in steps and a design can stand just below one.
"""

import math
from collections.abc import Sequence

from walkersim._core import CircularOrbit
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.region_check import Region
from walkersim.orbit_history.csv_table import Row
from walkersim.synthesis.beyond_walker.flown_check import flown_with_sgp4
from walkersim.synthesis.regional.band_minimum import BandSearch
from walkersim.synthesis.regional.savings import LITTLE_HIGHER_km, height_for_band_m
from walkersim.synthesis.regional.tables import rounded_down


def num_planes(orbits: Sequence[CircularOrbit]) -> int:
    """Return in how many orbital planes the satellites fly, counting nodes that differ by 0.001 degrees."""
    return len({round(math.degrees(orbit.ascending_node_rad), 3) % 360 for orbit in orbits})


def saving_row(name: str, region: Region, track: str, orbits: Sequence[CircularOrbit]) -> Row:
    """Return the row of `savings.csv` for one design."""
    height_m = orbits[0].radius_m - EARTH_RADIUS_EQUATOR_m
    search = BandSearch(region)  # goes from the greatest height downwards
    higher = {km: search.at(height_m + km * 1e3).num_sats for km in sorted(LITTLE_HIGHER_km, reverse=True)}
    band = search.at(height_m)
    enough_at_m = height_for_band_m(region, len(orbits), height_m)
    flown = flown_with_sgp4(orbits, region)
    return {
        "region": name,
        "min_elevation_deg": region.min_elevation_deg,
        "track": track,
        "orbit_height_km": round(height_m / 1e3, 1),
        "sats": len(orbits),
        "planes": num_planes(orbits),
        "band_sats": band.num_sats,
        "band_planes": band.design.num_planes,
        **{f"band_sats_{km}_km_higher": higher[km] for km in LITTLE_HIGHER_km},
        "band_as_few_at_km": round(enough_at_m / 1e3, 1),
        "km_higher": round((enough_at_m - height_m) / 1e3),
        **{
            f"sgp4_spare_deg_day_{day}": rounded_down(spare_deg, 2)
            for day, spare_deg in flown.spare_deg.items()
        },
    }
