"""The figure of a search over several orbit heights, drawn from its folder.

    walkersim figure search runs/regional_delta       into runs/regional_delta/figures/

It shows the smallest constellation at each height, and beside it the smallest Walker Star of the
street-of-coverage formula where that applies (a region in the north, no ground stations).
"""

import argparse
from pathlib import Path

from matplotlib import pyplot as plt
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

from walkersim.config.result_folder import SEARCH, content_of
from walkersim.plotting.figures.designs import WalkerDesign, read_designs
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.stored_sweeps import sweep_origin
from walkersim.plotting.save import save_figure
from walkersim.plotting.stated_design import latitude_text
from walkersim.plotting.style import BLUE, ORANGE, apply_style, axis_label, figure_title
from walkersim.synthesis.sweep_files import SweepResult, read_sweep

FILE_NAME = "Smallest_Constellations.png"
FEWEST_HEIGHTS = 2


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the folder of the search to the command line."""
    parser.set_defaults(output=None)
    parser.epilog = "Without --output, the figure goes to the folder `figures` in the folder of the search."
    parser.add_argument(
        "search", type=_search_folder, metavar="SEARCH", help="folder of walkersim synthesize numerical"
    )


def make(output_dir: Path | None, search: Path) -> list[Path]:
    """Write `Smallest_Constellations.png`, or print why there is nothing to draw."""
    sweep = read_sweep(search)
    num_found = sum(altitude.selected is not None for altitude in sweep.altitudes)
    if num_found < FEWEST_HEIGHTS:
        print(f"Skipped {FILE_NAME}: it needs a design at {FEWEST_HEIGHTS} orbit heights or more")
        return []
    path = save_figure(
        draw(sweep),
        (output_dir or search / "figures") / FILE_NAME,
        command=figure_command("search", output=output_dir) + f" {search}",
        config=sweep.config,
        seed=sweep_origin(search).seed,
        notes=sweep_origin(search).sentence(),
    )
    return [path]


def draw(sweep: SweepResult) -> Figure:
    """Draw the number of satellites against orbit height."""
    config = sweep.config
    table = sweep.folder / "optimal_constellations.csv"
    found = read_designs(table, "walker_delta" if config.kind == "delta" else "walker_star_numerical")
    apply_style()
    figure, axes = plt.subplots()
    # The larger, open circles stay visible where both have the same count.
    _plot(axes, _formula_stars(table), "o", "Walker Star (Formula)", ORANGE, fillstyle="none")
    _plot(axes, found, ".", f"Walker {config.kind.capitalize()} (Search)", BLUE, markersize=10)
    axes.set(xlabel=axis_label("orbit height", "km"), ylabel=axis_label("total satellites", None))
    axes.yaxis.set_major_locator(MaxNLocator(integer=True))
    axes.set_ylim(0, None)
    axes.legend(loc="upper right")
    south, north = (latitude_text(latitude_deg) for latitude_deg in config.latitude_range_deg)
    parameters = {"latitude": f"{south} to {north}", "min. elevation": f"{config.min_elevation_deg:g}°"}
    axes.set_title(figure_title("smallest walker constellations", parameters))
    return figure


def _plot(
    axes: plt.Axes, designs: list[WalkerDesign], marker: str, label: str, color: str, **options: object
) -> None:
    if designs:
        heights_km = [design.orbit_height_km for design in designs]
        num_sats = [design.num_sats for design in designs]
        axes.plot(heights_km, num_sats, marker, color=color, label=label, **options)


def _formula_stars(table: Path) -> list[WalkerDesign]:
    """Return the Stars of the formula, or none where it does not apply."""
    try:
        return read_designs(table, "walker_star_analytical")
    except ValueError:
        return []


def _search_folder(text: str) -> Path:
    if content_of(text) != SEARCH:
        raise argparse.ArgumentTypeError(f"{text} is not the folder of a search")
    return Path(text)
