"""Maps of a simulation run: one point per user, coloured by what that user got.

Nothing is interpolated between the users, so that the map shows only what was simulated. The map itself is
drawn by run_map_base.py.
"""

import math
from collections.abc import Sequence
from itertools import pairwise

import numpy as np
from cartopy.mpl.geoaxes import GeoAxes
from matplotlib import colormaps
from matplotlib.colors import BoundaryNorm, ListedColormap, to_rgba
from matplotlib.figure import Figure

from walkersim.plotting.figures.run_map_base import PLATE, WHITE_EDGE, draw_map
from walkersim.plotting.figures.run_titles import (
    constellation_name,
    geometry_parameters,
    link_parameters,
    satellites_in_view,
    users_text,
)
from walkersim.plotting.plain_words import constellation_in_words
from walkersim.plotting.style import COLORMAP, ORANGE, add_colorbar, figure_title
from walkersim.results import SavedRun
from walkersim.users import DISTRIBUTIONS, Users

MAP_AREA_PT2 = 70_000  # rough area of the map in the figure, to choose the size of the points
MARKER_AREA_LIMITS_PT2 = (3.0, 250.0)
MAX_USERS_WITH_NUMBERS = 100

# Classes of coverage probability in percent: a value belongs to the class of the highest limit it reaches.
COVERAGE_LIMITS_PCT = (0.0, 50.0, 90.0, 95.0, 99.0, 99.5, 99.9, 100.0)
COVERAGE_LABELS = ("0–50", "50–90", "90–95", "95–99", "99–99.5", "99.5–99.9", "99.9–100", "100")

# Classes of the mean number of satellites in view, for the map in plain words, as multiples of the number that
# is needed. They are narrow around that number, which is what counts, and wide above, so that the many over the
# poles do not flatten the rest.
MEAN_SATELLITES_LIMITS = (0.0, 1.0, 1.5, 2.0, 3.0, 5.0, 10.0, 20.0)


def draw_mean_satellites(run: SavedRun, is_plain: bool = False, min_satellites_in_view: int = 1) -> Figure:
    """Draw how many satellites each user sees on average. The colours start at 0.

    In plain words, the colours are classes. The first, below the number that is needed, does not belong to
    the colour scale: such a place has fewer at times, and that must not look like a place that always has
    enough. The engineers' colours are the same whatever is needed.
    """
    mean_visible = run.result.coverage.mean_visible_satellites
    if is_plain:
        title = _plain_title("Satellites high enough in the sky, on average", run)
        figure, axes = _draw_map(run, title)
        limits = min_satellites_in_view * np.array(MEAN_SATELLITES_LIMITS)
        labels = _class_labels(limits)
        scale = colormaps[COLORMAP](np.linspace(0.15, 1, len(labels) - 1))
        classes = np.digitize(mean_visible, limits) - 1
        colors = [to_rgba(ORANGE), *scale]
        _scatter_classes(axes, run, classes, colors, labels, "satellites, on average", None)
        _write_numbers(axes, run.result.users, mean_visible, "{:.1f}")
        return figure
    title = _title(f"mean {satellites_in_view(run.config)}", run)
    return _draw_values(run, mean_visible, title, "mean satellites", None, "{:.1f}")


def _class_labels(limits: np.ndarray) -> list[str]:
    """Return the names of the classes that begin at these limits: "below 1", "1–1.5", ..., "20 or more"."""
    between = [f"{first:g}–{last:g}" for first, last in pairwise(limits[1:])]
    return [f"below {limits[1]:g}", *between, f"{limits[-1]:g} or more"]


def draw_min_satellites(run: SavedRun, min_satellites_in_view: int = 1) -> Figure:
    """Draw the fewest satellites that each user sees at any time, one colour per whole number.

    If more than one is needed, all numbers below that have the colour of a gap.
    """
    min_visible = run.result.coverage.min_visible_satellites
    highest = max(int(min_visible.max()), min_satellites_in_view)
    colors = colormaps[COLORMAP](np.linspace(0, 1, highest + 1))
    needed = {}
    if min_satellites_in_view > 1:
        colors[:min_satellites_in_view] = to_rgba(ORANGE)
        needed = {"needed": f"{min_satellites_in_view}"}
    figure, axes = _draw_map(run, _title(f"minimum {satellites_in_view(run.config)}", run, needed))
    points = _scatter(
        axes,
        run.result.users,
        c=min_visible,
        cmap=ListedColormap(colors),
        norm=BoundaryNorm(np.arange(highest + 2) - 0.5, highest + 1),
    )
    _write_numbers(axes, run.result.users, min_visible, "{:.0f}")
    add_colorbar(points, axes, "minimum satellites", None).set_ticks(range(highest + 1))
    return figure


def draw_coverage(run: SavedRun, min_satellites_in_view: int = 1) -> Figure:
    """Draw the share of time in which each user sees at least one satellite, or as many as are needed.

    The colours are classes that get narrower towards 100 %: a useful constellation covers nearly every user
    more than 99 % of the time, so on an even scale from 0 to 100 % all users have the same colour.
    100 % has a class of its own, for users that always had enough. The classes are the same
    for every run, so maps can be compared.
    """
    probability_pct = coverage_probability_pct(run, min_satellites_in_view)
    quantity = "coverage probability"
    if min_satellites_in_view > 1:
        quantity = f"time with at least {min_satellites_in_view} {satellites_in_view(run.config)}"
    figure, axes = _draw_map(run, _title(quantity, run))
    colors = colormaps[COLORMAP](np.linspace(0, 1, len(COVERAGE_LABELS)))
    classes = coverage_class(probability_pct)
    _scatter_classes(axes, run, classes, colors, COVERAGE_LABELS, "coverage probability", "%")
    _write_numbers(axes, run.result.users, probability_pct, "{:.4g}")
    return figure


def coverage_probability_pct(run: SavedRun, min_satellites_in_view: int) -> np.ndarray:
    """Return the share of the time in which each user has so many satellites in view, `[ue]`.

    A run always has it for one satellite. For more, the run must have kept its service history.
    """
    if min_satellites_in_view == 1:
        return run.result.coverage.coverage_probability_pct
    return 100 * (run.result.service.num_visible >= min_satellites_in_view).mean(axis=1)


def draw_mean_throughput(run: SavedRun, is_plain: bool = False) -> Figure:
    """Draw each user's mean throughput over the whole time, with 0 while it has no satellite."""
    bit_s_per_unit, unit = throughput_unit(run)
    mean_throughput = run.result.link.throughput.throughput_bit_s.mean(axis=1) / bit_s_per_unit
    if is_plain:
        title = _plain_title("How fast data arrives, on average", run)
        return _draw_values(run, mean_throughput, title, "speed, on average", unit, "{:.1f}")
    title = _title("mean throughput", run, link_parameters(run))
    return _draw_values(run, mean_throughput, title, "mean throughput", unit, "{:.1f}")


def draw_users(run: SavedRun) -> Figure:
    """Draw where the users are."""
    parameters = {"users": users_text(run)}
    if "people_per_ue" in DISTRIBUTIONS[run.config.users.kind].settings:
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


def _title(quantity: str, run: SavedRun, more_parameters: dict[str, str] | None = None) -> str:
    subject = f"{quantity}: {constellation_name(run.config)}"
    return figure_title(subject, geometry_parameters(run.config) | (more_parameters or {}))


def _plain_title(quantity: str, run: SavedRun) -> str:
    return f"{quantity}\n{constellation_in_words(run.config)}"


def _draw_values(
    run: SavedRun, values: np.ndarray, title: str, quantity: str, unit: str | None, number_format: str
) -> Figure:
    """Draw one value `[ue]` per user on a colour scale from 0 to the highest value."""
    figure, axes = _draw_map(run, title)
    points = _scatter(axes, run.result.users, c=values, cmap=COLORMAP, vmin=0, vmax=max(values.max(), 1e-9))
    _write_numbers(axes, run.result.users, values, number_format)
    add_colorbar(points, axes, quantity, unit)
    return figure


def _scatter_classes(
    axes: GeoAxes,
    run: SavedRun,
    classes: np.ndarray,
    colors: Sequence,
    labels: Sequence[str],
    quantity: str,
    unit: str | None,
) -> None:
    """Draw the users in the colour of their class `[ue]`, and a colour bar with the labels of the classes."""
    num_classes = len(labels)
    points = _scatter(
        axes,
        run.result.users,
        c=classes,
        cmap=ListedColormap(colors),
        norm=BoundaryNorm(np.arange(num_classes + 1) - 0.5, num_classes),
    )
    colorbar = add_colorbar(points, axes, quantity, unit)
    colorbar.set_ticks(range(num_classes), labels=labels)
    colorbar.ax.tick_params(length=0)


def _draw_map(run: SavedRun, title: str) -> tuple[Figure, GeoAxes]:
    """Draw the map, with its labels clear of the points on the edge of the region."""
    return draw_map(run, title, 6 + math.sqrt(_marker_area_pt2(len(run.result.users))) / 2)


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
    """Write the value on each point if there are few users."""
    if len(users) >= MAX_USERS_WITH_NUMBERS:
        return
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
            path_effects=WHITE_EDGE,
            zorder=5,
        )
