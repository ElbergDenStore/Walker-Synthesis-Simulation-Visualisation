"""The figure of a search over several orbit heights, drawn from its folder.

    walkersim figure search runs/regional_delta                         into runs/regional_delta/figures/
    walkersim figure search runs/regional_delta --compare runs/star     two searches of one region

It shows the smallest constellation at each height, and beside it that of the other search. Without another
search it is the smallest Walker Star of the street-of-coverage formula, where that applies (a region in the
north, no ground stations).
"""

import argparse
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from matplotlib import pyplot as plt
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

from walkersim.angle_text import latitude_text
from walkersim.config.result_folder import SEARCH, content_of
from walkersim.plotting.figures.designs import WalkerDesign, read_designs
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.stored_sweeps import sweep_origin
from walkersim.plotting.plain_words import ARRANGEMENTS, TERMS, at_least_in_view
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import BLUE, ORANGE, apply_style, axis_label, figure_title
from walkersim.synthesis.sweep_files import SweepResult, read_sweep

FILE_NAME = "Smallest_Constellations.png"
FEWEST_HEIGHTS = 2
TABLE = "optimal_constellations.csv"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the folder of the search to the command line."""
    parser.set_defaults(output=None)
    parser.epilog = "Without --output, the figure goes to the folder `figures` in the folder of the search."
    parser.add_argument(
        "search", type=_search_folder, metavar="SEARCH", help="folder of walkersim synthesize numerical"
    )
    parser.add_argument(
        "--compare",
        type=_search_folder,
        metavar="SEARCH",
        help="show this search too: the same region, with the other kind of constellation",
    )
    parser.add_argument(
        "--plain", action="store_true", help="title and legend for people who do not work with satellites"
    )


def make(
    output_dir: Path | None, search: Path, compare: Path | None = None, plain: bool = False
) -> list[Path]:
    """Write `Smallest_Constellations.png`, or print why there is nothing to draw."""
    sweeps = [read_sweep(folder) for folder in (search, compare) if folder is not None]
    if len(sweeps) == 2 and _question(sweeps[0]) != _question(sweeps[1]):
        raise SystemExit("walkersim figure search: the two searches are not of the same region")
    if len({sweep.config.min_satellites_in_view for sweep in sweeps}) > 1:
        raise SystemExit(
            "walkersim figure search: the two searches do not want the same number of satellites in view"
        )
    num_found = max(sum(altitude.selected is not None for altitude in sweep.altitudes) for sweep in sweeps)
    if num_found < FEWEST_HEIGHTS:
        print(f"Skipped {FILE_NAME}: it needs a design at {FEWEST_HEIGHTS} orbit heights or more")
        return []
    command = figure_command("search", output=output_dir, compare=compare) + f" {search}"
    path = save_figure(
        draw(sweeps, is_plain=plain),
        (output_dir or search / "figures") / FILE_NAME,
        command=command + (" --plain" if plain else ""),
        config=sweeps[0].config if compare is None else {s.folder.name: asdict(s.config) for s in sweeps},
        seed=sweep_origin(search).seed,
        notes=" ".join(sweep_origin(sweep.folder).sentence() for sweep in sweeps),
    )
    return [path]


def draw(sweeps: Sequence[SweepResult], is_plain: bool = False) -> Figure:
    """Draw the number of satellites against orbit height, from one search or two."""
    apply_style()
    figure, axes = plt.subplots()
    # The larger, open circles stay visible where both have the same count.
    if len(sweeps) == 2:
        _plot(axes, _found(sweeps[1]), "o", _name_of(sweeps[1], is_plain), ORANGE, fillstyle="none")
    elif not is_plain:
        formula = _formula_stars(sweeps[0].folder / TABLE)
        _plot(axes, formula, "o", "Walker Star (Formula)", ORANGE, fillstyle="none")
    _plot(axes, _found(sweeps[0]), ".", _name_of(sweeps[0], is_plain), BLUE, markersize=10)
    axes.yaxis.set_major_locator(MaxNLocator(integer=True))
    axes.set_ylim(0, None)
    axes.legend(loc="upper right")
    needed = sweeps[0].config.min_satellites_in_view
    if is_plain:
        axes.set(xlabel=f"{TERMS.orbit_height.capitalize()} (km)", ylabel="Satellites needed")
        purpose = "" if needed == 1 else f"\nfor {at_least_in_view(needed)}"
        axes.set_title(f"Satellites needed at each height{purpose}")
        return figure
    axes.set(xlabel=axis_label("orbit height", "km"), ylabel=axis_label("total satellites", None))
    config = sweeps[0].config
    south, north = (latitude_text(latitude_deg) for latitude_deg in config.latitude_range_deg)
    parameters = {"latitude": f"{south} to {north}", "min. elevation": f"{config.min_elevation_deg:g}°"}
    if needed > 1:
        parameters["in view"] = f"at least {needed}"
    axes.set_title(figure_title("smallest walker constellations", parameters))
    return figure


def _question(sweep: SweepResult) -> tuple:
    """Return what two searches must have in common to be compared."""
    config = sweep.config
    return config.latitude_range_deg, config.longitude_range_deg, config.min_elevation_deg, config.backhaul


def _name_of(sweep: SweepResult, is_plain: bool) -> str:
    kind = sweep.config.kind
    return ARRANGEMENTS[kind] if is_plain else f"Walker {kind.capitalize()} (Search)"


def _found(sweep: SweepResult) -> list[WalkerDesign]:
    """Return the smallest design of a search at each height."""
    kind = "walker_delta" if sweep.config.kind == "delta" else "walker_star_numerical"
    try:
        return read_designs(sweep.folder / TABLE, kind)
    except ValueError:  # none at any height
        return []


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
