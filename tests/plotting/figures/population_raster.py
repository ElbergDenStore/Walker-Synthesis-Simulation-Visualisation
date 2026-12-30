"""A small GeoTIFF in place of the WorldPop raster, which is too large for the repository."""

from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin

CELL_DEG = 1 / 120
NO_DATA = -99999.0


def write_population_raster(path: Path, people_per_cell: float) -> Path:
    """Write cells of WorldPop's size over 56 to 58 N, 7 to 11 E, with sea (no data) west of 8 E."""
    people = np.full((240, 480), people_per_cell, dtype=np.float32)
    people[:, :120] = NO_DATA
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=240,
        width=480,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        nodata=NO_DATA,
        transform=from_origin(7, 58, CELL_DEG, CELL_DEG),
    ) as raster:
        raster.write(people, 1)
    return path
