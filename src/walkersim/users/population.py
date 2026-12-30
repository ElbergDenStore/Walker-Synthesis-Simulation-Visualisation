"""Users placed where people live, drawn from a population raster.

The raster is a GeoTIFF with the number of people in each cell, on a latitude and longitude grid with north
up. The one used so far is WorldPop 2020, about 1 km per cell and 870 MB, which is not part of the repository:
https://data.worldpop.org/GIS/Population/Global_2000_2020/2020/0_Mosaicked/ppp_2020_1km_Aggregated.tif
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import Window

from walkersim.config import ExcludedBox
from walkersim.numerics import round_half_up
from walkersim.users.excluded import is_excluded
from walkersim.users.types import Users


@dataclass(frozen=True)
class PopulationCells:
    """A rectangle of raster cells: people per cell, and the coordinates of the cell centres."""

    people: np.ndarray
    """`[row, column]`, rows from north to south."""
    latitude_deg: np.ndarray
    """`[row]`"""
    longitude_deg: np.ndarray
    """`[column]`"""
    cell_size_deg: tuple[float, float]
    """Height (latitude) and width (longitude) of a cell."""


@dataclass(frozen=True)
class PopulationUsers:
    """The users drawn from a population raster, and the number of people they stand for."""

    users: Users
    total_population: float


def population_users(
    raster_path: Path | str,
    latitude_range_deg: Sequence[float],
    longitude_range_deg: Sequence[float],
    people_per_ue: float,
    seed: int,
    excluded_boxes: Sequence[ExcludedBox] = (),
) -> PopulationUsers:
    """Draw one user per `people_per_ue` people in the box, with each person equally likely to be drawn.

    A user stands at a random place in its cell. Cells on the edge of the box count as a whole, so a user in
    one can lie outside the box, by less than a cell. Cells whose centre is in one of the `excluded_boxes`
    count as empty.
    """
    cells = read_population(raster_path, latitude_range_deg, longitude_range_deg)
    cells = without_people_in(excluded_boxes, cells)
    total_population = float(cells.people.sum())
    if total_population == 0:
        raise ValueError(f"nobody lives in {latitude_range_deg} x {longitude_range_deg} degrees")
    users = _draw_users(cells, round_half_up(total_population / people_per_ue), seed)
    return PopulationUsers(users, total_population)


def read_population(
    raster_path: Path | str, latitude_range_deg: Sequence[float], longitude_range_deg: Sequence[float]
) -> PopulationCells:
    """Read every cell that lies in the box, wholly or in part. Only this part of the file is read.

    Cells without data (oceans), marked by the file's nodata value, a negative number or NaN, hold 0 people.
    """
    with rasterio.open(raster_path) as raster:
        cell_width_deg, cell_height_deg = raster.res
        north_edge_deg, west_edge_deg = raster.bounds.top, raster.bounds.left
        first_row, end_row = _cells_touched(
            (north_edge_deg - max(latitude_range_deg)) / cell_height_deg,
            (north_edge_deg - min(latitude_range_deg)) / cell_height_deg,
            raster.height,
        )
        first_column, end_column = _cells_touched(
            (min(longitude_range_deg) - west_edge_deg) / cell_width_deg,
            (max(longitude_range_deg) - west_edge_deg) / cell_width_deg,
            raster.width,
        )
        window = Window.from_slices((first_row, end_row), (first_column, end_column))
        people = raster.read(1, window=window, masked=True).filled(0).astype(float)
        people[~(people > 0)] = 0  # written this way round to catch NaN too

    latitude_deg = north_edge_deg - (np.arange(first_row, end_row) + 0.5) * cell_height_deg
    longitude_deg = west_edge_deg + (np.arange(first_column, end_column) + 0.5) * cell_width_deg
    return PopulationCells(people, latitude_deg, longitude_deg, (cell_height_deg, cell_width_deg))


def without_people_in(boxes: Sequence[ExcludedBox], cells: PopulationCells) -> PopulationCells:
    """Return the cells with nobody in those whose centre is in one of the boxes."""
    is_empty = is_excluded(boxes, cells.latitude_deg[:, np.newaxis], cells.longitude_deg)
    return replace(cells, people=np.where(is_empty, 0, cells.people))


def _cells_touched(start: float, end: float, num_cells: int) -> tuple[int, int]:
    """Return the first cell that the interval touches and the one after the last, within the raster.

    `start` and `end` count in cells from the raster's edge. Rounding to a millionth of a cell keeps an
    interval that ends on a cell boundary from touching the next cell through rounding error.
    """
    first_cell = max(math.floor(round(start, 6)), 0)
    end_cell = min(math.ceil(round(end, 6)), num_cells)
    if first_cell >= end_cell:
        raise ValueError("the latitude and longitude ranges lie outside the population raster")
    return first_cell, end_cell


def _draw_users(cells: PopulationCells, num_ues: int, seed: int) -> Users:
    """Choose a cell for each user with a chance proportional to its people, then a place in the cell."""
    random_generator = np.random.default_rng(seed)
    rows, columns = np.nonzero(cells.people)
    people = cells.people[rows, columns]
    chosen = random_generator.choice(len(people), size=num_ues, p=people / people.sum())

    cell_height_deg, cell_width_deg = cells.cell_size_deg
    latitude_offset_deg = random_generator.uniform(-0.5, 0.5, num_ues) * cell_height_deg
    longitude_offset_deg = random_generator.uniform(-0.5, 0.5, num_ues) * cell_width_deg
    return Users(
        latitude_deg=cells.latitude_deg[rows[chosen]] + latitude_offset_deg,
        longitude_deg=cells.longitude_deg[columns[chosen]] + longitude_offset_deg,
    )
