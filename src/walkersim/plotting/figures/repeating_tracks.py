"""Figure of `docs/real_constellations.md`: what a place gains from a satellite whose ground track repeats.

    walkersim figure repeating-tracks

Left, for one place and one kind of orbit, how long a satellite is in view at each longitude. Right, how much
the best longitude gains over a track that does not repeat, by latitude, from `repeating_tracks.csv`.
"""

from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from walkersim.orbit_history.csv_table import read_rows
from walkersim.orbit_history.repeating_tracks import RepeatingOrbit, time_in_view
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import BLUE, GREEN, ORANGE, apply_style, axis_label, figure_title

TABLE = REPOSITORY / "data/real_constellations/repeating_tracks.csv"
SHOWN_TRACKS = ((14, 1, "1 day"), (29, 2, "2 days"), (43, 3, "3 days"))
SHOWN_INCLINATION_deg = 60.0
SHOWN_LATITUDE_deg = 55.0
SHOWN_MIN_ELEVATION_deg = 20.0
MINUTES_PER_DAY = 1440
SMALL_PT = 9


def gains_pct(min_elevation_deg: float) -> tuple[np.ndarray, np.ndarray]:
    """Return the latitudes, and the gain of the best longitude in percent, `[track, latitude]`, for the
    tracks that repeat every day."""
    rows = [
        row
        for row in read_rows(TABLE)
        if row["days"] == "1" and float(row["min_elevation_deg"]) == min_elevation_deg
    ]
    latitudes = np.unique([float(row["latitude_deg"]) for row in rows])
    gain = np.array([float(row["gain_of_place"]) for row in rows])
    return latitudes, 100 * (gain.reshape(-1, len(latitudes)) - 1)


def draw() -> Figure:
    """Draw both parts."""
    apply_style()
    figure, (along, across) = plt.subplots(1, 2, width_ratios=(1.2, 1))
    _draw_time_by_longitude(along)
    _draw_gain_by_latitude(across)
    figure.suptitle(
        figure_title("one satellite over a repeating ground track", {"orbits": "circular"}),
        fontsize=12,
        fontweight="bold",
    )
    return figure


def _draw_time_by_longitude(axes: Axes) -> None:
    longitudes = np.arange(0, 60, 0.25)
    for (turns, days, name), color in zip(SHOWN_TRACKS, (BLUE, ORANGE, GREEN), strict=True):
        track = RepeatingOrbit(turns, days, SHOWN_INCLINATION_deg)
        (share,) = time_in_view(track, np.array([SHOWN_LATITUDE_deg]), longitudes, SHOWN_MIN_ELEVATION_deg)
        label = f"After {name}, {track.orbit_height_m / 1000:.0f} km"
        axes.plot(longitudes, share * MINUTES_PER_DAY, color=color, label=label)
    axes.set(
        xlabel=axis_label("longitude from a track", "deg"),
        ylabel=axis_label("in view", "min per day"),
        xticks=(0, 20, 40, 60),
        ylim=(0, 62),
    )
    axes.set_title(
        f"At {SHOWN_LATITUDE_deg:.0f}° Latitude, Inclination {SHOWN_INCLINATION_deg:.0f}°,\n"
        f"Min. Elevation {SHOWN_MIN_ELEVATION_deg:.0f}°",
        fontsize=10,
    )
    axes.legend(loc="lower center", fontsize=SMALL_PT, title="Track Repeats", title_fontsize=SMALL_PT)


def _draw_gain_by_latitude(axes: Axes) -> None:
    """Draw the largest gain among the tracks that repeat every day."""
    for min_elevation_deg, color in ((30.0, GREEN), (20.0, BLUE), (10.0, ORANGE)):
        latitudes, gain = gains_pct(min_elevation_deg)
        axes.plot(latitudes, gain.max(axis=0), color=color, label=f"{min_elevation_deg:.0f}°")
    axes.set(
        xlabel=axis_label("latitude", "deg"),
        ylabel=axis_label("gain of best longitude", "%"),
        xticks=(0, 30, 60, 90),
        ylim=(0, 15),
        yticks=(0, 5, 10, 15),
    )
    axes.set_title("Largest of 12 to 15 Turns per Day,\nEach at Its Best Inclination", fontsize=10)
    axes.legend(fontsize=SMALL_PT, title="Min. Elevation", title_fontsize=SMALL_PT, loc="upper right")


def make(output_dir: Path) -> list[Path]:
    """Write `repeating_tracks.png`."""
    figure = draw()
    path = save_figure(
        figure,
        output_dir / "repeating_tracks.png",
        command=figure_command("repeating-tracks"),
        config={
            "table": TABLE.relative_to(REPOSITORY).as_posix(),
            "latitude_deg": SHOWN_LATITUDE_deg,
            "inclination_deg": SHOWN_INCLINATION_deg,
            "min_elevation_deg": SHOWN_MIN_ELEVATION_deg,
        },
        notes="Calculated, not measured: src/walkersim/orbit_history/repeating_tracks.py.",
    )
    plt.close(figure)
    return [path]
