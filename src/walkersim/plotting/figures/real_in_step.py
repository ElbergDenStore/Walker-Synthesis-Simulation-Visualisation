"""Figures of `docs/real_regional_constellations.md` that are not maps.

| Command | What it shows |
|---|---|
| `walkersim figure real-track-places` | where the tracks of four navigation systems lie |
| `walkersim figure real-followers` | who follows whom on one track, over its days |
| `walkersim figure real-oneweb` | how OneWeb's lower planes are on the whole steeper |
| `walkersim figure real-sun` | height and inclination that keep a plane with the Sun, and the local times |
"""

from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import node_drift_deg_per_day
from walkersim.orbit_history.csv_table import read_rows
from walkersim.orbit_history.held_tracks import LEFT_ALONE, WORKING, SUN_RATE_deg_per_day
from walkersim.plotting.figures.real_regional_maps import TABLES, save_survey_figure
from walkersim.plotting.style import BLUE, GREEN, ORANGE, apply_style, axis_label

SOURCES = (
    "Measured from public two-line elements (Figshare 29067764, CelesTrak); "
    "docs/real_regional_constellations.md says how and with what limits."
)
SYSTEMS = (
    ("GLONASS", WORKING, "GLONASS, working"),
    ("GLONASS", LEFT_ALONE, "GLONASS, left alone"),
    ("NAVSTAR", WORKING, "GPS"),
    ("BEIDOU", WORKING, "BeiDou, medium height"),
    ("GSAT", WORKING, "Galileo"),
)
SMALL_PT = 9
DAYS_PER_YEAR = 365.25


def draw_track_places() -> Figure:
    """Draw the longitude of each satellite's track, as a part of the distance between two passes."""
    apply_style()
    figure, axes = plt.subplots()
    rows = [row for row in read_rows(TABLES / "held_systems.csv") if row["kind"].startswith("medium")]
    for height, (name, state, label) in enumerate(reversed(SYSTEMS)):
        row = max(
            (row for row in rows if (row["name"], row["state"]) == (name, state)),
            key=lambda row: int(row["num_sats"]),
        )
        place = np.array([float(text) for text in row["track_longitudes_deg"].split()])
        color = "0.45" if state == LEFT_ALONE else BLUE
        axes.plot(
            place * int(row["turns"]) / 360, np.full(len(place), height), "|", color=color, markersize=22
        )
        axes.text(
            0,
            height + 0.34,
            f"{label}: {row['num_sats']} satellites, {row['turns']} turns in {row['days']} "
            f"{'day' if row['days'] == '1' else 'days'}",
            fontsize=SMALL_PT + 0.5,
        )
    axes.set(
        xlabel="Longitude of the Track, in Distances between Passes",
        xlim=(-0.02, 1.02),
        ylim=(-0.5, len(SYSTEMS) - 0.3),
        yticks=[],
    )
    axes.set_title("The Tracks of Navigation Satellites, 2024 to 2025")
    return figure


def draw_followers() -> Figure:
    """Draw, for the tracks that satellites pass on three different days or more, who passes on which."""
    apply_style()
    trains: dict[tuple[str, str], list[dict[str, str]]] = {}
    for row in read_rows(TABLES / "same_track_today.csv"):
        trains.setdefault((row["turns"], row["first"]), []).append(row)
    shown = [
        train
        for train in trains.values()
        if len({round(float(row["days_behind_first"]), 1) for row in train}) >= 3
    ]
    figure, axes = plt.subplots()
    for height, train in enumerate(reversed(shown)):
        num_days = int(train[0]["days"])
        axes.plot([0, num_days], [height, height], color="0.8", linewidth=5, solid_capstyle="butt", zorder=1)
        on_day: dict[float, list[str]] = {}
        for row in train:
            on_day.setdefault(round(float(row["days_behind_first"]) % num_days, 1) % num_days, []).append(
                short_name(row["name"])
            )
        for side, (day, names) in enumerate(sorted(on_day.items())):
            axes.plot(day, height, "o", color=BLUE, markersize=5, zorder=2)
            above = side % 2 == 0
            axes.text(
                day,
                height + (0.14 if above else -0.16),
                ", ".join(names),
                fontsize=7,
                ha="left" if day == 0 else "center",
                va="bottom" if above else "top",
            )
    longest_days = max(int(train[0]["days"]) for train in shown)
    axes.text(
        longest_days,
        len(shown) - 0.35,
        "One orbit each. Some only happen to be there:\nGCOM-W1 and Lobachevsky are not of the group",
        fontsize=7,
        ha="right",
        va="top",
    )
    axes.set(
        xlabel=axis_label("passes the same places later by", "days"),
        xlim=(-0.3, longest_days + 0.8),
        ylim=(-0.6, len(shown) - 0.3),
        yticks=range(len(shown)),
        yticklabels=[f"{train[0]['turns']} in {train[0]['days']} d" for train in reversed(shown)],
    )
    axes.tick_params(labelsize=SMALL_PT)
    axes.grid(False)
    axes.set_title("Low Satellites on One Track, 1 January 2027")
    return figure


def short_name(name: str) -> str:
    """Return a name without what stands in brackets, and with fewer letters where many are on one line."""
    short = name.split("(")[0].strip()
    for long, brief in (
        ("COSMO-SKYMED", "CSK"),
        ("SENTINEL-", "S-"),
        ("PIESAT-1", "PIESAT"),
        ("COSMOS", "C"),
    ):
        short = short.replace(long, brief)
    return short


def draw_oneweb() -> Figure:
    """Draw the inclination of OneWeb's planes against their height, and how far they turn apart."""
    apply_style()
    figure, (slope, turning) = plt.subplots(1, 2)
    rows = [row for row in read_rows(TABLES / "planes_by_height.csv") if row["period"] == "today"]
    height_km, inclination, asked, rate_deg_per_day = (
        np.array([float(row[name]) for row in rows])
        for name in (
            "orbit_height_km",
            "inclination_deg",
            "inclination_asked_deg",
            "node_rate_J2_deg_per_day",
        )
    )
    slope.plot(
        height_km,
        asked,
        color="black",
        linewidth=1.2,
        label="Asked by J2, from\nthe Seventh Plane",
    )
    slope.plot(height_km, inclination, "o", color=BLUE, markersize=5, label="OneWeb")
    slope.set(ylabel=axis_label("inclination", "deg"))
    slope.ticklabel_format(useOffset=False)
    middle = len(rows) // 2
    alike_deg_per_day = node_drift_deg_per_day(
        EARTH_RADIUS_EQUATOR_m + 1000 * height_km, 0, inclination[middle]
    )
    for values, style, color, label in (
        (rate_deg_per_day, "o", BLUE, "OneWeb"),
        (alike_deg_per_day, "-", ORANGE, "All at One\nInclination"),
    ):
        turned_deg = (values - rate_deg_per_day[middle]) * DAYS_PER_YEAR
        turning.plot(height_km, turned_deg, style, color=color, markersize=5, label=label)
    turning.set(ylabel=axis_label("planes turn apart in a year", "deg"))
    for axes in (slope, turning):
        axes.set_xlabel(axis_label("orbit height", "km"))
        axes.legend(fontsize=SMALL_PT)
        axes.tick_params(labelsize=SMALL_PT)
        axes.xaxis.label.set_size(SMALL_PT + 2)
        axes.yaxis.label.set_size(SMALL_PT + 2)
    figure.suptitle("The Twelve Heights of OneWeb, 1 January 2027", fontsize=13, fontweight="bold")
    return figure


def draw_sun() -> Figure:
    """Draw height against inclination with the curve that J2 gives, and the local times of the crossings."""
    apply_style()
    rows = [row for row in read_rows(TABLES / "sun_synchronous.csv") if row["flown"] == "True"]
    height_km, inclination, time_h = (
        np.array([float(row[name]) for row in rows])
        for name in ("orbit_height_km", "inclination_deg", "local_time_h")
    )
    holds_track = np.array([row["track_held"] == "True" for row in rows])
    figure, (pair, clock) = plt.subplots(1, 2, width_ratios=(1.3, 1))
    for which, color, label in ((~holds_track, GREEN, "Track Free"), (holds_track, ORANGE, "Track Held")):
        pair.plot(height_km[which], inclination[which], ".", color=color, markersize=5, label=label)
    heights_km = np.arange(250, 1250, 10.0)
    pair.plot(heights_km, _inclination_with_sun_deg(heights_km), color="black", linewidth=1, label="From J2")
    pair.set(xlabel=axis_label("orbit height", "km"), ylabel=axis_label("inclination", "deg"))
    pair.legend(fontsize=SMALL_PT)
    clock.hist(
        [time_h[holds_track], time_h[~holds_track]],
        bins=np.arange(0, 24.1, 0.5),
        color=[ORANGE, GREEN],
        stacked=True,
    )
    clock.set(
        xlabel=axis_label("local time of crossing", "h"),
        ylabel=axis_label("satellites", None),
        xticks=(0, 6, 12, 18, 24),
    )
    for axes in (pair, clock):
        axes.tick_params(labelsize=SMALL_PT + 1)
        axes.xaxis.label.set_size(SMALL_PT + 2)
        axes.yaxis.label.set_size(SMALL_PT + 2)
    figure.suptitle(
        f"Planes That Turn with the Sun: {len(rows)} Satellites, 2024 to 2025", fontsize=13, fontweight="bold"
    )
    return figure


def _inclination_with_sun_deg(height_km: np.ndarray) -> np.ndarray:
    """Return the inclination at which J2 turns a plane by 360 degrees a year: it goes with the cosine."""
    at_180_deg = node_drift_deg_per_day(EARTH_RADIUS_EQUATOR_m + height_km * 1000, 0, 180.0)
    return np.degrees(np.arccos(-SUN_RATE_deg_per_day / at_180_deg))


def make_track_places(output_dir: Path) -> list[Path]:
    """Write `real_track_places.png`."""
    return save_survey_figure(draw_track_places(), output_dir, "real-track-places", SOURCES)


def make_followers(output_dir: Path) -> list[Path]:
    """Write `real_followers.png`."""
    return save_survey_figure(draw_followers(), output_dir, "real-followers", SOURCES)


def make_sun(output_dir: Path) -> list[Path]:
    """Write `real_sun.png`."""
    return save_survey_figure(draw_sun(), output_dir, "real-sun", SOURCES)


def make_oneweb(output_dir: Path) -> list[Path]:
    """Write `real_oneweb.png`."""
    return save_survey_figure(draw_oneweb(), output_dir, "real-oneweb", SOURCES)
