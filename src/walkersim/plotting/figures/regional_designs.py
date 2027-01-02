"""Figure of `docs/regional_designs.md`: how many satellites a constellation for one place, or for one narrow
region, saves against the smallest one for the whole band of its latitudes.

    walkersim figure regional-designs

Left, for a single place, by latitude. Right, for a piece of the parallel of 30 degrees, by its width. Both
are drawn from the tables in `data/regional_designs/`.
"""

from pathlib import Path

from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import BLUE, GREEN, ORANGE, apply_style, axis_label, figure_title

TABLES = REPOSITORY / "data/regional_designs"
TURNS_SHOWN = ((15, BLUE), (13, ORANGE))
TURNS_OF_WIDTHS = 15
SMALL_PT = 9
BELOW = {"loc": "upper center", "bbox_to_anchor": (0.5, -0.22)}
"""Where a legend hides no point."""
SIZE_in = (6, 5)
"""Higher than other figures, for the legends below the axes."""


def draw() -> Figure:
    """Draw both parts."""
    apply_style()
    figure, (by_latitude, by_width) = plt.subplots(1, 2, width_ratios=(1.2, 1), figsize=SIZE_in)
    _draw_by_latitude(by_latitude)
    _draw_by_width(by_width)
    figure.suptitle(
        figure_title("one region against the whole band of its latitudes", {"min. elevation": "20°"}),
        fontsize=12,
        fontweight="bold",
    )
    return figure


def _draw_by_latitude(axes: Axes) -> None:
    """Draw what the best design found saves for one place, and what the lower bound leaves possible. Circles
    are filled where no regional Walker Delta on the track is proven to save more."""
    rows = read_rows(TABLES / "places.csv")
    for turns, color in TURNS_SHOWN:
        of_track = [row for row in rows if row["track"] == f"{turns}/1"]
        latitudes = [float(row["south_deg"]) for row in of_track]
        walker = [float(row["saved_pct"]) for row in of_track]
        irregular = [
            100 * int(row["irregular_saved_sats"]) / int(row["irregular_band_sats"]) for row in of_track
        ]
        at_most = [100 * (1 - int(row["lower_bound"]) / int(row["band_sats"])) for row in of_track]
        axes.plot(latitudes, at_most, ":", color=color)
        axes.plot(latitudes, walker, "-", color=color, label=f"{turns} turns per day")
        for row, latitude, saved in zip(of_track, latitudes, walker, strict=True):
            is_most = row["saved_sats"] == row["walkers_save_at_most"] and row["num_undecided_layouts"] == "0"
            axes.plot(latitude, saved, "o", color=color, fillstyle="full" if is_most else "none")
        shown = [(x, y) for x, y in zip(latitudes, irregular, strict=True) if y > 0]
        axes.plot(*zip(*shown, strict=True), "x", color="black", markersize=6, zorder=3)
    axes.plot([], [], "o", color="gray", label="Walker, most that is possible")
    axes.plot([], [], "o", color="gray", fillstyle="none", label="Walker, most found")
    axes.plot([], [], "x", color="black", markersize=6, label="Irregular, best found")
    axes.plot([], [], ":", color="gray", label="Limit at the same height")
    axes.set(
        xlabel=axis_label("latitude", "deg"),
        ylabel=axis_label("satellites saved", "%"),
        xticks=(0, 20, 40, 60, 80),
        ylim=(-1, 30),
    )
    axes.set_title("One Single Place", fontsize=10)
    axes.legend(fontsize=SMALL_PT, **BELOW)


def _draw_by_width(axes: Axes) -> None:
    """Draw the satellites that a piece of a parallel needs, and those of the band at the same heights."""
    rows = sorted(read_rows(TABLES / "widths.csv"), key=lambda row: float(row["width_deg"]))
    widths = [float(row["width_deg"]) for row in rows]
    axes.plot(widths, [int(row["band_sats"]) for row in rows], "s--", color=GREEN, label="Whole band")
    axes.plot(widths, [int(row["regional_sats"]) for row in rows], "o-", color=BLUE, label="Region")
    between_tracks_deg = 360 / TURNS_OF_WIDTHS
    axes.axvline(between_tracks_deg, color="gray", linewidth=1)
    axes.text(
        between_tracks_deg - 0.5, 66.5, "distance between tracks", rotation=90, fontsize=SMALL_PT, ha="right"
    )
    axes.set(
        xlabel=axis_label("width of the region", "deg"),
        ylabel=axis_label("satellites", "number"),
        xlim=(-1, 30),
        ylim=(66, 80),
    )
    axes.set_title(f"At 30° Latitude, {TURNS_OF_WIDTHS} Turns per Day", fontsize=10)
    axes.legend(fontsize=SMALL_PT, **BELOW)


def make(output_dir: Path) -> list[Path]:
    """Write `regional_designs.png`."""
    figure = draw()
    path = save_figure(
        figure,
        output_dir / "regional_designs.png",
        command=figure_command("regional-designs"),
        config={"tables": TABLES.relative_to(REPOSITORY).as_posix(), "min_elevation_deg": 20.0},
        notes="From stored results: walkersim synthesize regional. docs/regional_designs.md explains them.",
    )
    plt.close(figure)
    return [path]
