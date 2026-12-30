"""A Mercator map of a small region with coastlines, for the report's maps of beams and population.

The coastlines are Natural Earth's; Cartopy downloads each scale once and keeps it.
"""

import cartopy.crs as ccrs
from cartopy.feature import NaturalEarthFeature
from cartopy.mpl.geoaxes import GeoAxes
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

PLATE = ccrs.PlateCarree()
"""The coordinate system of data in degrees of longitude and latitude."""

# Northern Jutland, shown by the zoomed beams and by the population density so that the two can be compared
JUTLAND_LATITUDE_DEG = (56.2, 57.8)
JUTLAND_LONGITUDE_DEG = (7.8, 10.8)


def regional_map(
    latitude_limits_deg: tuple[float, float], longitude_limits_deg: tuple[float, float]
) -> tuple[Figure, GeoAxes]:
    """Return a figure and its map axes, limited to the region, with labelled parallels and meridians."""
    figure, axes = plt.subplots(subplot_kw={"projection": ccrs.Mercator()})
    axes.set_extent((*longitude_limits_deg, *latitude_limits_deg), crs=PLATE)
    grid = axes.gridlines(
        draw_labels={"bottom": "x", "left": "y"}, linestyle=":", color="gray", linewidth=0.5
    )
    grid.xlabel_style = grid.ylabel_style = {"size": 11}
    return figure, axes


def add_land(axes: GeoAxes, scale: str, face_color: str, edge_color: str) -> None:
    """Fill the land and draw its coastline. `scale` is `50m` or `10m`, for 1 : 50 or 1 : 10 million."""
    land = NaturalEarthFeature("physical", "land", scale)
    axes.add_feature(land, facecolor=face_color, edgecolor=edge_color, linewidth=0.6)
