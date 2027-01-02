"""How few satellites could ever serve a region from a repeating track, whatever their places.

**One place.** A satellite is above the minimum elevation of a place for a share p of the time. The share
depends on the inclination i and on the track: p(i, g), where g is the longitude at which the track crosses
the equator. The place always needs a satellite, so N satellites need a sum of shares of at least 1, and N is
at least 1 / (largest p).

**Several places.** The best track through one place is not the best for another one. Give each place j of the
region a weight w_j, with a sum of 1. The places need the weighted sum of their shares to be at least 1, so

    N >= 1 / max over i and g of (sum over j of w_j p_j(i, g))          for every choice of weights.

The weights that make this largest come from a linear programme. The bound holds for them whether or not the
programme was solved well. Each small range of inclinations has weights of its own. So the bound holds for any
constellation of circular orbits that repeat this track with one inclination, also an irregular one.

If the region is as wide as the distance between two crossings of the track, its places at one latitude see
every track alike. Then the mean over the longitudes is the best choice of weights, and the bound is that of
the whole band: such a region gains no time in view from a track that repeats. In a stack of strips this holds
for the latitudes of each strip that is so wide.

**From a grid to a proof.** i, g and the position along the orbit are taken in cells. A satellite anywhere in
a cell is at most half the cell from its middle, so the footprint is made larger by half a cell for the
inclination and the position, and the longitudes by half a cell of the track. The share is then too large, and
the bound too small, never too large. Cells that could still set the bound are cut in two until that no longer
matters.
"""

import heapq
import math
from typing import NamedTuple

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.margin import ellipsoid_point
from walkersim.exact_coverage.region_check import Area, Region
from walkersim.geometry.repeating_track import RepeatingTrack

NUM_LATITUDES, NUM_LONGITUDES = 5, 5
NUM_LATITUDES_OF_STRIPS = 9
"""The same for a region of several strips."""
CELL_deg = 1.0
"""Width of the first cells of the inclination."""
TRACK_CELLS_PER_CROSSING = 48
POSITIONS_PER_CELL = 4
"""Steps along the orbit in the width of a cell of inclination."""
CELLS_TO_HALVE = 40
"""How often the cell with the smallest bound is cut in two."""
MOST_STEPS_OF_WEIGHTS = 500
"""Where the search for the best weights ends; some tens are usual."""
NARROWEST_CELL_deg = 1 / 8
"""Finer cells would raise the bound by only about one percent more."""


class Cell(NamedTuple):
    """A cell of inclinations. The one with the smallest bound comes first."""

    fewest_sats: float
    """Fewer satellites are never enough with inclinations in this cell. A real number: the smallest whole
    number that is not below it counts."""
    middle_deg: float
    width_deg: float


class ShareBound:
    """Lower bounds of the number of satellites that serve a region from a repeating track."""

    def __init__(self, track: RepeatingTrack, region: Area) -> None:
        self._track, self._places = track, _Places(track, region)
        self.cells = [
            self._cell(float(middle_deg), CELL_deg) for middle_deg in np.arange(CELL_deg / 2, 180, CELL_deg)
        ]
        """From 0 to 180 degrees of inclination, each `CELL_deg` wide."""

    def up_to_height(self, orbit_height_m: float) -> float:
        """Return a number of satellites below which nothing serves the region, for all orbits that repeat
        this track at this height or a lower one. The height grows with the inclination.

        The cells are cut in two where the bound is smallest, which brings it nearer to the best share."""
        cells = [cell for cell in self.cells if self._lowest_height_m(cell) <= orbit_height_m]
        heapq.heapify(cells)
        for _ in range(CELLS_TO_HALVE):
            if not cells or math.isinf(cells[0].fewest_sats) or cells[0].width_deg <= NARROWEST_CELL_deg:
                break
            _, middle_deg, width_deg = heapq.heappop(cells)
            for half_deg in (middle_deg - width_deg / 4, middle_deg + width_deg / 4):
                half = self._cell(half_deg, width_deg / 2)
                if self._lowest_height_m(half) <= orbit_height_m:
                    heapq.heappush(cells, half)
        return cells[0].fewest_sats if cells else math.inf

    def best_inclination_deg(self, first_deg: float, last_deg: float) -> float:
        """Return the middle of the cell with the smallest bound between two inclinations."""
        return min(cell for cell in self.cells if first_deg < cell.middle_deg < last_deg).middle_deg

    def between(self, first_deg: float, last_deg: float) -> float:
        """Return the bound for inclinations between two borders of cells."""
        return min(cell.fewest_sats for cell in self.cells if first_deg < cell.middle_deg < last_deg)

    def _cell(self, middle_deg: float, width_deg: float) -> Cell:
        return Cell(self._places.fewest_sats(middle_deg, width_deg), middle_deg, width_deg)

    def _lowest_height_m(self, cell: Cell) -> float:
        return self._track.orbit_height_m(cell.middle_deg - cell.width_deg / 2)


class _Places:
    """Some places of a region, and the share of the time for which one satellite can serve each of them."""

    def __init__(self, track: RepeatingTrack, region: Area) -> None:
        self._track = track
        num_latitudes = NUM_LATITUDES if len(region.strips) == 1 else NUM_LATITUDES_OF_STRIPS
        latitudes_deg = np.unique(np.linspace(*region.latitude_range_deg, num_latitudes))
        self._strips = [_strip_at(region, latitude_deg) for latitude_deg in latitudes_deg.tolist()]
        latitudes = np.radians(
            [
                np.clip(latitude_deg, *strip.latitude_range_deg)
                for latitude_deg, strip in zip(latitudes_deg, self._strips, strict=True)
            ]
        )
        axis_distance_m, height_m, _ = ellipsoid_point(latitudes)
        self._latitudes = np.arctan2(height_m, axis_distance_m)  # from the Earth's centre
        self._earth_radii_m = np.hypot(axis_distance_m, height_m)
        # Seen from the centre, the vertical is off by the deflection, and the limit of the elevation with it.
        deflection = np.abs(latitudes - self._latitudes)
        self._lowest_elevations = math.radians(region.min_elevation_deg) - deflection - 1e-9

    def fewest_sats(self, inclination_deg: float, cell_deg: float) -> float:
        """Return the bound for inclinations within half a cell of the one given."""
        shares = self._shares(inclination_deg, cell_deg, round(TRACK_CELLS_PER_CROSSING / cell_deg))
        if shares.max(axis=1).min() == 0:
            return math.inf  # no satellite ever comes near enough to some place
        return float(1 / (best_weights(shares) @ shares).max())

    def _shares(self, inclination_deg: float, cell_deg: float, num_cells: int) -> np.ndarray:
        """Return the largest share of the time that a satellite of a cell can have, `[place, cell of the
        track]`. For a latitude at which the region sees all of the track, one row stands for its places, with
        the mean over the track. If all latitudes are so, one cell does: `[place, 1]`."""
        crossing_deg = self._track.crossing_distance_deg
        is_wide = [strip.width_deg >= crossing_deg for strip in self._strips]
        west_deg = self._strips[0].longitude_range_deg[0]
        rows = []
        for number, strip in enumerate(self._strips):
            at_west = self._shares_at(number, inclination_deg, cell_deg, num_cells)
            if is_wide[number]:
                rows.append(np.full((1, 1 if all(is_wide) else num_cells), at_west.mean()))
                continue
            first, last = ((edge - west_deg) * num_cells / crossing_deg for edge in strip.longitude_range_deg)
            rows.append(_seen_further_east(at_west, first, last))
        return np.concatenate(rows)

    def _shares_at(self, number: int, inclination_deg: float, cell_deg: float, num_cells: int) -> np.ndarray:
        """Return the shares `[cell of the track]` for one latitude at the longitude 0."""
        step = math.radians(cell_deg / POSITIONS_PER_CELL)
        along_orbit = np.arange(step / 2, 2 * np.pi, step)
        inclination, half_cell = math.radians(inclination_deg), math.radians(cell_deg / 2)
        latitude = np.arcsin(math.sin(inclination) * np.sin(along_orbit))
        from_node = np.arctan2(math.cos(inclination) * np.sin(along_orbit), np.cos(along_orbit))

        # The height grows with the inclination (`RepeatingTrack`), and with it the footprint.
        highest_m = self._track.orbit_height_m(min(inclination_deg + cell_deg / 2, 180))
        ratio = self._earth_radii_m[number] / (EARTH_RADIUS_EQUATOR_m + highest_m)
        lowest = self._lowest_elevations[number]
        reach = math.acos(ratio * math.cos(lowest)) - lowest + half_cell + step / 2
        half_width = _half_width_of_view(latitude, float(self._latitudes[number]), reach)
        is_near = half_width > 0

        days_per_turn, crossing = self._track.days_per_turn, 2 * np.pi / self._track.turns
        half_width = half_width[is_near] + crossing / num_cells / 2 + days_per_turn * step / 2
        crossings = (np.arange(num_cells) + 0.5) * crossing / num_cells
        longitude = crossings[:, None] + (from_node - days_per_turn * along_orbit)[is_near]
        # In which of its turns the satellite passes near enough: whole numbers k for which
        # |longitude + k crossing| is at most the half width.
        last, first = (half_width - longitude) / crossing, (-half_width - longitude) / crossing
        turns_in_view = np.clip(np.floor(last) - np.ceil(first) + 1, 0, self._track.turns)
        return turns_in_view.sum(axis=1) / len(along_orbit) / self._track.turns


def _strip_at(region: Area, latitude_deg: float) -> Region:
    """Return the strip of a region that holds a latitude, or the nearest one."""

    def distance_deg(strip: Region) -> float:
        south_deg, north_deg = strip.latitude_range_deg
        return max(south_deg - latitude_deg, latitude_deg - north_deg, 0.0)

    return min(region.strips, key=distance_deg)


def _seen_further_east(shares: np.ndarray, first: float, last: float) -> np.ndarray:
    """Return the shares of places from `first` to `last`, `[place, cell of the track]`, from those of the
    place at 0 on the same parallel. Places are counted in cells of the track, to the east.

    A place a whole number of cells further east sees what the first one sees, from a track that is shifted
    by as many cells. If there is no such place between the two, the one at `first` is taken. Its cells lie
    over two cells of the first place, and the larger share of the two is not too small."""
    shifts = np.unique(np.floor(np.linspace(first, last, NUM_LONGITUDES)).astype(int))
    shifts = shifts[shifts >= first]
    if len(shifts):
        return np.stack([np.roll(shares, shift) for shift in shifts])
    below = math.floor(first)
    return np.maximum(np.roll(shares, below), np.roll(shares, below + 1))[None]


def _half_width_of_view(satellite_latitude: np.ndarray, place: float, reach: float) -> np.ndarray:
    """Return how far in longitude a satellite may be from a place to be within `reach` of it: 0 if never,
    half a circle if always. The spherical law of cosines; angles in radians."""
    across = np.cos(satellite_latitude) * math.cos(place)
    needed = math.cos(reach) - np.sin(satellite_latitude) * math.sin(place)
    with np.errstate(divide="ignore", invalid="ignore"):
        cosine = np.where(across > 1e-12, needed / across, np.where(needed <= 0, -1.0, 1.0))
    return np.arccos(np.clip(cosine, -1, 1))


def best_weights(shares: np.ndarray) -> np.ndarray:
    """Return weights of the places, with a sum of 1, for which the largest weighted share of any track is
    smallest, `[place]`. `shares` are `[place, cell of the track]`.

    With y = weights / (largest weighted share), this is the linear programme: the largest sum of y for which
    no cell has a weighted share above 1. It is solved here by the simplex method, which can begin at y = 0
    (Dantzig's rule; Chvatal, Linear Programming, chapters 2 and 3). SciPy's solver leaves a thread running in
    the process, and a later `fork` of a process with threads can hang. If the steps run out, the weights are
    not the best ones, and the bound is still valid.
    """
    num_places, num_cells = shares.shape
    # One row per cell, "what is left up to 1 = 1 - shares . y", and last the row of the sum.
    table = np.zeros((num_cells + 1, num_places + 1))
    table[:-1, :-1], table[:-1, -1], table[-1, :-1] = shares.T, 1, -1
    of_columns, of_rows = np.arange(num_places), num_places + np.arange(num_cells)  # which variable it is
    for _ in range(MOST_STEPS_OF_WEIGHTS):
        column = table[-1, :-1].argmin()
        if table[-1, column] > -1e-12:
            break
        room = np.full(num_cells, np.inf)
        np.divide(table[:-1, -1], table[:-1, column], out=room, where=table[:-1, column] > 1e-12)
        row = room.argmin()
        pivot, old_column = table[row, column], table[:, column].copy()
        new_row = table[row] / pivot
        table -= np.outer(old_column, new_row)
        table[row], table[:, column], table[row, column] = new_row, -old_column / pivot, 1 / pivot
        of_columns[column], of_rows[row] = of_rows[row], of_columns[column]
    weights = np.zeros(num_places + num_cells)
    weights[of_rows] = np.maximum(table[:-1, -1], 0)
    return weights[:num_places] / weights[:num_places].sum()
