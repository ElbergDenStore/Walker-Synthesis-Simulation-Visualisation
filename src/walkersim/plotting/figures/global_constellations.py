"""The constellations for global coverage: a Star, a Delta, and two Deltas combined (paper Table 5).

The composite has one Delta for the low latitudes and one for the high latitudes, which meet at 54.6 degrees.
There are three sets of designs:

- `corrected`, the default: the smallest Deltas with at most 25 planes that cover, each decided exactly. They
  are stored results of this program (`data/reviewer_experiments/`, whose README holds every setting).
- `any-planes`: the same with any number of planes and any inclination, often one satellite per plane.
- `paper`: the published ones, stored results of MATLAB gridsearches (data/global_constellations.csv in this
  folder). All four global Deltas have gaps, and so do three of the four composites.

The Stars follow from the street-of-coverage formula in both. A search over every plane spacing finds none
smaller with polar orbits and the same stagger.
"""

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, get_args

from walkersim.plotting.figures.designs import WalkerDesign, design_at, read_best_designs, read_designs
from walkersim.plotting.figures.output import figure_command, write_table
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.synthesis.analytical import WalkerStarDesign, design_walker_star

DesignSet = Literal["corrected", "any-planes", "paper"]
PAPER_DELTAS = Path(__file__).parent / "data" / "global_constellations.csv"
CORRECTED = REPOSITORY / "data/reviewer_experiments/global"
HEIGHTS_KM = (500, 700, 1000, 1200)
MIN_LATITUDE_DEG = 0.0
MIN_ELEVATION_DEG = 20.0


def add_designs_argument(parser: argparse.ArgumentParser) -> None:
    """Add the option that chooses between the corrected and the published Deltas."""
    parser.add_argument(
        "--designs",
        choices=get_args(DesignSet),
        default="corrected",
        help="the smallest Walker Deltas that cover, with at most 25 planes (default) or any number of them, "
        "or the published ones, most of which have gaps",
    )


add_arguments = add_designs_argument


@dataclass(frozen=True)
class GlobalConstellations:
    """The three ways to cover the globe from one orbit height."""

    star: WalkerStarDesign
    delta: WalkerDesign
    low_latitude_delta: WalkerDesign
    high_latitude_delta: WalkerDesign

    @property
    def composite_num_sats(self) -> int:
        """Satellites of the two regional Deltas together."""
        return self.low_latitude_delta.num_sats + self.high_latitude_delta.num_sats


def global_constellations(orbit_height_km: float, designs: DesignSet = "corrected") -> GlobalConstellations:
    """Return the constellations at one of the paper's four orbit heights."""
    star = design_walker_star(orbit_height_km * 1000, MIN_LATITUDE_DEG, MIN_ELEVATION_DEG)
    if designs == "paper":
        names = ("delta_global", "delta_low_latitude", "delta_high_latitude")
        deltas = [design_at(read_designs(PAPER_DELTAS, name), orbit_height_km) for name in names]
        return GlobalConstellations(star, *deltas)
    if designs == "any-planes":
        names = ("every_delta", "every_low_latitude", "every_high_latitude")
    else:
        # Inclinations go up to 80 degrees, as in the paper. From 500 km such an orbit never sees the pole, so
        # the limit there is 82 degrees.
        limit_deg = 82 if orbit_height_km == 500 else 80
        names = (f"delta_to_{limit_deg}deg", "low_latitude_in_ranges", "high_latitude_in_ranges")
    deltas = [read_best_designs(CORRECTED / f"{name}.csv")[orbit_height_km] for name in names]
    return GlobalConstellations(star, *deltas)


def make(output_dir: Path, designs: DesignSet = "corrected") -> list[Path]:
    """Write `table-global-constellations.tex`."""
    path = write_table(
        output_dir / "table-global-constellations.tex",
        TABLE.replace("ROWS", "\n".join(table_row(height_km, designs) for height_km in HEIGHTS_KM)),
        command=figure_command("table-global-constellations", designs=designs_option(designs)),
        notes=f"Walker Deltas: {origin_of_deltas(designs)}. Walker Stars: computed now.",
    )
    return [path]


def designs_option(designs: DesignSet) -> str | None:
    """Return the option for the command that makes a figure again, or None if it need not be given."""
    return None if designs == "corrected" else designs


def origin_of_deltas(designs: DesignSet) -> str:
    """Return where the Deltas come from, for the notes of a figure."""
    if designs == "paper":
        return (
            "stored results of MATLAB gridsearches of May 2026, as published; seven of the twelve have gaps"
        )
    planes = "any number of planes" if designs == "any-planes" else "at most 25 planes"
    return f"stored results of this program, data/reviewer_experiments/global, {planes}, each proven to cover"


def table_row(orbit_height_km: float, designs: DesignSet) -> str:
    """Return one line of the table: height, Star, Delta, composite total and its two parts."""
    row = global_constellations(orbit_height_km, designs)
    cells = [
        f"{orbit_height_km:g}",
        _cell(row.star),
        _cell(row.delta),
        f"{row.composite_num_sats}",
        _cell(row.low_latitude_delta),
        _cell(row.high_latitude_delta),
    ]
    return f"    {' & '.join(cells)} \\\\"


def _cell(design: WalkerDesign | WalkerStarDesign) -> str:
    r"""Return total/planes and inclination, for example "112/8 90\textdegree{}"."""
    return rf"{design.num_sats}/{design.num_planes} {design.inclination_deg:.0f}\textdegree{{}}"


TABLE = r"""
\begin{table}[!b]
  \caption{Optimal constellation parameters at each orbital altitude. Each entry shows $T$/$P$ (total satellites/planes) and inclination $i$. The composite constellation combines two regional Walker-Delta constellations (0--54.6\textdegree{} and 54.6--90\textdegree{}); $T$ is their combined count.}
  \label{tab:constellation_params}
  \centering
  \renewcommand{\arraystretch}{1.2}
  \begin{tabular}{c|l|l|r|l|l}
    \hline\hline
    & \textbf{Star} & \textbf{Delta} & \multicolumn{3}{c}{\textbf{Composite}} \\
    \textbf{Alt.~(km)} & $T$/$P$ $i$ & $T$/$P$ $i$ & $T$ & 0\textdegree{}--54.6\textdegree{} & 54.6\textdegree{}--90\textdegree{} \\
    \hline
ROWS
    \hline\hline
  \end{tabular}
\end{table}
"""  # noqa: E501
