"""Which regions, minimum elevations and kinds of orbit docs/regional_ellipses.md reports."""

from collections.abc import Iterator
from dataclasses import dataclass, replace
from typing import NamedTuple

from walkersim.exact_coverage.ellipse_check import EllipseConstellation, LowestElevation, lowest_elevation
from walkersim.exact_coverage.region_check import Region
from walkersim.synthesis.regional.cases import REGIONS as REGIONS_OF_LOW_ORBITS
from walkersim.synthesis.regional_ellipses.best_design import EllipseDesign
from walkersim.synthesis.regional_ellipses.fewest import (
    Undecided,
    after_a_longer_look,
    fewest_satellites,
    never_enough,
)
from walkersim.synthesis.regional_ellipses.geostationary import fewest_geostationary
from walkersim.synthesis.regional_ellipses.orbit_kinds import PERIODS, OrbitKind

MIN_ELEVATIONS_deg = (20.0, 25.0, 40.0, 60.0)

REGIONS = {
    name: Region(*REGIONS_OF_LOW_ORBITS[name], MIN_ELEVATIONS_deg[0])
    for name in (
        "Greenland",
        "Nordic countries to the Pole",
        "The paper's region",
        "New Zealand",
        "Denmark",
        "One place at 55° north",
        "One place at 35° north",
    )
} | {
    "New Zealand": Region((-52.6, -34.4), (165.9, 178.6), MIN_ELEVATIONS_deg[0]),
    "One place on the equator": Region((0.0, 0.0), (10.0, 10.0), MIN_ELEVATIONS_deg[0]),
}
"""Boxes of latitude and longitude, those of docs/regional_designs.md and one place more. New Zealand's begins
0.1 degrees further east than there, where the stored tables were made, and so cuts 0.011 degrees off the
Auckland Islands."""

GEOSTATIONARY = "geostationary"
MOST_SATS_ON_ELLIPSES, MOST_SATS_ON_CIRCLES, MOST_SATS_ON_LOWER_CIRCLES = 6, 16, 12
"""Where a search ends without an answer. The last is for more than four turns a day."""

KINDS = (
    *(OrbitKind(PERIODS[period], "still apogee") for period in ("24 h", "16 h", "12 h", "8 h", "6 h")),
    *(OrbitKind(PERIODS[period], "held apogee") for period in ("24 h", "16 h", "12 h", "8 h")),
    *(OrbitKind(PERIODS[period], "circle") for period in ("24 h", "12 h", "8 h", "6 h", "4 h", "3 h")),
)

WIDTH_LATITUDES_deg = {"35 to 50° north": (35.0, 50.0), "55 to 70° north": (55.0, 70.0)}
WIDTHS_deg = (0.0, 30.0, 60.0, 90.0, 120.0, 180.0)
KINDS_OF_WIDTHS = (
    OrbitKind(PERIODS["24 h"], "circle"),
    *(OrbitKind(PERIODS[period], "still apogee") for period in ("24 h", "16 h", "12 h")),
)
"""For the question what the width of a region costs."""


class Answer(NamedTuple):
    """The fewest satellites of one kind of orbit for one region and minimum elevation."""

    region: Region
    constellation: EllipseConstellation | None
    lowest: LowestElevation | None
    """How high it always keeps a satellite over the region, proven."""
    layout: str
    num_tracks: int
    at_least: int
    """Fewer are proven not to be enough, but for the layouts in `undecided`."""
    undecided: tuple[str, ...]
    """Smaller layouts that were too close to call, each with how high the best orbit found keeps a
    satellite."""


@dataclass(frozen=True)
class Question:
    """One region and one kind of orbit, for all minimum elevations."""

    table: str
    name: str
    region: Region
    kind: OrbitKind | None
    """None for geostationary satellites."""

    @property
    def orbit(self) -> str:
        """The name of the kind of orbit in the tables."""
        return GEOSTATIONARY if self.kind is None else str(self.kind)

    def regions(self) -> list[Region]:
        """Return the region with each minimum elevation, the lowest first."""
        return [replace(self.region, min_elevation_deg=elevation) for elevation in MIN_ELEVATIONS_deg]

    def answers(self) -> Iterator[Answer]:
        """Give the answer for each minimum elevation. What is shown for one holds for all higher ones: a
        smaller constellation that leaves a gap at 20 degrees leaves one at 25."""
        if self.kind is None:
            yield from map(_geostationary, self.regions())
            return
        most = MOST_SATS_ON_ELLIPSES
        if self.kind.shape == "circle":
            most = MOST_SATS_ON_CIRCLES if self.kind.track.turns <= 4 else MOST_SATS_ON_LOWER_CIRCLES
        design: EllipseDesign | None = None
        undecided: tuple[Undecided, ...] = ()
        first_size = 1
        for region in self.regions():
            if design is None or design.lowest.proven_deg < region.min_elevation_deg:
                first_size = max(first_size, never_enough(self.kind, region))
                still_open = [smaller.layout for smaller in undecided]
                found = fewest_satellites(self.kind, region, first_size, most, still_open)
                design, undecided = found.design, found.undecided
                first_size = found.searched_to + (design is None)
            elif undecided:  # at a higher elevation, more is ruled out
                found = after_a_longer_look(self.kind, region, design, undecided)
                design, undecided = found.design, found.undecided
            yield self._answer(region, design, first_size, undecided)

    def _answer(
        self, region: Region, design: EllipseDesign | None, at_least: int, undecided: tuple[Undecided, ...]
    ) -> Answer:
        in_words = tuple(f"{smaller.layout} ({smaller.best_found_deg:.2f})" for smaller in undecided)
        if design is None:
            return Answer(region, None, None, "", 0, at_least, in_words)
        num_tracks = design.layout.num_tracks(self.kind.track)
        return Answer(
            region, design.constellation, design.lowest, str(design.layout), num_tracks, at_least, in_words
        )


def _geostationary(region: Region) -> Answer:
    constellation = fewest_geostationary(region)
    if constellation is None:
        return Answer(region, None, None, "", 0, 0, ())
    lowest = lowest_elevation(constellation, region)
    return Answer(region, constellation, lowest, "", constellation.num_sats, constellation.num_sats, ())


def questions() -> Iterator[Question]:
    """Give all questions, those of the top table first."""
    for kind in (None, *KINDS):
        for name, region in REGIONS.items():
            yield Question("fewest", name, region, kind)
    for name, latitude_range_deg in WIDTH_LATITUDES_deg.items():
        for width_deg in WIDTHS_deg:
            region = Region(latitude_range_deg, (-width_deg / 2, width_deg / 2), MIN_ELEVATIONS_deg[0])
            for kind in (None, *KINDS_OF_WIDTHS):
                yield Question("widths", name, region, kind)
