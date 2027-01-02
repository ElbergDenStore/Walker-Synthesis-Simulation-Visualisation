"""Figures of `docs/real_constellations.md`: what real shells did from May 2024 to March 2025.

All numbers are read from the tables in `data/real_constellations/`, whose README says how they were measured.

| Command | What it shows |
|---|---|
| `walkersim figure real-storm` | height of a held shell and of satellites left alone, through the storm |
| `walkersim figure real-places` | how far satellites moved along their orbits against the others |
| `walkersim figure real-planes` | how far the planes of shells turned against each other |
| `walkersim figure real-zonal` | satellites in view against longitude and against latitude |
"""

from collections.abc import Mapping
from pathlib import Path

import numpy as np
from matplotlib import dates as mdates
from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import (
    BLUE,
    COLORMAP,
    GREEN,
    LEGEND_FONT_SIZE_PT,
    ORANGE,
    PURPLE,
    apply_style,
    axis_label,
    figure_title,
)

TABLES = REPOSITORY / "data/real_constellations"
SHELL = "540.0 km, 53.22°"
MATCHED_SHELL = "547.4 km, 53.05°"
OTHER_SHELLS = ("570.0 km, 70°", "561.0 km, 43°")
IRIDIUM_SHELL = "774.6 km, 86.4°"
ALONE = "Flock 4Q"
STORM = (np.datetime64("2024-05-10"), np.datetime64("2024-05-12"))
AUTUMN_STORM = (np.datetime64("2024-10-10"), np.datetime64("2024-10-12"))
SOURCES = (
    "Measured from public two-line elements (Figshare 29067764, CelesTrak); docs/real_constellations.md says "
    "how and with what limits."
)
SMALL_PT = 9


def column(rows: list[dict[str, str]], name: str) -> np.ndarray:
    """Return a column of a table as numbers, or as dates."""
    if name == "date":
        return np.array([row[name] for row in rows], dtype="datetime64[D]")
    return np.array([float(row[name] or "nan") for row in rows])


def shell_days(shell: str) -> list[dict[str, str]]:
    """Return the days of one shell."""
    return [row for row in read_rows(TABLES / "shell_days.csv") if row["shell"] == shell]


def alone_days() -> list[dict[str, str]]:
    """Return the days of the satellites without an engine."""
    return [row for row in read_rows(TABLES / "left_alone_days.csv") if row["group"] == ALONE]


def draw_storm() -> Figure:
    """Draw solar activity, the height of a held shell, and the fall of satellites left alone, in May 2024."""
    apply_style()
    figure, (sun, held, fall) = plt.subplots(3, 1, sharex=True, height_ratios=(1, 1.1, 1.1))
    alone = [row for row in alone_days() if row["date"] < "2024-06-01"]
    shell = [row for row in shell_days(SHELL) if row["date"] < "2024-06-01"]

    # Values of a whole day stand at its noon, heights at their midnight.
    noon = column(alone, "date").astype("datetime64[h]") + np.timedelta64(12, "h")
    sun.bar(noon, column(alone, "Ap"), width=0.8, color=ORANGE)
    sun.set_ylabel("Ap", color=ORANGE)
    radio = sun.twinx()
    radio.plot(noon, column(alone, "F10.7"), color=PURPLE)
    radio.set_ylabel("F10.7 (sfu)", color=PURPLE)
    radio.set_ylim(0, 300)
    radio.grid(False)

    _band(held, shell, "date", ("height_m_p5", "height_m_median", "height_m_p95"), BLUE)
    held.set_ylabel("From Shell\nHeight (m)")
    _say(held, f"Starlink at 540 km, held by its engines ({shell[0]['num_on_station']} satellites)")

    low, middle, high = (column(alone, f"loss_m_{name}") for name in ("p5", "median", "p95"))
    fall.fill_between(noon, low, high, color=GREEN, alpha=0.3, linewidth=0)
    fall.plot(noon, middle, color=GREEN)
    fall.set_ylabel("Loss per\nDay (m)")
    fall.set_ylim(0, 380)
    _say(fall, f"Flock at 505 km, no engine ({alone[0]['num_sats']} satellites)")

    for axes in (sun, held, fall):
        axes.tick_params(labelsize=SMALL_PT)
        axes.yaxis.label.set_size(SMALL_PT + 1)
    radio.tick_params(labelsize=SMALL_PT)
    radio.yaxis.label.set_size(SMALL_PT + 1)
    fall.set_xlim(np.datetime64("2024-05-01"), np.datetime64("2024-06-01"))
    fall.set_xticks([np.datetime64(f"2024-05-{day:02}") for day in (1, 6, 11, 16, 21, 26, 31)])
    fall.xaxis.set_major_formatter(mdates.DateFormatter("%-d May"))
    figure.align_ylabels([sun, held, fall])
    sun.set_title(
        figure_title("one storm, two kinds of satellites", {"band": "90 % of satellites", "year": "2024"})
    )
    return figure


def _band(
    axes: Axes, rows: list[dict[str, str]], across: str, names: tuple[str, str, str], color: str
) -> None:
    """Draw the second of three columns as a line, and a band from the first to the third."""
    low, middle, high = (column(rows, name) for name in names)
    axes.fill_between(column(rows, across), low, high, color=color, alpha=0.3, linewidth=0)
    axes.plot(column(rows, across), middle, color=color)


def _say(axes: Axes, text: str) -> None:
    axes.text(0.99, 0.93, text, transform=axes.transAxes, ha="right", va="top", fontsize=SMALL_PT)


def draw_places() -> Figure:
    """Draw how far satellites moved along their orbits against the others, on a logarithmic scale.

    For two shells at different heights, the line is the measured daily slip times the days.
    """
    apply_style()
    figure, axes = plt.subplots()
    _mark_storms(axes)
    dates = column(shell_days(SHELL), "date")
    days = (dates - np.datetime64("2024-05-02")).astype(float)
    slip = abs(_pair(SHELL, MATCHED_SHELL)["slip_along_orbit_deg_per_day"])
    later = days > 0
    axes.plot(
        dates[later],
        slip * days[later],
        color=ORANGE,
        linestyle="--",
        label="Two Starlink Shells, 7.5 km Apart",
    )
    for rows, label, color in (
        (alone_days(), "Flock, no Engine", GREEN),
        (shell_days(SHELL), "Starlink Shell, Held", BLUE),
        (shell_days(IRIDIUM_SHELL), "Iridium, Held", PURPLE),
    ):
        rows = [row for row in rows if row["date"] > "2024-05-02"]
        _band(axes, rows, "date", ("moved_median_deg", "moved_median_deg", "moved_p95_deg"), color)
        axes.lines[-1].set_label(label)
    axes.set_yscale("log")
    axes.set(ylim=(0.005, 200000), ylabel=axis_label("moved along the orbit", "deg"))
    axes.set_yticks([0.01, 0.1, 1, 10, 100, 1000], ["0.01", "0.1", "1", "10", "100", "1000"])
    _date_axis(axes)
    axes.legend(loc="upper left", ncols=2, fontsize=SMALL_PT + 0.5)
    axes.set_title(
        figure_title(
            "who stays in step",
            {"line": "middle satellite", "band": "up to 95 % of them", "from": "2 May 2024"},
        )
    )
    return figure


def draw_planes() -> Figure:
    """Draw how far the planes of other Starlink shells turned, seen from the planes of one."""
    apply_style()
    figure, axes = plt.subplots()
    reference = {row["date"]: float(row["planes_turned_deg"]) for row in shell_days(SHELL)}
    for shell, color in zip((*OTHER_SHELLS, MATCHED_SHELL), (GREEN, PURPLE, ORANGE), strict=True):
        rows = [row for row in shell_days(shell) if row["date"] in reference]
        dates = column(rows, "date")
        moved = column(rows, "planes_turned_deg") - [reference[row["date"]] for row in rows]
        axes.plot(dates, moved, color=color, label=f"{shell}")
        predicted = _pair(SHELL, shell)["planes_drift_J2_deg_per_day"]
        days = (dates - np.datetime64("2024-05-02")).astype(float)
        axes.plot(dates[::30], (predicted * days)[::30], "o", color=color, markersize=4)
    axes.plot([], [], "o", color="black", markersize=4, label="Predicted from J2")
    axes.set(ylabel=axis_label("turned against the reference", "deg"), ylim=(-400, 1000))
    _date_axis(axes)
    axes.legend(loc="upper left", fontsize=LEGEND_FONT_SIZE_PT - 1, ncols=2)
    axes.set_title(figure_title("planes of starlink shells", {"reference": SHELL, "from": "2 May 2024"}))
    return figure


def _pair(first: str, second: str) -> Mapping[str, float]:
    """Return the measured and predicted rates of one pair of shells, the second seen from the first."""
    row = next(
        row
        for row in read_rows(TABLES / "shell_pairs.csv")
        if (row["first"], row["second"]) == (first, second)
    )
    names = ("planes_drift_J2_deg_per_day", "slip_along_orbit_deg_per_day")
    return {name: float(row[name]) for name in names}


def _mark_storms(axes: Axes) -> None:
    for start, end in (STORM, AUTUMN_STORM):
        axes.axvspan(start, end, color="0.75", linewidth=0)


def _date_axis(axes: Axes) -> None:
    axes.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    axes.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))


def draw_zonal() -> Figure:
    """Draw the mean number of satellites in view against longitude, and against latitude."""
    apply_style()
    rows = [row for row in read_rows(TABLES / "seen.csv") if row["shell"] == MATCHED_SHELL]
    latitude, longitude, seen = (
        column(rows, name) for name in ("latitude_deg", "longitude_deg", "mean_28_days")
    )
    figure, (along, across) = plt.subplots(1, 2, sharey=True, width_ratios=(1.5, 1))
    shown_latitudes = (0, 30, 45, 50, 55, 60)
    colors = plt.get_cmap(COLORMAP)(np.linspace(0, 0.9, len(shown_latitudes)))
    for shown, color in zip(shown_latitudes, colors, strict=True):
        here = latitude == shown
        along.plot(longitude[here], seen[here], color=color)
        along.text(-175, seen[here][0] + 0.15, f"{shown}°", color=color, fontsize=SMALL_PT, va="bottom")
    along.set(
        xlabel=axis_label("longitude", "deg"),
        ylabel=axis_label("mean satellites in view", None),
        xticks=(-180, -90, 0, 90, 180),
        ylim=(0, 15.5),
    )
    all_latitudes = np.unique(latitude)
    by_latitude = [seen[latitude == value] for value in all_latitudes]
    across.plot(all_latitudes, [values.mean() for values in by_latitude], "o-", color=BLUE, markersize=4)
    across.set(xlabel=axis_label("latitude", "deg"), xticks=(0, 25, 50, 75))
    num_sats = shell_days(MATCHED_SHELL)[0]["num_on_station"]
    parameters = {
        "shell": MATCHED_SHELL,
        "satellites": num_sats,
        "min. elevation": f"{float(rows[0]['min_elevation_deg']):.0f}°",
        "time": "28 days from 1 May 2024",
    }
    figure.suptitle(
        figure_title("satellites of one starlink shell in view", parameters), fontsize=12, fontweight="bold"
    )
    return figure


def _save(figure: Figure, output_dir: Path, name: str) -> list[Path]:
    path = save_figure(
        figure,
        output_dir / f"{name.replace('-', '_')}.png",
        command=figure_command(name),
        config={"tables": TABLES.relative_to(REPOSITORY).as_posix()},
        notes=SOURCES,
    )
    plt.close(figure)
    return [path]


def make_storm(output_dir: Path) -> list[Path]:
    """Write `real_storm.png`."""
    return _save(draw_storm(), output_dir, "real-storm")


def make_places(output_dir: Path) -> list[Path]:
    """Write `real_places.png`."""
    return _save(draw_places(), output_dir, "real-places")


def make_planes(output_dir: Path) -> list[Path]:
    """Write `real_planes.png`."""
    return _save(draw_planes(), output_dir, "real-planes")


def make_zonal(output_dir: Path) -> list[Path]:
    """Write `real_zonal.png`."""
    return _save(draw_zonal(), output_dir, "real-zonal")
