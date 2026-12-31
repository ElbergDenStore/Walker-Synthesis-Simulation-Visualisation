"""The map of the world on the first page: Natural Earth's land, which comes with the package, as an SVG path.

The coordinates in the picture are degrees: x is the longitude and y the latitude with the sign turned, because
y points down in an SVG. A band of latitudes is then a rectangle from `y = -north`.
"""

from functools import lru_cache
from pathlib import Path

from cartopy.io import shapereader

from walkersim import plotting

LAND_FILE = Path(plotting.__file__).parent / "data/natural_earth/ne_110m_land.shp"


@lru_cache(maxsize=1)
def land_path() -> str:
    """Return the outline of all land as the `d` of an SVG path, to a tenth of a degree."""
    outlines = []
    for geometry in shapereader.Reader(LAND_FILE).geometries():
        for polygon in getattr(geometry, "geoms", [geometry]):
            points = [f"{longitude:.1f} {-latitude:.1f}" for longitude, latitude in polygon.exterior.coords]
            outlines.append(f"M{'L'.join(points)}Z")
    return "".join(outlines)
