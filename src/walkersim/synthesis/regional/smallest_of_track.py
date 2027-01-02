"""The smallest Walker Delta that serves a region from one repeating track, over every inclination.

The other tables compare a design with the band at the *same height*. This asks another question: of all
Deltas on one track, from 0 to 180 degrees of inclination, which has the fewest satellites? On one track a
greater inclination means a greater height, and there fewer satellites do. So the answer is mostly above 90
degrees.

**Designs for the whole band** (`smallest_for_band`). A band sees no difference between the inclinations i and
180 - i, but on the track the second one lies higher. All inclinations are cut into cells. For each there is a
number of satellites below which nothing covers: at first the bound of `share_bound.py`, and then the size of
the smallest Delta at the height of its greatest inclination (`smallest/search.py`). No design of the cell,
flown at its own lower height, can be smaller. The cell with the smallest number is always next. If its design
also covers at its own height, nothing on the track is smaller. If not, the cell is cut in two.

**Designs for the region only** (`smallest_of_track`). As in `walker_search.py`, only layouts on few tracks
can cover the region and not the band. There, in each cell, all sizes below the band's minimum at the lowest
height of the cell were settled. Where the smallest design known has still more satellites than that, the
sizes in between are settled here in the same way.
"""

import heapq
import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import NamedTuple

from walkersim.exact_coverage.exact_check import ZoneRequirement, check_exactly
from walkersim.exact_coverage.region_check import Area, Region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.csv_table import Row
from walkersim.synthesis.regional.band_minimum import BandSearch
from walkersim.synthesis.regional.cases import OnTrack
from walkersim.synthesis.regional.designs import RegionalWalker
from walkersim.synthesis.regional.settle import Inclinations
from walkersim.synthesis.regional.share_bound import ShareBound
from walkersim.synthesis.regional.simulated_check import uncovered_samples
from walkersim.synthesis.regional.tables import design_of, region_of, track_of
from walkersim.synthesis.regional.walker_search import SEARCH_CELL_deg, may_beat_its_band, smallest_in_cell
from walkersim.synthesis.smallest.found_design import FoundDesign
from walkersim.synthesis.smallest.layouts import STAR_FAMILIES, DeltaFamily
from walkersim.synthesis.smallest.search import FamilySearch
from walkersim.synthesis.smallest.size_bound import fewest_satellites

NARROWEST_CELL_deg = 1e-4
"""A cell with a smaller width, from first to last, whose design does not cover at its own height is
undecided."""
FIRST_CELL_deg = 5
"""Width of the first cells. Affects only the speed."""
SIZES_AT_ONCE = 1.1
"""Up to this times the smallest possible size, a cell is searched in one go. If nothing covers, it waits
until no other cell may have a smaller design. Affects only the speed."""


@dataclass(frozen=True)
class TrackMinimum:
    """The smallest design known for one track."""

    design: RegionalWalker
    at_least: int
    """No Walker Delta on the track has fewer satellites. If this is the size of the design, it is proven to
    be the smallest. If it is less, a smaller layout was too close to call."""


class _Cell(NamedTuple):
    """Inclinations from first to last, all on one side of 90 degrees. The cell that may have the fewest
    satellites comes first, of several the narrowest."""

    fewest_sats: int
    """No Delta of the cell covers the band with fewer, not even at the height of the last inclination."""
    width_deg: float
    first_deg: float
    is_met: bool = False
    """Whether a Delta with so many covers at that height."""

    @property
    def last_deg(self) -> float:
        """The greatest inclination, where the track lies highest."""
        return self.first_deg + self.width_deg


def smallest_for_band(track: RepeatingTrack, region: Area) -> TrackMinimum:
    """Return the smallest Delta that covers the whole band of a region from the track."""
    return _BandOnTrack(track, region).smallest()


class _BandOnTrack:
    """The search of `smallest_for_band`."""

    def __init__(self, track: RepeatingTrack, region: Area) -> None:
        self._track = track
        self._zone = ZoneRequirement(region.latitude_range_deg, region.min_elevation_deg)
        everywhere = Region(region.latitude_range_deg, (-180.0, 180.0), region.min_elevation_deg)
        self._share_bound = ShareBound(track, everywhere)
        self._smallest: RegionalWalker | None = None
        """Of those met that cover at their own height."""
        self._fewest_undecided = math.inf
        """Size of the smallest layout that was too close to call."""
        self._open_cells: list[_Cell] = []
        """A heap."""

    def smallest(self) -> TrackMinimum:
        """Return the design that no cell can be better than."""
        for first_deg in range(0, 180, FIRST_CELL_deg):
            self._add(_Cell(1, FIRST_CELL_deg, first_deg))
        while self._open_cells:
            cell = heapq.heappop(self._open_cells)
            if self._smallest is not None and cell.fewest_sats >= self._smallest.num_sats:
                break
            if not cell.is_met:
                heapq.heappush(self._open_cells, self._searched(cell))
            elif cell.width_deg < NARROWEST_CELL_deg:
                self._fewest_undecided = min(self._fewest_undecided, cell.fewest_sats)
            else:
                half_deg = cell.width_deg / 2
                for first_deg in (cell.first_deg, cell.first_deg + half_deg):
                    self._add(_Cell(cell.fewest_sats, half_deg, first_deg))
        if self._smallest is None:
            raise ArithmeticError(f"no Walker Delta on the track {self._track} was found for {self._zone}")
        return TrackMinimum(self._smallest, int(min(self._smallest.num_sats, self._fewest_undecided)))

    def _add(self, cell: _Cell) -> None:
        """Add a cell, unless no satellite can serve the band from it. What one satellite can do there may
        raise its `fewest_sats`."""
        bound = max(
            fewest_satellites(self._zone, self._track.orbit_height_m(cell.last_deg), _as_below_90(cell)),
            self._share_bound.between(math.floor(cell.first_deg), math.ceil(cell.last_deg)),
        )
        if not math.isinf(bound):
            fewest_sats = max(cell.fewest_sats, math.ceil(bound))
            heapq.heappush(self._open_cells, cell._replace(fewest_sats=fewest_sats))

    def _searched(self, cell: _Cell) -> _Cell:
        """Return the cell after a search for its smallest design, from `fewest_sats` upwards."""
        last_size = math.ceil(cell.fewest_sats * SIZES_AT_ONCE)
        if self._smallest is not None:
            last_size = min(last_size, self._smallest.num_sats - 1)
        search = FamilySearch(self._zone, DeltaFamily(_as_below_90(cell)))
        orbit_height_m = self._track.orbit_height_m(cell.last_deg)
        found = search.first_design_between(orbit_height_m, cell.fewest_sats, last_size)
        for layout in search.undecided:
            size = layout.num_planes * layout.sats_per_plane
            self._fewest_undecided = min(self._fewest_undecided, size)
        if found is None:
            return cell._replace(fewest_sats=last_size + 1)
        design = self._as_flown(found, is_mirrored=cell.last_deg > 90)
        if check_exactly(design.as_band_design(), self._zone).is_covered:
            self._smallest = design
        return cell._replace(fewest_sats=found.num_sats, is_met=True)

    def _as_flown(self, found: FoundDesign, is_mirrored: bool) -> RegionalWalker:
        """Return a design at the height at which its own track repeats, or its mirror image: the inclination
        180 - i and the phasing P - F."""
        inclination_deg, phasing = found.inclination_deg, int(found.phasing)
        if is_mirrored:
            inclination_deg, phasing = round(180 - inclination_deg, 9), -phasing % found.num_planes
        numbers = (found.num_planes, found.sats_per_plane, phasing)
        return RegionalWalker(self._track, *numbers, inclination_deg, first_node_deg=0.0)


def _as_below_90(cell: _Cell) -> tuple[float, float]:
    """Return the inclinations of a cell, or those of the mirror images, which cover a band just as well."""
    if cell.last_deg > 90:
        return 180 - cell.last_deg, 180 - cell.first_deg
    return cell.first_deg, cell.last_deg


def smallest_of_track(
    track: RepeatingTrack,
    region: Area,
    bound: ShareBound,
    known: Iterable[RegionalWalker],
    settled_below: Callable[[int], int],
) -> TrackMinimum:
    """Return the smallest Delta that serves the region from the track.

    `known` are designs that serve it. `settled_below` gives for the first inclination of a cell of
    `SEARCH_CELL_deg` a number of satellites below which every layout on few tracks is known to leave a gap in
    that cell, or to be larger than one of the `known`. It must not grow with the inclination, as the band's
    minimum does not.
    """
    of_band = smallest_for_band(track, region)
    if region.narrowest_deg >= track.crossing_distance_deg:
        return of_band
    smallest = min((*known, of_band.design), key=lambda design: design.num_sats)
    at_least = min(of_band.at_least, smallest.num_sats)
    for first_deg in reversed(range(0, 180, SEARCH_CELL_deg)):
        fewest = bound.between(first_deg, first_deg + SEARCH_CELL_deg)
        if fewest >= smallest.num_sats:
            continue
        settled = settled_below(first_deg)
        if settled >= smallest.num_sats:
            break
        cell = Inclinations(first_deg + SEARCH_CELL_deg / 2, SEARCH_CELL_deg / 2)
        sizes = range(max(math.ceil(fewest), settled), smallest.num_sats)
        design, undecided = smallest_in_cell(track, region, cell, sizes, may_beat_its_band(track, region))
        at_least = min([at_least, *(layout.num_sats for layout in undecided)])
        if design is not None:
            smallest, at_least = design, min(at_least, design.num_sats)
    return TrackMinimum(smallest, at_least)


def smallest_row(table: str, row: dict[str, str]) -> Row:
    """Return the row of `smallest_of_track.csv` for a stored row of another table."""
    track, region = track_of(row), region_of(table, row)
    band = BandSearch(region)
    saves_at_most = int(row["walkers_save_at_most"])

    def settled_below(first_deg: int) -> int:
        """In the search of the stored row, each cell was settled from below up to its first design that
        covers, which is at most `saves_at_most` under the band's minimum at the lowest height of the
        cell."""
        return band.at(track.orbit_height_m(first_deg)).num_sats - saves_at_most

    known = [design_of(row)] if row["on_track"] == OnTrack.YES else []
    smallest = smallest_of_track(track, region, ShareBound(track, region), known, settled_below)
    design = smallest.design
    if uncovered_samples(design.orbits, track, region):
        raise ArithmeticError(f"the simulation sees a gap in {design}")
    is_proven = smallest.at_least == design.num_sats and row["num_undecided_layouts"] == "0"
    at_its_height = BandSearch(region).at(design.orbit_height_m)
    zone = ZoneRequirement(region.latitude_range_deg, region.min_elevation_deg)
    star = next(FamilySearch(zone, STAR_FAMILIES["half-stagger"]).designs_at(track.orbit_height_m(90)))
    return {
        "table": table,
        **{name: row[name] for name in ("region", "width_deg", "min_elevation_deg", "track")},
        "smallest_sats": design.num_sats,
        "status": "proven smallest" if is_proven else "smallest found",
        "at_least": smallest.at_least if row["num_undecided_layouts"] == "0" else "",
        "walker": design.walker_notation,
        "inclination_deg": design.inclination_deg,
        "first_node_deg": design.first_node_deg,
        "orbit_height_km": round(design.orbit_height_m / 1e3, 1),
        "serves_whole_band": check_exactly(design.as_band_design(), zone).is_covered,
        "band_sats": at_its_height.num_sats,
        "star_sats_at_90_deg": star.num_sats,
    }
