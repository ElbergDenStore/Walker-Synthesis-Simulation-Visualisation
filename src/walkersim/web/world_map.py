"""The map of the world on the first page: Natural Earth's land, which comes with the package, as an SVG path.

The coordinates in the picture are degrees: x is the longitude and y the latitude with the sign turned,
because y points down in an SVG. A band of latitudes is then a rectangle from `y = -north`.
"""

import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from cartopy.io import shapereader
from shapely import area, clip_by_rect, make_valid, transform

from walkersim import plotting

LAND_FILE = Path(plotting.__file__).parent / "data/natural_earth/ne_110m_land.shp"


@lru_cache(maxsize=2)
def land_path(coarseness_deg: float = 0.0) -> str:
    """Return the outline of all land as the `d` of an SVG path, to a tenth of a degree. A small drawing needs
    fewer points: it may be off by `coarseness_deg`."""
    outlines = []
    for geometry in shapereader.Reader(LAND_FILE).geometries():
        simple = geometry.simplify(coarseness_deg)
        for polygon in getattr(simple, "geoms", [simple]):
            points = [f"{longitude:.1f} {-latitude:.1f}" for longitude, latitude in polygon.exterior.coords]
            outlines.append(f"M{'L'.join(points)}Z")
    return "".join(outlines)


@lru_cache(maxsize=256)
def share_of_land(latitude_range_deg: tuple[float, float]) -> float:
    """Return how much of a band around the Earth is land, from 0 to 1. Small islands are not on this map."""
    south, north = (math.sin(math.radians(edge_deg)) for edge_deg in latitude_range_deg)
    if south == north:
        return 0.0
    land = clip_by_rect(_land_true_to_area(), -180, south, 180, north)
    return float(np.sum(area(land))) / (360 * (north - south))


@lru_cache(maxsize=1)
def _land_true_to_area() -> np.ndarray:
    """Return the outlines with the sine of the latitude in place of the latitude: a cylindrical map on which
    equal areas are equal."""

    def with_sine(points: np.ndarray) -> np.ndarray:
        return np.column_stack([points[:, 0], np.sin(np.radians(points[:, 1]))])

    return make_valid(transform(np.array(list(shapereader.Reader(LAND_FILE).geometries())), with_sine))
