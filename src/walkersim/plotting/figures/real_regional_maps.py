"""Maps of `docs/real_regional_constellations.md`: the tracks of real systems, and who they serve.

| Command | What it shows |
|---|---|
| `walkersim figure real-24-hours` | three systems for Asia whose satellites go around once a day |
| `walkersim figure real-ellipses` | five systems on long ellipses, seen from above the North Pole |
| `walkersim figure real-bands` | GLONASS and O3b, which serve whole bands of latitudes |
| `walkersim figure real-low-tracks` | the tracks of two low satellites that repeat |

Colours are the lowest elevation, over a whole repeat of the tracks, of the satellite that counts: the highest
one, or the fourth highest where four are needed at once. All numbers are read from `data/real_regional/`.
"""

from pathlib import Path

import cartopy.crs as ccrs
import numpy as np
from cartopy.io import shapereader
from cartopy.mpl.geoaxes import GeoAxes
from matplotlib import pyplot as plt
from matplotlib.collections import QuadMesh
from matplotlib.colorbar import Colorbar
from matplotlib.figure import Figure
from matplotlib.ticker import FixedLocator

from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import BLUE, COLORMAP, ORANGE, apply_style, axis_label

TABLES = REPOSITORY / "data/real_regional"
LAND_FILE = Path(__file__).parents[1] / "data/natural_earth/ne_110m_land.shp"
SOURCES = (
    "Calculated with SGP4 from CelesTrak's element sets of 1 January 2027; "
    "docs/real_regional_constellations.md says how and with what limits."
)
PLATE = ccrs.PlateCarree()
LEVELS_deg = np.arange(10, 91, 10)
TRACK_COLOR = ORANGE
SMALL_PT = 9
TINY_PT = 7
POLAR_PARALLELS_deg = (40, 60, 80)
LONGEST_STEP_deg = 60.0
"""Two places of a track further apart than this lie on both sides of the edge of the map."""


def grid_of(system: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return the latitudes, the longitudes, and the lowest elevation `[latitude, longitude]` of a system."""
    rows = [row for row in read_rows(TABLES / "service_map.csv") if row["system"] == system]
    latitude, longitude, lowest = (
        np.array([float(row[name]) for row in rows])
        for name in ("latitude_deg", "longitude_deg", "lowest_elevation_deg")
    )
    latitudes, longitudes = np.unique(latitude), np.unique(longitude)
    return latitudes, longitudes, lowest.reshape(len(latitudes), len(longitudes))


def tracks_of(file: str, system: str, by: str = "system") -> list[np.ndarray]:
    """Return the track of each satellite of a system, `[place, (minute, longitude, latitude)]`."""
    rows = [row for row in read_rows(TABLES / file) if row[by] == system]
    columns = ("minute", "longitude_deg", "latitude_deg")
    return [
        np.array([[float(row[column]) for column in columns] for row in rows if row["name"] == name])
        for name in dict.fromkeys(row["name"] for row in rows)
    ]


def num_sats_of(system: str) -> str:
    """Return how many satellites a system had on the day of the tables."""
    return next(row["num_sats"] for row in read_rows(TABLES / "service.csv") if row["system"] == system)


def draw_24_hours() -> Figure:
    """Draw Michibiki, NavIC and the part of BeiDou that goes around once a day."""
    apply_style()
    projection = ccrs.PlateCarree(central_longitude=120)
    figure, all_axes = plt.subplots(2, 2, subplot_kw={"projection": projection})
    shown = (
        ("Michibiki", "Michibiki, {} Satellites:\nthe Highest One"),
        ("NavIC, four at once", "NavIC, {} Satellites:\nFour at Once"),
        ("BeiDou, 24 hours only, four at once", "BeiDou, 24 Hours, {} Satellites:\nFour at Once"),
    )
    for axes, (system, title) in zip(all_axes.flat, shown, strict=False):
        mesh = _draw_service(axes, system)
        axes.set_extent((20, 220, -72, 72), crs=PLATE)
        axes.set_title(title.format(num_sats_of(system)), fontsize=SMALL_PT)
    _scale_in_last_part(figure, mesh, all_axes)
    _headline(figure, "Systems for One Region: Lowest Elevation over a Day")
    return figure


def draw_ellipses() -> Figure:
    """Draw the systems on long ellipses, from above the pole down to 20 degrees north."""
    apply_style()
    projection = ccrs.LambertAzimuthalEqualArea(central_latitude=90)
    figure, all_axes = plt.subplots(2, 3, subplot_kw={"projection": projection})
    shown = (
        ("ASBM", "ASBM, {} Sat., 16 h"),
        ("Arktika-M", "Arktika-M, {} Sat., 12 h"),
        ("Meridian", "Meridian, {} Sat., 12 h"),
        ("EKS", "EKS, {} Sat., 12 h"),
        ("Shiyan-10 and TJS", "Shiyan, TJS, {} Sat., 12 h"),
    )
    for axes, (system, title) in zip(all_axes.flat, shown, strict=False):
        mesh = _draw_service(axes, system)
        edge_m = 7.35e6  # 20 degrees north
        axes.set_extent((-edge_m, edge_m, -edge_m, edge_m), crs=projection)
        axes.set_title(title.format(num_sats_of(system)), fontsize=SMALL_PT)
    _scale_in_last_part(figure, mesh, all_axes)
    _headline(figure, "Long Ellipses, 20° N to the Pole:\nLowest Elevation of the Highest Satellite")
    return figure


def draw_bands() -> Figure:
    """Draw GLONASS with the track of one of its satellites, and O3b."""
    apply_style()
    figure, all_axes = plt.subplots(2, 1, subplot_kw={"projection": PLATE})
    shown = (
        ("GLONASS, four at once", "GLONASS, {} Satellites: Four at Once. Line: One of Them"),
        ("O3b", "O3b, {} Satellites over the Equator: the Highest One"),
    )
    for axes, (system, title) in zip(all_axes, shown, strict=True):
        mesh = _draw_service(axes, system)
        axes.set_global()
        axes.set_title(title.format(num_sats_of(system)), fontsize=SMALL_PT)
    _style_scale(figure.colorbar(mesh, ax=all_axes, shrink=0.8, pad=0.02, panchor=False, ticks=LEVELS_deg))
    _headline(figure, "Systems for a Band: Lowest Elevation over a Repeat")
    return figure


def draw_low_tracks() -> Figure:
    """Draw the tracks of TeLEOS-2 around the equator, and of CSG-1 over Italy."""
    apply_style()
    figure = plt.figure()
    parts = figure.add_gridspec(1, 2, width_ratios=(1.45, 1))
    world = figure.add_subplot(parts[0], projection=PLATE)
    italy = figure.add_subplot(parts[1], projection=ccrs.Mercator())
    for axes, name, width in ((world, "TELEOS-2", 0.5), (italy, "CSG-1", 0.8)):
        (track,) = tracks_of("low_tracks.csv", name, by="name")
        _draw_land(axes)
        _draw_line(axes, track, BLUE, width)
    world.set_extent((75, 155, -32, 32), crs=PLATE)
    world.set_title(_title_of_low("TELEOS-2"), fontsize=SMALL_PT)
    italy.set_extent((5, 20, 35, 48), crs=PLATE)
    num_others = sum(row["turns"] == "237" for row in read_rows(TABLES / "same_track_today.csv")) - 1
    italy.set_title(f"{_title_of_low('CSG-1')},\n{num_others} Others on the Same Lines", fontsize=SMALL_PT)
    _headline(figure, "Low Tracks That Repeat")
    return figure


def _title_of_low(name: str) -> str:
    row = next(row for row in read_rows(TABLES / "held_satellites.csv") if row["name"] == name)
    height_km = (int(row["perigee_km"]) + int(row["apogee_km"])) / 2
    return (
        f"{name}, {height_km:.0f} km, {float(row['inclination_deg']):.1f}°:\n"
        f"{row['turns']} Turns in {row['days']} Days"
    )


def _draw_service(axes: GeoAxes, system: str) -> QuadMesh:
    latitudes, longitudes, lowest = grid_of(system)
    _draw_land(axes)
    mesh = axes.contourf(
        np.append(longitudes, 180),
        latitudes,
        np.column_stack([lowest, lowest[:, 0]]),
        levels=LEVELS_deg,
        cmap=COLORMAP,
        alpha=0.7,
        transform=PLATE,
        zorder=2,
    )
    for track in tracks_of("service_tracks.csv", system):
        _draw_line(axes, track, TRACK_COLOR, 0.9)
    return mesh


def _draw_land(axes: GeoAxes) -> None:
    """Fill the land below the colours of the service, and draw its coast above them."""
    land = list(shapereader.Reader(LAND_FILE).geometries())
    axes.add_geometries(land, crs=PLATE, facecolor="0.82", edgecolor="none", zorder=1)
    axes.add_geometries(land, crs=PLATE, facecolor="none", edgecolor="0.1", linewidth=0.5, zorder=3)
    lines = axes.gridlines(linestyle=":", color="0.4", linewidth=0.4, zorder=3)
    if isinstance(axes.projection, ccrs.LambertAzimuthalEqualArea):
        lines.ylocator = FixedLocator(POLAR_PARALLELS_deg)
        for latitude in POLAR_PARALLELS_deg:
            axes.text(0, latitude, f"{latitude}°", transform=PLATE, fontsize=TINY_PT - 1, zorder=5)
    else:
        labels = axes.gridlines(draw_labels={"bottom": "x", "left": "y"}, linewidth=0)
        labels.xlabel_style = labels.ylabel_style = {"size": TINY_PT}


def _draw_line(axes: GeoAxes, track: np.ndarray, color: str, width: float) -> None:
    """Draw a track, with a break where it crosses the edge of the map or leaves the part that is kept."""
    minute, longitude, latitude = track.T
    is_later = np.diff(minute) > 1.5 * np.diff(minute).min()
    is_across = np.abs(np.diff(longitude)) > LONGEST_STEP_deg
    for piece in np.split(np.arange(len(track)), np.flatnonzero(is_later | is_across) + 1):
        axes.plot(
            longitude[piece],
            latitude[piece],
            color=color,
            linewidth=width,
            marker="." if len(piece) == 1 else None,
            transform=PLATE,
            zorder=4,
        )


def _headline(figure: Figure, text: str) -> None:
    figure.suptitle(text, fontsize=12, fontweight="bold")


def _scale_in_last_part(figure: Figure, mesh: QuadMesh, all_axes: np.ndarray) -> None:
    """Put the scale of the colours into the part of the figure that has no map."""
    empty = all_axes.flat[-1]
    empty.set_axis_off()
    place = empty.inset_axes((0.05, 0.5, 0.9, 0.1))
    _style_scale(figure.colorbar(mesh, cax=place, orientation="horizontal", ticks=LEVELS_deg[::2]))


def _style_scale(bar: Colorbar) -> None:
    bar.set_label(f"{axis_label('lowest elevation', 'deg')}\nNo Colour: below 10°", fontsize=SMALL_PT)
    bar.ax.tick_params(labelsize=SMALL_PT)


def save_survey_figure(figure: Figure, output_dir: Path, name: str, sources: str = SOURCES) -> list[Path]:
    """Save a figure of the survey under its name on the command line, and close it."""
    path = save_figure(
        figure,
        output_dir / f"{name.replace('-', '_')}.png",
        command=figure_command(name),
        config={"tables": TABLES.relative_to(REPOSITORY).as_posix()},
        notes=sources,
    )
    plt.close(figure)
    return [path]


def make_24_hours(output_dir: Path) -> list[Path]:
    """Write `real_24_hours.png`."""
    return save_survey_figure(draw_24_hours(), output_dir, "real-24-hours")


def make_ellipses(output_dir: Path) -> list[Path]:
    """Write `real_ellipses.png`."""
    return save_survey_figure(draw_ellipses(), output_dir, "real-ellipses")


def make_bands(output_dir: Path) -> list[Path]:
    """Write `real_bands.png`."""
    return save_survey_figure(draw_bands(), output_dir, "real-bands")


def make_low_tracks(output_dir: Path) -> list[Path]:
    """Write `real_low_tracks.png`."""
    return save_survey_figure(draw_low_tracks(), output_dir, "real-low-tracks")
