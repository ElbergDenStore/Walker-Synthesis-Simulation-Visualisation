"""Overview figures of `docs/regional_ellipses.md`, drawn from the tables in `data/regional_ellipses/`.

    walkersim figure ellipses-against-walker
    walkersim figure ellipses-by-width

The first compares, region by region, how few satellites serve from orbits that linger with the smallest
Walker constellations in low orbit. The second shows what the width of a region costs on each kind of orbit.
"""

from collections.abc import Mapping, Sequence
from pathlib import Path

from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.lingering_orbits import GRAY, TABLES
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import BLUE, GREEN, ORANGE, PURPLE, apply_style, axis_label, figure_title

SMALL_PT = 9
PALE_BLUE = "#A9CBE8"
WIDTH_MARKER_SIZES = (5, 6, 10, 5)
"""Of the four kinds. Marks at the same number are drawn inside each other, the smallest on top."""
ELEVATIONS_deg = (20.0, 40.0)
KINDS = {
    "24 h, still apogee": ("24-hour ellipse", ORANGE, "o"),
    "12 h, still apogee": ("12-hour ellipse", GRAY, "s"),
    "24 h, circle": ("24-hour circle, inclined", GREEN, "^"),
    "geostationary": ("Geostationary", PURPLE, "D"),
}
"""The label, color and marker of each kind of orbit in the tables."""
SHIFTS = (-0.3, -0.1, 0.1, 0.3)
"""How far apart the marks of one region stand, in rows."""


def draw_against_walker() -> Figure:
    """Draw the numbers of satellites by region, for two minimum elevations."""
    apply_style()
    figure, panels = plt.subplots(1, 2, sharey=True, figsize=(7.5, 5.2))
    fewest, walker = read_rows(TABLES / "fewest.csv"), read_rows(TABLES / "walker.csv")
    names = list(dict.fromkeys(row["region"] for row in fewest))
    for axes, elevation_deg in zip(panels, ELEVATIONS_deg, strict=True):
        _draw_walker(axes, _at(walker, elevation_deg), names)
        for (orbit, (label, color, marker)), shift in zip(KINDS.items(), SHIFTS, strict=True):
            found = [row for row in _at(fewest, elevation_deg) if row["orbit"] == orbit and row["num_sats"]]
            if orbit == "24 h, circle":  # without an inclination it is the geostationary orbit
                found = [row for row in found if float(row["inclination_deg"]) > 0]
            axes.plot(
                [int(row["num_sats"]) for row in found],
                [names.index(row["region"]) + shift for row in found],
                marker,
                color=color,
                label=label,
                markersize=5,
            )
        axes.set_xscale("log")
        axes.set(xlim=(0.8, 1000), xticks=(1, 10, 100, 1000), xlabel=axis_label("satellites", "number"))
        axes.set_xticklabels(("1", "10", "100", "1000"))
        axes.set_title(f"Min. Elevation {elevation_deg:g}°", fontsize=11)
    panels[0].set_yticks(range(len(names)), names, fontsize=10)
    panels[0].invert_yaxis()
    figure.legend(
        *panels[0].get_legend_handles_labels(), loc="outside lower center", ncols=3, fontsize=SMALL_PT
    )
    figure.suptitle(
        figure_title("satellites that always keep one in view of a region", {}),
        fontsize=12,
        fontweight="bold",
    )
    return figure


def _draw_walker(axes: Axes, rows: Sequence[Mapping[str, str]], names: Sequence[str]) -> None:
    """Draw a bar for each region, from the number at 1200 km to the one at 550 km. Where the number is only
    known to lie between two limits, the bar ends at the lower one, and a pale one goes on to the upper
    one."""
    for place, name in enumerate(names):
        numbers = [int(row["at_least"]) for row in rows if row["region"] == name]
        if numbers:
            label = "Walker, 1200 to 550 km" if place == 0 else None
            bar = {"linewidth": 6, "solid_capstyle": "butt"}  # ends where its number is
            axes.plot((min(numbers), max(numbers)), (place, place), color=BLUE, label=label, **bar)
            enough = max(int(row["num_sats"]) for row in rows if row["region"] == name)
            label = "Not settled: between two limits" if place == 0 else None
            axes.plot((max(numbers), enough), (place, place), color=PALE_BLUE, label=label, zorder=1, **bar)


def draw_by_width() -> Figure:
    """Draw the numbers of satellites against the width of two bands of latitude."""
    apply_style()
    rows = _at(read_rows(TABLES / "widths.csv"), ELEVATIONS_deg[1])
    names = list(dict.fromkeys(row["region"] for row in rows))
    figure, panels = plt.subplots(1, len(names), sharey=True)
    for axes, name in zip(panels, names, strict=True):
        for (orbit, (label, color, marker)), size in zip(KINDS.items(), WIDTH_MARKER_SIZES, strict=True):
            found = [
                row for row in rows if (row["region"], row["orbit"]) == (name, orbit) and row["num_sats"]
            ]
            if not found:
                continue
            widths = [float(row["east_deg"]) - float(row["west_deg"]) for row in found]
            numbers = [int(row["num_sats"]) for row in found]
            look = {"color": color, "label": label, "linewidth": 1.2, "markersize": size, "zorder": 20 - size}
            axes.plot(widths, numbers, f"{marker}-", **look)
        axes.set(xlabel=axis_label("width", "deg of longitude"), xticks=(0, 60, 120, 180), ylim=(0, None))
        axes.set_title(name, fontsize=11)
    panels[0].set_ylabel(axis_label("satellites", "number"))
    figure.legend(
        *panels[0].get_legend_handles_labels(), loc="outside lower center", ncols=2, fontsize=SMALL_PT
    )
    title = figure_title("what the width of a region costs", {"min. elevation": f"{ELEVATIONS_deg[1]:g}°"})
    figure.suptitle(title, fontsize=12, fontweight="bold")
    return figure


def _at(rows: Sequence[dict[str, str]], min_elevation_deg: float) -> list[dict[str, str]]:
    return [row for row in rows if float(row["min_elevation_deg"]) == min_elevation_deg]


def _save(figure: Figure, name: str, output_dir: Path) -> list[Path]:
    path = save_figure(
        figure,
        output_dir / f"{name.replace('-', '_')}.png",
        command=figure_command(name),
        config={"tables": TABLES.relative_to(REPOSITORY).as_posix()},
        notes="From stored results: walkersim synthesize ellipses. docs/regional_ellipses.md explains them.",
    )
    plt.close(figure)
    return [path]


def make_against_walker(output_dir: Path) -> list[Path]:
    """Write `ellipses_against_walker.png`."""
    return _save(draw_against_walker(), "ellipses-against-walker", output_dir)


def make_by_width(output_dir: Path) -> list[Path]:
    """Write `ellipses_by_width.png`."""
    return _save(draw_by_width(), "ellipses-by-width", output_dir)
