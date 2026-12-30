"""The globe of the 3D viewer: a grey-and-white map of land and sea on the WGS84 ellipsoid."""

from pathlib import Path

import numpy as np
import pyvista as pv
from cartopy.io import shapereader
from PIL import Image, ImageDraw
from shapely.geometry import LinearRing
from shapely.geometry.base import BaseGeometry

from walkersim.constants import EARTH_FLATTENING, EARTH_RADIUS_EQUATOR_m
from walkersim.geodesy import geodetic_to_ecef

MAP_FOLDER = Path(__file__).parent / "data/natural_earth"
INCLUDED_MAP = "110m"

LAND_COLOR = "#D5D2CA"
SEA_COLOR = "#F1F5F8"

MAP_SIZE_PX = (8192, 4096)  # 5 km per pixel at the equator; visible as steps in a very close view

# The globe is drawn 0.05 % (3 km) too small, so that lines on the ground lie clear of its flat facets.
GLOBE_SCALE = 0.9995


def globe_mesh() -> pv.StructuredGrid:
    """Return the ellipsoid as a grid, with the coordinates that put a longitude-latitude map on it."""
    longitude_deg, latitude_deg = np.meshgrid(np.linspace(-180, 180, 361), np.linspace(-90, 90, 181))
    equator_m = EARTH_RADIUS_EQUATOR_m * GLOBE_SCALE
    latitude_rad, longitude_rad = np.radians(latitude_deg), np.radians(longitude_deg)

    # The parametric latitude of an ellipsoid is not quite the geodetic one of the map.
    parametric_rad = np.arctan((1 - EARTH_FLATTENING) * np.tan(latitude_rad))
    globe = pv.StructuredGrid(
        equator_m * np.cos(parametric_rad) * np.cos(longitude_rad),
        equator_m * np.cos(parametric_rad) * np.sin(longitude_rad),
        equator_m * (1 - EARTH_FLATTENING) * np.sin(parametric_rad),
    )
    map_position = np.stack([(longitude_deg + 180) / 360, (latitude_deg + 90) / 180], axis=-1)
    globe.active_texture_coordinates = map_position.reshape(-1, 2, order="F")
    return globe


def land_map(resolution: str) -> pv.Texture:
    """Return a map with land and sea in two colours, longitude to the right and latitude upwards."""
    image = Image.new("RGB", MAP_SIZE_PX, SEA_COLOR)
    draw = ImageDraw.Draw(image)
    for shape in _natural_earth("land", resolution):
        for polygon in getattr(shape, "geoms", [shape]):
            draw.polygon(_map_pixels(polygon.exterior), fill=LAND_COLOR)
            for lake in polygon.interiors:
                draw.polygon(_map_pixels(lake), fill=SEA_COLOR)
    return pv.Texture(np.asarray(image))


def coastlines(resolution: str) -> list[np.ndarray]:
    """Return each coastline as positions on the ground, `[point, xyz]` in metres."""
    lines = []
    for shape in _natural_earth("coastline", resolution):
        for line in getattr(shape, "geoms", [shape]):
            longitude_deg, latitude_deg = np.asarray(line.coords).T[:2]
            lines.append(geodetic_to_ecef(latitude_deg, longitude_deg))
    return lines


def _natural_earth(layer: str, resolution: str) -> list[BaseGeometry]:
    """Return the shapes of a Natural Earth layer. Cartopy downloads and keeps the finer maps, 50m and 10m."""
    if resolution == INCLUDED_MAP:
        path = MAP_FOLDER / f"ne_{resolution}_{layer}.shp"
    else:
        path = shapereader.natural_earth(resolution, "physical", layer)
    return list(shapereader.Reader(path).geometries())


def _map_pixels(ring: LinearRing) -> list[tuple[float, float]]:
    """Return the corners of an outline as column and row in the map, whose first row is the North Pole."""
    width_px, height_px = MAP_SIZE_PX
    longitude_deg, latitude_deg = np.asarray(ring.coords).T[:2]
    columns = (longitude_deg + 180) / 360 * width_px
    rows = (90 - latitude_deg) / 180 * height_px
    return list(zip(columns.tolist(), rows.tolist(), strict=True))
