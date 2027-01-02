"""Figures of `docs/regional_ellipses.md`: constellations that linger over one region.

    walkersim figure ellipse-24h
    walkersim figure ellipse-24h --region "New Zealand" --min-elevation-deg 40

Above, where the satellites of one constellation pass over the Earth until their track repeats, and from where
one of them serves the region: where it is the highest over some place of it. Below, how high each satellite
stands at the worst place of the region, the one at which the highest satellite is ever lowest. The
constellations are read from `data/regional_ellipses/fewest.csv`.
"""

import argparse
import math
from functools import partial
from pathlib import Path

import cartopy.crs as ccrs
import numpy as np
from cartopy.mpl.geoaxes import GeoAxes
from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from walkersim.angle_text import angle_in_title
from walkersim.exact_coverage.ellipse_check import EllipseConstellation, lowest_elevation
from walkersim.exact_coverage.region_check import Region
from walkersim.geodesy import ecef_to_geodetic
from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.region_map import COAST_COLOR, LAND_COLOR, region_outline
from walkersim.plotting.figures.regional_axes import PLATE, add_land
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import BLUE, ORANGE, apply_style, axis_label, figure_title
from walkersim.reference.visibility import look_angles
from walkersim.synthesis.regional_ellipses.cost import satellites_that_serve
from walkersim.synthesis.regional_ellipses.orbit_kinds import in_words
from walkersim.synthesis.regional_ellipses.tables import constellation_of, region_of

TABLES = REPOSITORY / "data/regional_ellipses"
FIGURE_SIZE_IN = (6.0, 6.6)
SMALL_PT = 9
PHASES_PER_TURN = 3600
GRAY = "#8A8A8A"
LONG_JUMP_deg = 180.0
LONG_STEP_deg = 20.0


def stored_row(orbit: str, region: str, min_elevation_deg: float) -> dict[str, str]:
    """Return the row of the smallest constellation on this kind of orbit, or raise ValueError."""
    for row in read_rows(TABLES / "fewest.csv"):
        is_asked = row["region"] == region and float(row["min_elevation_deg"]) == min_elevation_deg
        if is_asked and row["orbit"] == orbit and row["num_sats"]:
            return row
    raise ValueError(f"no constellation for {region}, {min_elevation_deg:g} degrees, {orbit}")


def draw(row: dict[str, str]) -> Figure:
    """Draw the map and the elevations of one row of `fewest.csv`."""
    constellation, region = constellation_of(row), region_of(row)
    apply_style()
    figure = plt.figure(figsize=FIGURE_SIZE_IN)
    upper, lower = figure.add_gridspec(2, 1, height_ratios=(1.45, 1))
    projection = ccrs.EqualEarth(central_longitude=_middle_of_map_deg(constellation, region))
    _draw_map(figure.add_subplot(upper, projection=projection), constellation, region)
    _draw_elevations(figure.add_subplot(lower), constellation, region)
    ellipse = constellation.ellipse
    parameters = {
        "satellites": str(constellation.num_sats),
        "orbit": in_words(row["orbit"]),
        "min. elevation": f"{region.min_elevation_deg:g}°",
        "inclination": f"{angle_in_title(ellipse.inclination_deg)}°",
        "eccentricity": f"{ellipse.eccentricity:.4g}",
        "argument of perigee": f"{angle_in_title(ellipse.argument_of_perigee_deg)}°",
        "height": f"{ellipse.perigee_height_m / 1e3:,.0f} to {ellipse.apogee_height_m / 1e3:,.0f} km",
    }
    if ellipse.perigee_height_m == ellipse.apogee_height_m:
        parameters["height"] = f"{ellipse.apogee_height_m / 1e3:,.0f} km"
        del parameters["eccentricity"], parameters["argument of perigee"]
    figure.suptitle(figure_title(row["region"], parameters), fontsize=11, fontweight="bold")
    return figure


def _middle_of_map_deg(constellation: EllipseConstellation, region: Region) -> float:
    """Return the longitude in the middle of the map: that of the region. An ellipse with two turns a day has
    a second apogee on the other side of the Earth, which the edge of the map would cut in two; there, the
    middle is half way between the two."""
    west_deg, east_deg = region.longitude_range_deg
    middle_deg = (west_deg + east_deg) / 2
    has_two_apogees = constellation.ellipse.eccentricity > 0 and constellation.ellipse.track.turns == 2
    return middle_deg + (90 if has_two_apogees else 0)


def _draw_map(axes: GeoAxes, constellation: EllipseConstellation, region: Region) -> None:
    """Draw the tracks, thick where a satellite serves, and the satellites at phase 0."""
    axes.set_global()
    add_land(axes, "50m", LAND_COLOR, COAST_COLOR)
    axes.gridlines(linestyle=":", color="gray", linewidth=0.4)
    on_map = {"transform": PLATE}
    track = {"color": GRAY, "linewidth": 0.8, "zorder": 3}
    service = {"color": ORANGE, "linewidth": 3.0, "zorder": 4}
    phase = _phases(constellation)
    positions_m = constellation.positions_m(phase)
    serves = satellites_that_serve(positions_m, region)
    for number in range(constellation.num_sats):
        latitude_deg, longitude_deg, _ = ecef_to_geodetic(positions_m[:, number])
        here = {"color": "black", "markersize": 5, "zorder": 6, "clip_on": False}  # whole at the edge too
        axes.plot(longitude_deg[0], latitude_deg[0], "o", **here, **on_map)
        everywhere = np.ones(len(phase), dtype=bool)
        for is_drawn, look in ((everywhere, track), (serves[:, number], service)):
            for piece in _pieces(longitude_deg, is_drawn):
                axes.plot(longitude_deg[piece], latitude_deg[piece], **look, **on_map)
            for first in np.flatnonzero(_steps_over_180(longitude_deg) & is_drawn[:-1] & is_drawn[1:]):
                over = np.unwrap(longitude_deg[first : first + 2], period=360)
                axes.plot(over, latitude_deg[first : first + 2], **look, **on_map)
    latitudes_deg, longitudes_deg = region.latitude_range_deg, region.longitude_range_deg
    if latitudes_deg[0] < latitudes_deg[1]:
        outline = region_outline(latitudes_deg, longitudes_deg)
        axes.plot(*outline, color=BLUE, **on_map, zorder=5)
    else:
        axes.plot(longitudes_deg[0], latitudes_deg[0], "s", color=BLUE, **on_map, zorder=5)
    axes.plot([], [], color=BLUE, label="Region")
    axes.plot([], [], color=ORANGE, linewidth=3.0, label="Serves: highest somewhere in the region")
    axes.plot([], [], color=GRAY, linewidth=0.8, label="Ground track")
    axes.plot([], [], "o", color="black", markersize=5, label="Satellites at one moment")
    axes.legend(loc="upper center", bbox_to_anchor=(0.5, 0.0), ncols=2, fontsize=SMALL_PT, frameon=False)


def _pieces(longitude_deg: np.ndarray, is_drawn: np.ndarray) -> list[np.ndarray]:
    """Return the numbers of the points of each unbroken piece of a line that is drawn in part, and that does
    not cross the whole map where the longitude jumps from 180 to -180."""
    jumps = np.abs(np.diff(longitude_deg)) > LONG_JUMP_deg
    changes = np.diff(is_drawn)
    pieces = np.split(np.arange(len(is_drawn)), np.flatnonzero(jumps | changes) + 1)
    return [piece for piece in pieces if is_drawn[piece[0]] and len(piece) > 1]


def _steps_over_180(longitude_deg: np.ndarray) -> np.ndarray:
    """Return which steps go over the meridian of 180 degrees, `[point]` but for the last. A step over a pole,
    where the longitude turns round by about 180 degrees, is none of these."""
    return np.abs(np.diff(longitude_deg)) > 360 - LONG_STEP_deg


def _draw_elevations(axes: Axes, constellation: EllipseConstellation, region: Region) -> None:
    """Draw the elevation of each satellite at the worst place over one repetition."""
    worst = lowest_elevation(constellation, region)
    phase = _phases(constellation)
    elevation_deg, _, _ = look_angles(
        constellation.positions_m(phase), np.array([worst.latitude_deg]), np.array([worst.longitude_deg])
    )
    hours = phase / (2 * math.pi * constellation.ellipse.track.turns) * constellation.ellipse.repeat_s / 3600
    for number, of_satellite in enumerate(elevation_deg[0].T):
        label = "Each satellite" if number == 0 else None
        axes.plot(hours, of_satellite, color=GRAY, linewidth=0.9, label=label)
    axes.plot(hours, elevation_deg[0].max(axis=-1), color=ORANGE, label="The highest")
    axes.axhline(region.min_elevation_deg, color="black", linestyle="--", linewidth=1, label="Min. elevation")
    north = "N" if worst.latitude_deg >= 0 else "S"
    longitude_deg = (worst.longitude_deg + 180) % 360 - 180
    east = "E" if longitude_deg >= 0 else "W"
    axes.set_title(
        f"At the Worst Place, {abs(worst.latitude_deg):.1f}° {north}, {abs(longitude_deg):.1f}° {east}: "
        f"Never below {math.floor(worst.proven_deg * 10) / 10:.1f}°",
        fontsize=10,
    )
    axes.set(
        xlabel=axis_label("time", "h"),
        ylabel=axis_label("elevation", "deg"),
        xlim=(0, hours[-1]),
        ylim=(0, 90),
        yticks=(0, 30, 60, 90),
        xticks=np.arange(0, hours[-1] + 1, 6 * max(1, round(hours[-1] / 24))),
    )
    axes.legend(loc="upper center", bbox_to_anchor=(0.5, -0.27), ncols=3, fontsize=SMALL_PT, frameon=False)


def _phases(constellation: EllipseConstellation) -> np.ndarray:
    """Return the phases of one repetition of the track, in radians."""
    turns = constellation.ellipse.track.turns
    return np.linspace(0, 2 * math.pi * turns, PHASES_PER_TURN * turns + 1)


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add what may be asked of these figures."""
    parser.add_argument("--region", help="a name in the table (default: the one of the document)")
    parser.add_argument("--min-elevation-deg", type=float, help="20, 25, 40 or 60 (default: the document's)")


def _make(
    name: str,
    orbit: str,
    default_region: str,
    default_elevation_deg: float,
    output_dir: Path,
    region: str | None = None,
    min_elevation_deg: float | None = None,
) -> list[Path]:
    """Write one figure, named after its orbit, and after the region and the elevation if they were chosen."""
    row = stored_row(orbit, region or default_region, min_elevation_deg or default_elevation_deg)
    chosen = [region and region.replace(" ", "_"), min_elevation_deg and f"{min_elevation_deg:g}deg"]
    figure = draw(row)
    path = save_figure(
        figure,
        output_dir / f"{'_'.join(filter(None, [name.replace('-', '_'), *chosen]))}.png",
        command=figure_command(name, region=region, min_elevation_deg=min_elevation_deg),
        config={name: value for name, value in row.items() if value},
        notes="From stored results: walkersim synthesize ellipses. docs/regional_ellipses.md explains them.",
    )
    plt.close(figure)
    return [path]


make_ellipse_24h = partial(_make, "ellipse-24h", "24 h, still apogee", "Nordic countries to the Pole", 20.0)
make_ellipse_16h = partial(_make, "ellipse-16h", "16 h, still apogee", "Nordic countries to the Pole", 20.0)
make_ellipse_12h = partial(_make, "ellipse-12h", "12 h, still apogee", "Nordic countries to the Pole", 20.0)
make_held_24h = partial(_make, "held-ellipse-24h", "24 h, held apogee", "New Zealand", 40.0)
make_circle_24h = partial(_make, "circle-24h", "24 h, circle", "New Zealand", 40.0)
make_circle_12h = partial(_make, "circle-12h", "12 h, circle", "Nordic countries to the Pole", 20.0)
