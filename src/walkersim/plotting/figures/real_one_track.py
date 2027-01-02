"""The map of `docs/real_regional_constellations.md` for satellites in several planes on one ground track.

| Command | What it shows |
|---|---|
| `walkersim figure real-one-track` | the track of the five Yaogan-50, and how long each place sees them |

The numbers are read from `data/real_regional/`. Those tables cover one distance between two passes, after
which everything begins again; the map repeats it around the Earth.
"""

from pathlib import Path

import cartopy.crs as ccrs
import numpy as np
from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.real_regional_maps import (
    PLATE,
    SMALL_PT,
    TABLES,
    draw_land,
    draw_line,
    save_survey_figure,
    tracks_of,
)
from walkersim.plotting.style import BLUE, COLORMAP, ORANGE, apply_style, axis_label

GROUP = "YAOGAN"
MIN_ELEVATION_deg = 40.0
SOUTH_deg, NORTH_deg = -50, 50


def minutes_of(group: str, min_elevation_deg: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return the latitudes, the longitudes up to the next pass, and the minutes `[latitude, longitude]`."""
    rows = [
        row
        for row in read_rows(TABLES / "common_tracks_seen.csv")
        if row["group"] == group and float(row["min_elevation_deg"]) == min_elevation_deg
    ]
    latitude, longitude, minutes = (
        np.array([float(row[name]) for row in rows])
        for name in ("latitude_deg", "longitude_deg", "minutes_per_day")
    )
    latitudes, longitudes = np.unique(latitude), np.unique(longitude)
    return latitudes, longitudes, minutes.reshape(len(latitudes), len(longitudes))


def draw_one_track() -> Figure:
    """Draw the time in view with the common track above, and below when each satellite passes."""
    apply_style()
    figure = plt.figure()
    parts = figure.add_gridspec(2, 1, height_ratios=(3.2, 1))
    world = figure.add_subplot(parts[0], projection=PLATE)
    passes = figure.add_subplot(parts[1])
    members = [row for row in read_rows(TABLES / "common_tracks.csv") if row["group"] == GROUP]
    turns = int(members[0]["turns"])

    latitudes, longitudes, minutes = minutes_of(GROUP, MIN_ELEVATION_deg)
    around = np.concatenate([longitudes + k * 360 / turns for k in range(turns)] + [[360.0]])
    everywhere = np.column_stack([np.tile(minutes, turns), minutes[:, 0]])
    draw_land(world)
    mesh = world.contourf(
        around, latitudes, everywhere, levels=8, cmap=COLORMAP, alpha=0.75, transform=PLATE, zorder=2
    )
    (track,) = tracks_of("common_tracks_lines.csv", GROUP, by="group")
    draw_line(world, track, ORANGE, 0.9)
    world.set_extent((-180, 180, SOUTH_deg, NORTH_deg), crs=ccrs.PlateCarree())
    world.set_title(
        f"Line: the Track of All. Colour: Time in View at {MIN_ELEVATION_deg:.0f}° or Higher",
        fontsize=SMALL_PT,
    )
    bar = figure.colorbar(mesh, ax=world, shrink=0.85, pad=0.02)
    bar.set_label(axis_label("minutes per day, all together", None), fontsize=SMALL_PT)
    bar.ax.tick_params(labelsize=SMALL_PT)
    _draw_passes(passes, members)
    figure.suptitle(
        f"Yaogan-50: {len(members)} Satellites, {members[0]['num_planes']} Planes, "
        f"One Track of {turns} Turns a Day",
        fontsize=12,
        fontweight="bold",
    )
    return figure


def _draw_passes(axes: Axes, members: list[dict[str, str]]) -> None:
    """Draw when in a day each satellite passes one place, after the first."""
    axes.axhline(0, color="0.8", linewidth=5, zorder=1)
    for row in members:
        part_of_day = float(row["days_behind_first"]) % 1
        axes.plot(part_of_day, 0, "o", color=BLUE, markersize=6, zorder=2)
        axes.annotate(
            row["name"].split()[-1],
            (part_of_day, 0),
            (0, 8),
            textcoords="offset points",
            ha="center",
            fontsize=SMALL_PT,
        )
    axes.set(xlim=(-0.03, 1.03), ylim=(-0.6, 1), yticks=[], xticks=np.arange(0, 1.01, 0.2))
    axes.set_xlabel(axis_label("passes the same places after the first by", "days"), fontsize=SMALL_PT + 1)
    axes.tick_params(labelsize=SMALL_PT)
    axes.grid(False)


def make_one_track(output_dir: Path) -> list[Path]:
    """Write `real_one_track.png`."""
    return save_survey_figure(draw_one_track(), output_dir, "real-one-track")
