"""Figure of `docs/regional_designs.md`: what a design for the outline of a country saves, and how much of it
is left a little higher.

    walkersim figure regional-outlines

Each part shows one design, a dot, and the band's proven minimum at the heights about it, which is a
staircase. Drawn from `steps.csv` in `data/regional_designs/`.
"""

from pathlib import Path

from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.regional_designs import TABLES
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import BLUE, GREEN, apply_style, axis_label, figure_title

SHOWN = (("Greenland", "20.0", "15/1"), ("New Zealand's main islands", "25.0", "13/1"))
SMALL_PT = 9


def draw() -> Figure:
    """Draw both parts."""
    apply_style()
    figure, parts = plt.subplots(1, 2)
    rows = read_rows(TABLES / "steps.csv")
    for axes, shown in zip(parts, SHOWN, strict=True):
        of_design = [row for row in rows if (row["region"], row["min_elevation_deg"], row["track"]) == shown]
        _draw_steps(axes, sorted(of_design, key=lambda row: float(row["km_higher"])))
    figure.suptitle(
        figure_title("the band's minimum about the height of a design for an outline", {}),
        fontsize=12,
        fontweight="bold",
    )
    return figure


def _draw_steps(axes: Axes, rows: list[dict[str, str]]) -> None:
    """Draw the band's minimum over the height, and the design for the outline at its own height."""
    heights_km = [float(row["orbit_height_km"]) for row in rows]
    band_sats = [int(row["band_sats"]) for row in rows]
    (design,) = [row for row in rows if float(row["km_higher"]) == 0]
    # Between two heights of the table, 1 km or less apart, the minimum falls somewhere. The line has the
    # larger number up to the next height.
    axes.step(heights_km, band_sats, where="post", color=GREEN, label="Whole band")
    axes.plot(
        float(design["orbit_height_km"]),
        int(design["regional_sats"]),
        "o",
        color=BLUE,
        label="Design for the outline",
    )
    axes.set(xlabel=axis_label("orbit height", "km"), ylabel=axis_label("satellites", "number"))
    turns = design["track"].split("/")[0]
    elevation_deg = float(design["min_elevation_deg"])
    axes.set_title(f"{design['region']}\n{elevation_deg:.0f}°, {turns} Turns per Day", fontsize=10)
    axes.set_ylim(int(design["regional_sats"]) * 0.9, max(band_sats) * 1.1)
    axes.legend(fontsize=SMALL_PT, loc="upper right")


def make(output_dir: Path) -> list[Path]:
    """Write `regional_outlines.png`."""
    figure = draw()
    path = save_figure(
        figure,
        output_dir / "regional_outlines.png",
        command=figure_command("regional-outlines"),
        config={"tables": TABLES.relative_to(REPOSITORY).as_posix()},
        notes="From stored results: walkersim synthesize regional. docs/regional_designs.md explains them.",
    )
    plt.close(figure)
    return [path]
