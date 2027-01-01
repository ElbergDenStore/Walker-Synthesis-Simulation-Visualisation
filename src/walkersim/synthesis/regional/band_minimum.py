"""The fewest satellites that cover the whole band of latitudes of a region, at the heights of one track.

It is the answer of the main search (`synthesis/smallest/`), which is proven: every Walker Delta, and every
polar Walker Star whose neighbouring planes are shifted by half a satellite spacing. Those designs serve the
region too, whether or not their track repeats, so no regional answer can be larger.
"""

from typing import NamedTuple

from walkersim.exact_coverage.exact_check import ZoneRequirement
from walkersim.exact_coverage.region_check import Region
from walkersim.synthesis.smallest.found_design import FoundDesign
from walkersim.synthesis.smallest.layouts import STAR_FAMILIES, DeltaFamily
from walkersim.synthesis.smallest.search import FamilySearch


class BandMinimum(NamedTuple):
    """The smallest design for a band at one height."""

    design: FoundDesign
    is_proven: bool
    """Whether every smaller layout was decided."""

    @property
    def num_sats(self) -> int:
        """Satellites of the design."""
        return self.design.num_sats


class BandSearch:
    """The smallest design for the band of a region, at one height after the other, the highest first."""

    def __init__(self, region: Region) -> None:
        zone = ZoneRequirement(region.latitude_range_deg, region.min_elevation_deg)
        families = (DeltaFamily(), STAR_FAMILIES["half-stagger"])
        self._searches = [FamilySearch(zone, family) for family in families]

    def at(self, orbit_height_m: float) -> BandMinimum:
        """Return the smallest design at a height that is not above the last one asked for."""
        smallest = [next(search.designs_at(orbit_height_m), None) for search in self._searches]
        design = min(filter(None, smallest), key=lambda found: found.num_sats)
        return BandMinimum(design, is_proven=not any(search.undecided for search in self._searches))
