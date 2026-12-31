"""Maps of a simulation run: one point per user, coloured by what that user got.

Port of the maps in plot_simulation.m. MATLAB interpolated between the users and painted a surface. Here each
user is a point, so that the map shows only what was simulated.
"""

import math
from functools import cache

import cartopy.crs as ccrs
import numpy as np
from cartopy.io import shapereader
from cartopy.mpl.geoaxes import GeoAxes
from matplotlib import colormaps, patheffects
from matplotlib import path as mpath
from matplotlib import pyplot as plt
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.figure import Figure
from shapely.geometry.base import BaseGeometry

from walkersim.plotting.figures.region_map import (
    LAND_COLOR,
    land_file,
    map_projection,
    region_outline,
)
from walkersim.plotting.figures.run_titles import (
    constellation_name,
    geometry_parameters,
    link_parameters,
    satellites_in_view,
    users_text,
)
from walkersim.plotting.style import COLORMAP, FONT_SIZE_PT, ORANGE, add_colorbar, apply_style, figure_title
from walkersim.results import SavedRun
from walkersim.users import Users

PLATE = ccrs.PlateCarree()

# A region that lies wholly beyond this latitude gets a conic or polar map, any other a world map.
HIGH_LATITUDE_DEG = 25.0

COASTLINE_COLOR = "#333333"
MAP_AREA_PT2 = 70_000  # rough area of the map in the figure, to choose the size of the points
MARKER_AREA_LIMITS_PT2 = (3.0, 250.0)
MAX_USERS_WITH_NUMBERS = 100

# Classes of coverage probability in percent: a value belongs to the class of the highest limit it reaches.
COVERAGE_LIMITS_PCT = (0.0, 50.0, 90.0, 95.0, 99.0, 99.5, 99.9, 100.0)
COVERAGE_LABELS = ("0–50", "50–90", "90–95", "95–99", "99–99.5", "99.5–99.9", "99.9–100", "100")


def draw_mean_satellites(run: SavedRun) -> Figure:
    """Draw how many satellites each user sees on average. The colours start at 0, as in MATLAB."""
    mean_visible = run.result.coverage.mean_visible_satellites
    title = _title(f"mean {satellites_in_view(run.config)}", run)
    return _draw_values(run, mean_visible, title, "mean satellites", None, "{:.1f}")


def draw_min_satellites(run: SavedRun) -> Figure:
    """Draw the fewest satellites that each user sees at any time, one colour per whole number."""
    min_visible = run.result.coverage.min_visible_satellites
    highest = max(int(min_visible.max()), 1)
    figure, axes = _draw_map(run, _title(f"minimum {satellites_in_view(run.config)}", run))
    points = _scatter(
        axes,
        run.result.users,
        c=min_visible,
        cmap=ListedColormap(colormaps[COLORMAP](np.linspace(0, 1, highest + 1))),
        norm=BoundaryNorm(np.arange(highest + 2) - 0.5, highest + 1),
    )
    _write_numbers(axes, run.result.users, min_visible, "{:.0f}")
    add_colorbar(points, axes, "minimum satellites", None).set_ticks(range(highest + 1))
    return figure


def draw_coverage(run: SavedRun) -> Figure:
    """Draw the share of time in which each user sees at least one satellite.

    The colours are classes that get narrower towards 100 %: a useful constellation covers nearly every user
    more than 99 % of the time, so on MATLAB's even scale from 0 to 100 % all users have the same colour.
    100 % has a class of its own, for users that were never without a satellite. The classes are the same
    for every run, so maps can be compared.
    """
    probability_pct = run.result.coverage.coverage_probability_pct
    num_classes = len(COVERAGE_LABELS)
    figure, axes = _draw_map(run, _title("coverage probability", run))
    points = _scatter(
        axes,
        run.result.users,
        c=coverage_class(probability_pct),
        cmap=ListedColormap(colormaps[COLORMAP](np.linspace(0, 1, num_classes))),
        norm=BoundaryNorm(np.arange(num_classes + 1) - 0.5, num_classes),
    )
    _write_numbers(axes, run.result.users, probability_pct, "{:.4g}")
    colorbar = add_colorbar(points, axes, "coverage probability", "%")
    colorbar.set_ticks(range(num_classes), labels=COVERAGE_LABELS)
    colorbar.ax.tick_params(length=0)
    return figure


def draw_mean_throughput(run: SavedRun) -> Figure:
    """Draw each user's mean throughput over the whole time, with 0 while it has no satellite."""
    bit_s_per_unit, unit = throughput_unit(run)
    mean_throughput = run.result.link.throughput.throughput_bit_s.mean(axis=1) / bit_s_per_unit
    title = _title("mean throughput", run, link_parameters(run))
    return _draw_values(run, mean_throughput, title, "mean throughput", unit, "{:.1f}")


def draw_users(run: SavedRun) -> Figure:
    """Draw where the users are."""
    parameters = {"users": users_text(run)}
    if run.config.users.kind == "population":
        parameters["people per user"] = f"{run.config.users.people_per_ue:g}"
    figure, axes = _draw_map(run, figure_title("user distribution", parameters))
    _scatter(axes, run.result.users, color=ORANGE)
    return figure


def coverage_class(probability_pct: np.ndarray) -> np.ndarray:
    """Return the number of the class in `COVERAGE_LABELS` that each coverage probability belongs to."""
    return np.digitize(probability_pct, COVERAGE_LIMITS_PCT) - 1


def throughput_unit(run: SavedRun) -> tuple[float, str]:
    """Return the size in bit/s and the name of the unit for throughputs: Mbps, or kbps below 1 MHz."""
    return (1e6, "Mbps") if run.config.link.bandwidth_Hz >= 1e6 else (1e3, "kbps")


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
    is_high_latitude = south_deg >= HIGH_LATITUDE_DEG or north_deg <= -HIGH_LATITUDE_DEG
    if not is_high_latitude:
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


def _title(quantity: str, run: SavedRun, more_parameters: dict[str, str] | None = None) -> str:
    subject = f"{quantity}: {constellation_name(run.config)}"
    return figure_title(subject, geometry_parameters(run.config) | (more_parameters or {}))


def _draw_values(
    run: SavedRun, values: np.ndarray, title: str, quantity: str, unit: str | None, number_format: str
) -> Figure:
    """Draw one value `[ue]` per user on a colour scale from 0 to the highest value."""
    figure, axes = _draw_map(run, title)
    points = _scatter(axes, run.result.users, c=values, cmap=COLORMAP, vmin=0, vmax=max(values.max(), 1e-9))
    _write_numbers(axes, run.result.users, values, number_format)
    add_colorbar(points, axes, quantity, unit)
    return figure


def _draw_map(run: SavedRun, title: str) -> tuple[Figure, GeoAxes]:
    """Draw the land in the region of the run, framed by the region's outline."""
    latitude_range_deg = run.config.latitude_range_deg
    longitude_range_deg = run.config.users.longitude_range_deg
    projection = projection_for(latitude_range_deg, longitude_range_deg)

    apply_style()
    figure, axes = plt.subplots(subplot_kw={"projection": projection})
    outline = _frame(projection, latitude_range_deg, longitude_range_deg)
    axes.set_xlim(outline.vertices[:, 0].min(), outline.vertices[:, 0].max())
    axes.set_ylim(outline.vertices[:, 1].min(), outline.vertices[:, 1].max())
    axes.set_boundary(outline)

    land = _land()
    axes.add_geometries(land, PLATE, facecolor=LAND_COLOR, edgecolor="none")
    # The coastlines go over the users, which would hide the land where they are close together.
    axes.add_geometries(land, PLATE, facecolor="none", edgecolor=COASTLINE_COLOR, linewidth=0.6, zorder=4)
    grid = axes.gridlines(
        draw_labels=True, linestyle=":", color="black", linewidth=0.6, x_inline=False, y_inline=False
    )
    grid.top_labels = grid.right_labels = False
    grid.xlabel_style = grid.ylabel_style = {"size": 10, "rotation": 0}
    # Keep the labels clear of the points on the edge of the region.
    grid.xpadding = grid.ypadding = 6 + math.sqrt(_marker_area_pt2(len(run.result.users))) / 2
    _mark_ground_stations(axes, run)
    figure.suptitle(title, fontsize=FONT_SIZE_PT, weight="bold")  # centred over map and colour bar
    return figure, axes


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
    axes.figure.legend(loc="outside lower left", fontsize=9)


@cache
def _land() -> list[BaseGeometry]:
    """Return the land areas. The same objects every time, because Cartopy then projects them only once."""
    return list(shapereader.Reader(land_file()).geometries())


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


def _scatter(axes: GeoAxes, users: Users, **colors):
    """Draw the users as points and return them. Spread evenly, they cover about half of the map."""
    return axes.scatter(
        users.longitude_deg,
        users.latitude_deg,
        s=_marker_area_pt2(len(users)),
        linewidths=0,
        transform=PLATE,
        clip_on=False,  # users on the edge of the region are drawn in full
        zorder=3,
        **colors,
    )


def _marker_area_pt2(num_users: int) -> float:
    return float(np.clip(0.45 * MAP_AREA_PT2 / num_users, *MARKER_AREA_LIMITS_PT2))


def _write_numbers(axes: GeoAxes, users: Users, values: np.ndarray, number_format: str) -> None:
    """Write the value on each point if there are few users, as MATLAB did."""
    if len(users) >= MAX_USERS_WITH_NUMBERS:
        return
    white_edge = [patheffects.withStroke(linewidth=2, foreground="white")]
    for latitude_deg, longitude_deg, value in zip(
        users.latitude_deg, users.longitude_deg, values, strict=True
    ):
        axes.text(
            longitude_deg,
            latitude_deg,
            number_format.format(value),
            transform=PLATE,
            ha="center",
            va="center",
            fontsize=8,
            weight="bold",
            path_effects=white_edge,
            zorder=5,
        )


def _goes_half_way_around(longitude_range_deg: tuple[float, float]) -> bool:
    west_deg, east_deg = longitude_range_deg
    return east_deg - west_deg >= 180
