"""Which constellations cover the region at one orbit height (paper Fig. 8).

Three views of one grid search: planes against satellites per plane, inclination against satellite count,
and phasing against planes. Each shows every combination that was simulated as a grey cross and every design
that covers the region as a coloured point on top. Designs that share a place are spread out a little.

The default result is a search of its own at 1000 km that goes on until 500 designs are found; `--result`
takes any other folder written by `gridsearch_files.write_gridsearch`.
"""

import argparse
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

from walkersim.angle_text import latitude_text
from walkersim.config.backhaul import describe_backhaul
from walkersim.plotting.figures.gridsearch_files import StoredGridsearch, read_gridsearch
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import add_colorbar, apply_style, axis_label, figure_title

DEFAULT_RESULT = Path(__file__).parents[4] / "data" / "gridsearch" / "regional_delta_1000km_target500"
MAX_SPREAD = 0.2
"""Largest shift of a point that shares its place with others, in planes or satellites."""
CROSS_COLOR = "#BBBBBB"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the option of these figures."""
    parser.add_argument(
        "--result", type=Path, default=DEFAULT_RESULT, metavar="DIR", help="folder of a stored grid search"
    )


@dataclass(frozen=True, eq=False)
class CandidatePoints:
    """What one of the figures shows. `x` and `y` are true values, before points are spread out."""

    evaluated_xy: np.ndarray
    """Each combination of x and y that was simulated, once, `[combination, 2]`."""
    x: np.ndarray
    """`[design]`, one per design that covers the region."""
    y: np.ndarray
    num_sats: np.ndarray

    @property
    def is_smallest(self) -> np.ndarray:
        """Whether a design has the fewest satellites of all that cover the region, `[design]`."""
        return self.num_sats == self.num_sats.min()


def architecture_points(search: StoredGridsearch) -> CandidatePoints:
    """Return planes (x) against satellites per plane (y)."""
    return _points(search, lambda designs: (designs["num_planes"], designs["sats_per_plane"]))


def inclination_points(search: StoredGridsearch) -> CandidatePoints:
    """Return inclination in degrees (x) against satellite count (y)."""
    return _points(search, lambda designs: (designs["inclination_deg"], designs["num_sats"]))


def phasing_points(search: StoredGridsearch) -> CandidatePoints:
    """Return planes (x) against the phasing angle 360 F / P in degrees (y).

    At 0 degrees the satellites of neighbouring planes are in phase, at 180 half a spacing apart.
    """
    return _points(
        search,
        lambda designs: (designs["num_planes"], 360 * designs["phasing"] / designs["num_planes"]),
    )


def _points(
    search: StoredGridsearch, coordinates: Callable[[np.ndarray], tuple[np.ndarray, np.ndarray]]
) -> CandidatePoints:
    """Apply `coordinates`, a function from candidates to their x and y, to the whole search."""
    x, y = coordinates(search.passing)
    return CandidatePoints(
        evaluated_xy=np.unique(np.column_stack(coordinates(search.evaluated)), axis=0),
        x=x,
        y=y,
        num_sats=search.passing["num_sats"],
    )


def spread(points: CandidatePoints, seed: int) -> np.ndarray:
    """Return random shifts, `[design, 2]`, that make points at the same place visible side by side.

    Points at one place, n of them, are shifted by up to 0.02 sqrt(n - 1), at most
    `MAX_SPREAD`. The shifts are meant for axes with whole numbers; the caller drops the others.
    """
    _, place, num_at_place = np.unique(
        np.column_stack([points.x, points.y]), axis=0, return_inverse=True, return_counts=True
    )
    largest_shift = np.minimum(MAX_SPREAD, 0.02 * np.sqrt(num_at_place[place] - 1))
    random = np.random.default_rng(seed)
    return largest_shift[:, None] * random.uniform(-1, 1, (len(points.x), 2))


def draw(
    points: CandidatePoints, search: StoredGridsearch, subject: str, spread_x: bool, spread_y: bool
) -> Figure:
    """Draw the crosses and the designs, coloured by satellite count, the smallest on top as diamonds."""
    shift = spread(points, search.config.seed) * [spread_x, spread_y]
    color_scale = {"vmin": points.num_sats.min(), "vmax": points.num_sats.max()}

    apply_style()
    figure, axes = plt.subplots()
    axes.scatter(*points.evaluated_xy.T, marker="x", s=14, color=CROSS_COLOR, linewidths=0.7, zorder=2)
    for is_shown, marker, size, zorder in (
        (~points.is_smallest, "o", 30, 3),
        (points.is_smallest, "D", 42, 4),
    ):
        # Larger constellations are drawn first, so that the smaller ones stay visible.
        order = np.flatnonzero(is_shown)[::-1]
        drawn = axes.scatter(
            points.x[order] + shift[order, 0],
            points.y[order] + shift[order, 1],
            c=points.num_sats[order],
            marker=marker,
            s=size,
            edgecolors="black",
            linewidths=0.5,
            zorder=zorder,
            **color_scale,
        )
    colorbar = add_colorbar(drawn, axes, "satellite count", None)
    colorbar.ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    axes.set_title(figure_title(subject, title_parameters(search)))
    return figure


def title_parameters(search: StoredGridsearch) -> dict[str, str]:
    """Return what the title says about the search."""
    south_deg, north_deg = search.config.latitude_range_deg
    backhaul = search.config.backhaul
    return {
        "orbit height": f"{search.orbit_height_m / 1000:g} km",
        "latitude": f"{latitude_text(south_deg)} to {latitude_text(north_deg)}",
        "min. elevation": f"{search.config.min_elevation_deg:g}°",
        "covering designs": f"{len(search.passing)} of {len(search.evaluated):,} Simulated",
        **({} if backhaul is None else {"backhaul": describe_backhaul(backhaul)}),
    }


def add_legend(figure: Figure, **placement) -> None:
    """Explain the three markers. The colours are those of the ends of the colour scale."""
    colormap = plt.get_cmap()
    outline = {"linestyle": "none", "markeredgecolor": "black", "markeredgewidth": 0.5}
    handles = [
        Line2D([], [], linestyle="none", marker="x", color=CROSS_COLOR, label="Simulated"),
        Line2D([], [], marker="o", color=colormap(0.7), label="Covers Region", **outline),
        Line2D([], [], marker="D", color=colormap(0.0), label="Smallest Size", **outline),
    ]
    figure.axes[0].legend(handles=handles, **placement).set_zorder(5)


def make_planes(output_dir: Path, result: Path = DEFAULT_RESULT) -> list[Path]:
    """Write `num_plane_sats_per_plane.png`."""
    search = read_gridsearch(result)
    subject = "planes and satellites per plane that cover the region"
    figure = draw(architecture_points(search), search, subject, spread_x=True, spread_y=True)
    figure.axes[0].set(
        xlabel=axis_label("planes", None),
        ylabel=axis_label("satellites per plane", None),
        xlim=(0, None),
        ylim=(0, None),
    )
    add_legend(figure, loc="upper right")
    return _save(figure, output_dir / "num_plane_sats_per_plane.png", "gridsearch-planes", search, result)


def make_inclination(output_dir: Path, result: Path = DEFAULT_RESULT) -> list[Path]:
    """Write `inclination.png`."""
    search = read_gridsearch(result)
    subject = "inclinations that cover the region"
    figure = draw(inclination_points(search), search, subject, spread_x=False, spread_y=True)
    figure.axes[0].set(
        xlabel=axis_label("inclination", "deg"),
        ylabel=axis_label("satellite count", None),
    )
    _add_room_for_legend(figure, below=0.15)
    add_legend(figure, loc="lower center", ncols=3)
    return _save(figure, output_dir / "inclination.png", "gridsearch-inclination", search, result)


def make_phasing(output_dir: Path, result: Path = DEFAULT_RESULT) -> list[Path]:
    """Write `phasing.png`."""
    search = read_gridsearch(result)
    subject = "phasing that covers the region"
    figure = draw(phasing_points(search), search, subject, spread_x=True, spread_y=False)
    figure.axes[0].set(
        xlabel=axis_label("planes", None),
        ylabel=axis_label(r"phasing $360°\,F/P$", "deg"),
        xlim=(0, None),
        ylim=(-12, 360),
        yticks=np.arange(0, 361, 45),
    )
    _add_room_for_legend(figure, above=0.15)
    add_legend(figure, loc="upper center", ncols=3)
    return _save(figure, output_dir / "phasing.png", "gridsearch-phasing", search, result)


def _add_room_for_legend(figure: Figure, below: float = 0, above: float = 0) -> None:
    """Extend the y axis by these shares of its length, because the points fill the whole plot."""
    axes = figure.axes[0]
    low, high = axes.get_ylim()
    axes.set_ylim(low - below * (high - low), high + above * (high - low))


def _save(figure: Figure, path: Path, name: str, search: StoredGridsearch, result: Path) -> list[Path]:
    is_default = result == DEFAULT_RESULT
    return [
        save_figure(
            figure,
            path,
            command=figure_command(name, result=None if is_default else result),
            config={
                "result": result.name,
                "orbit_height_m": search.orbit_height_m,
                "search": asdict(search.config),
            },
            seed=search.config.seed,
            notes="A stored grid search of this program, not of MATLAB. Every candidate from "
            "min_num_sats to the largest satellite count shown was simulated. Points at the same place "
            "are spread out at random.",
        )
    ]
