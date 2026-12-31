"""The map below the points of a simulation run: the projection, the land, and the grid with its labels."""

from functools import cache

import cartopy.crs as ccrs
import numpy as np
from cartopy.io import shapereader
from cartopy.mpl.geoaxes import GeoAxes
from matplotlib import path as mpath
from matplotlib import patheffects
from matplotlib import pyplot as plt
from matplotlib.figure import Figure
from matplotlib.ticker import FixedLocator
from shapely import clip_by_rect
from shapely.geometry.base import BaseGeometry

from walkersim.plotting.figures.region_map import (
    LAND_COLOR,
    land_file,
    map_projection,
    region_outline,
)
from walkersim.plotting.style import FONT_SIZE_PT, apply_style
from walkersim.results import SavedRun

PLATE = ccrs.PlateCarree()

# A region that lies wholly beyond this latitude gets a conic or polar map, any other a world map.
HIGH_LATITUDE_DEG = 25.0
SMALLEST_HEIGHT_TO_WIDTH = 0.25
"""Of a map, in degrees. A narrower region is shown with its surroundings."""
SMALLEST_POLAR_MAP_DEG = 75.0
"""A polar map reaches at least from the pole to this latitude, also if the region is only the pole."""

COASTLINE_COLOR = "#333333"
WHITE_EDGE = [patheffects.withStroke(linewidth=2, foreground="white")]
LONGITUDE_OF_LABELS_DEG = 135.0
"""Where a polar map says which latitude a circle has."""


def draw_map(run: SavedRun, title: str, label_distance_pt: float) -> tuple[Figure, GeoAxes]:
    """Draw the land in the region of the run, framed by the region's outline. The labels of the grid stand
    `label_distance_pt` from the frame."""
    latitude_range_deg = run.config.latitude_range_deg
    longitude_range_deg = run.config.users.longitude_range_deg
    projection = projection_for(latitude_range_deg, longitude_range_deg)

    apply_style()
    figure, axes = plt.subplots(subplot_kw={"projection": projection})
    shown_deg = shown_latitudes_deg(latitude_range_deg, longitude_range_deg)
    outline = _frame(projection, shown_deg, longitude_range_deg)
    axes.set_xlim(outline.vertices[:, 0].min(), outline.vertices[:, 0].max())
    axes.set_ylim(outline.vertices[:, 1].min(), outline.vertices[:, 1].max())
    axes.set_boundary(outline)

    is_polar = isinstance(projection, ccrs.LambertAzimuthalEqualArea)
    if shown_deg != latitude_range_deg and not is_polar:
        axes.hlines(latitude_range_deg, *longitude_range_deg, color=COASTLINE_COLOR, transform=PLATE)
    land = _land(shown_deg)
    axes.add_geometries(land, PLATE, facecolor=LAND_COLOR, edgecolor="none")
    # The coastlines go over the users, which would hide the land where they are close together.
    axes.add_geometries(land, PLATE, facecolor="none", edgecolor=COASTLINE_COLOR, linewidth=0.6, zorder=4)
    grid = axes.gridlines(
        draw_labels=True, linestyle=":", color="black", linewidth=0.6, x_inline=False, y_inline=False
    )
    grid.top_labels = grid.right_labels = False
    if is_polar:
        # No circle of latitude reaches the frame, so a label beside it would name the wrong one.
        grid.left_labels = False
        grid.ylocator = FixedLocator(_label_circles(axes, latitude_range_deg))
    grid.xlabel_style = grid.ylabel_style = {"size": 10, "rotation": 0}
    grid.xpadding = grid.ypadding = label_distance_pt
    _mark_ground_stations(axes, run)
    figure.suptitle(title, fontsize=FONT_SIZE_PT, weight="bold")  # centred over map and colour bar
    return figure, axes


def projection_for(
    latitude_range_deg: tuple[float, float], longitude_range_deg: tuple[float, float]
) -> ccrs.Projection:
    """Return a projection that suits the region.

    - At high latitudes and less than half way around the Earth: the conformal conic projection of the
      paper's map. This is the case for the Nordic and Arctic region.
    - At high latitudes and further around: an equal-area map centred on the pole.
    - Anywhere else, so also for the whole Earth: the Equal Earth projection.
    """
    south_deg, north_deg = latitude_range_deg
    if not _is_high_latitude(latitude_range_deg):
        return ccrs.EqualEarth(central_longitude=sum(longitude_range_deg) / 2)
    if _goes_half_way_around(longitude_range_deg):
        pole_deg = 90 if south_deg > 0 else -90
        return ccrs.LambertAzimuthalEqualArea(central_latitude=pole_deg)
    if south_deg > 0:
        return map_projection(latitude_range_deg, longitude_range_deg)
    return ccrs.LambertConformal(
        central_longitude=sum(longitude_range_deg) / 2,
        central_latitude=sum(latitude_range_deg) / 2,
        standard_parallels=(-75.0, -15.0),
        cutoff=30,
    )


def shown_latitudes_deg(
    latitude_range_deg: tuple[float, float], longitude_range_deg: tuple[float, float]
) -> tuple[float, float]:
    """Return the latitudes that the map shows: those of the region, on a polar map everything up to the pole,
    and elsewhere more to either side if the region is so narrow that nobody could tell where it lies."""
    south_deg, north_deg = latitude_range_deg
    is_high_latitude = _is_high_latitude(latitude_range_deg)
    if is_high_latitude and _goes_half_way_around(longitude_range_deg):
        nearest_equator_deg = min(abs(south_deg), abs(north_deg), SMALLEST_POLAR_MAP_DEG)
        return (nearest_equator_deg, 90.0) if south_deg > 0 else (-90.0, -nearest_equator_deg)
    west_deg, east_deg = longitude_range_deg
    missing_deg = SMALLEST_HEIGHT_TO_WIDTH * (east_deg - west_deg) - (north_deg - south_deg)
    if missing_deg <= 0 or is_high_latitude:
        return latitude_range_deg
    return max(south_deg - missing_deg / 2, -90.0), min(north_deg + missing_deg / 2, 90.0)


def _is_high_latitude(latitude_range_deg: tuple[float, float]) -> bool:
    south_deg, north_deg = latitude_range_deg
    return south_deg >= HIGH_LATITUDE_DEG or north_deg <= -HIGH_LATITUDE_DEG


def _goes_half_way_around(longitude_range_deg: tuple[float, float]) -> bool:
    west_deg, east_deg = longitude_range_deg
    return east_deg - west_deg >= 180


def _frame(
    projection: ccrs.Projection,
    latitude_range_deg: tuple[float, float],
    longitude_range_deg: tuple[float, float],
) -> mpath.Path:
    """Return the outline of the region on the map; on a polar map, the circle that contains it."""
    if isinstance(projection, ccrs.LambertAzimuthalEqualArea):
        nearest_equator_deg = min(latitude_range_deg, key=abs)
        longitude_deg = np.linspace(-180, 180, 361)
        latitude_deg = np.full_like(longitude_deg, nearest_equator_deg)
    else:
        # A little inside, because 180° W and 180° E are the same place but opposite edges of a world map.
        west_deg, east_deg = longitude_range_deg
        longitude_deg, latitude_deg = region_outline(latitude_range_deg, (west_deg + 1e-6, east_deg - 1e-6))
    return mpath.Path(projection.transform_points(PLATE, longitude_deg, latitude_deg)[:, :2])


@cache
def _land(latitude_range_deg: tuple[float, float]) -> list[BaseGeometry]:
    """Return the land between two latitudes, and a little more.

    They are the same objects every time, because Cartopy then projects them only once. Land that is not on
    the map is left out, because projecting it takes as long as the rest of the map.
    """
    south_deg, north_deg = latitude_range_deg
    land = shapereader.Reader(land_file()).geometries()
    shown = [clip_by_rect(area, -180, south_deg - 2, 180, north_deg + 2) for area in land]
    return [area for area in shown if not area.is_empty]


def _label_circles(axes: GeoAxes, latitude_range_deg: tuple[float, float]) -> list[float]:
    """Write the latitude on the circles of a polar map, and return the latitudes of these circles."""
    edge_deg = min(latitude_range_deg, key=abs)
    step_deg = next(step for step in (15, 10, 5, 2, 1) if (90 - abs(edge_deg)) / step >= 2 or step == 1)
    circles_deg = np.arange(0, 90, step_deg)
    circles_deg = np.copysign(circles_deg[circles_deg > abs(edge_deg)], edge_deg).tolist()
    for latitude_deg in circles_deg:
        axes.text(
            LONGITUDE_OF_LABELS_DEG,
            latitude_deg,
            f"{abs(latitude_deg):g}°{'N' if latitude_deg > 0 else 'S'}",
            transform=PLATE,
            size=10,
            ha="center",
            va="center",
            path_effects=WHITE_EDGE,
            zorder=5,
        )
    return circles_deg


def _mark_ground_stations(axes: GeoAxes, run: SavedRun) -> None:
    """Draw the ground stations that lie on the map, if the run has a backhaul."""
    if run.config.backhaul is None:
        return
    stations = run.config.backhaul.ground_stations
    axes.scatter(
        [station.longitude_deg for station in stations],
        [station.latitude_deg for station in stations],
        marker="^",
        s=70,
        color="black",
        edgecolors="white",
        linewidths=0.8,
        transform=PLATE,
        zorder=6,
        label="Ground Station",
    )
    axes.figure.legend(loc="lower left", fontsize=9)
