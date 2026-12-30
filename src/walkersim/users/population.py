"""Users placed where people live, drawn from a population raster.

The raster is a GeoTIFF with the number of people in each cell, on a latitude and longitude grid with north
up. The one used so far is WorldPop 2020, about 1 km per cell and 870 MB, which is not part of the repository:
https://data.worldpop.org/GIS/Population/Global_2000_2020/2020/0_Mosaicked/ppp_2020_1km_Aggregated.tif

The method is that of MATLAB's generate_population_ues.m.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import Window

from walkersim.users.rounding import round_half_up
from walkersim.users.types import Users

# Users move at random by up to this much in latitude and in longitude, so that users of one cell do not
# share one position. It is a little more than half a WorldPop cell (0.0042 degrees).
MAX_OFFSET_FROM_CELL_CENTER_DEG = 0.006


@dataclass(frozen=True)
class PopulationCells:
    """A rectangle of raster cells: people per cell, and the coordinates of the cell centres."""

    people: np.ndarray
    """`[row, column]`, rows from north to south."""
    latitude_deg: np.ndarray
    """`[row]`"""
    longitude_deg: np.ndarray
    """`[column]`"""


@dataclass(frozen=True)
class PopulationUsers:
    """The users drawn from a population raster, and the number of people they stand for."""

    users: Users
    total_population: float


def population_users(
    raster_path: Path | str,
    latitude_limits_deg: Sequence[float],
    longitude_limits_deg: Sequence[float],
    people_per_ue: float,
    seed: int,
    exclude_canada: bool = True,
) -> PopulationUsers:
    """Draw one user per `people_per_ue` people in the box, with each person equally likely to be drawn.

    A user stands near the centre of its cell, so one in a cell on the edge can lie just outside the box.
    `exclude_canada` leaves out the people that `without_canada` removes.
    """
    cells = read_population(raster_path, latitude_limits_deg, longitude_limits_deg)
    if exclude_canada:
        cells = without_canada(cells)
    total_population = float(cells.people.sum())
    if total_population == 0:
        raise ValueError(f"nobody lives in {latitude_limits_deg} x {longitude_limits_deg} degrees")
    users = _draw_users(cells, round_half_up(total_population / people_per_ue), seed)
    return PopulationUsers(users, total_population)


def read_population(
    raster_path: Path | str, latitude_limits_deg: Sequence[float], longitude_limits_deg: Sequence[float]
) -> PopulationCells:
    """Read every cell that lies in the box, wholly or in part. Only this part of the file is read.

    Cells without data (oceans), marked by the file's nodata value, a negative number or NaN, hold 0 people.
    """
    with rasterio.open(raster_path) as raster:
        cell_width_deg, cell_height_deg = raster.res
        north_edge_deg, west_edge_deg = raster.bounds.top, raster.bounds.left
        first_row, end_row = _cells_touched(
            (north_edge_deg - max(latitude_limits_deg)) / cell_height_deg,
            (north_edge_deg - min(latitude_limits_deg)) / cell_height_deg,
            raster.height,
        )
        first_column, end_column = _cells_touched(
            (min(longitude_limits_deg) - west_edge_deg) / cell_width_deg,
            (max(longitude_limits_deg) - west_edge_deg) / cell_width_deg,
            raster.width,
        )
        window = Window.from_slices((first_row, end_row), (first_column, end_column))
        people = raster.read(1, window=window, masked=True).filled(0).astype(float)
        people[~(people > 0)] = 0  # written this way round to catch NaN too

    latitude_deg = north_edge_deg - (np.arange(first_row, end_row) + 0.5) * cell_height_deg
    longitude_deg = west_edge_deg + (np.arange(first_column, end_column) + 0.5) * cell_width_deg
    return PopulationCells(people, latitude_deg, longitude_deg)


def without_canada(cells: PopulationCells) -> PopulationCells:
    """Return the cells with nobody in Canada, for regions that reach from Greenland to Scandinavia.

    The border is a rough staircase: everything west of 55 degrees west is removed, but north of 75 degrees
    north only what is west of 75 degrees west. This also removes the rest of the Americas west of the line,
    and the west coast of Greenland between about 72 and 75 degrees north.
    """
    border_longitude_deg = np.where(cells.latitude_deg < 75, -55, -75)
    is_removed = cells.longitude_deg < border_longitude_deg[:, np.newaxis]
    return PopulationCells(np.where(is_removed, 0, cells.people), cells.latitude_deg, cells.longitude_deg)


def _cells_touched(start: float, end: float, num_cells: int) -> tuple[int, int]:
    """Return the first cell that the interval touches and the one after the last, within the raster.

    `start` and `end` count in cells from the raster's edge. Rounding to a millionth of a cell keeps an
    interval that ends on a cell boundary from touching the next cell through rounding error.
    """
    first_cell = max(math.floor(round(start, 6)), 0)
    end_cell = min(math.ceil(round(end, 6)), num_cells)
    if first_cell >= end_cell:
        raise ValueError("the latitude and longitude limits lie outside the population raster")
    return first_cell, end_cell


def _draw_users(cells: PopulationCells, num_ues: int, seed: int) -> Users:
    """Choose a cell for each user with a chance proportional to its people, then a place near its centre."""
    random_generator = np.random.default_rng(seed)
    rows, columns = np.nonzero(cells.people)
    people = cells.people[rows, columns]
    chosen = random_generator.choice(len(people), size=num_ues, p=people / people.sum())

    limit_deg = MAX_OFFSET_FROM_CELL_CENTER_DEG
    latitude_offset_deg = random_generator.uniform(-limit_deg, limit_deg, num_ues)
    longitude_offset_deg = random_generator.uniform(-limit_deg, limit_deg, num_ues)
    return Users(
        latitude_deg=cells.latitude_deg[rows[chosen]] + latitude_offset_deg,
        longitude_deg=cells.longitude_deg[columns[chosen]] + longitude_offset_deg,
    )
