"""The constellations for global coverage: a Star, a Delta, and two Deltas combined (paper Table 5).

The composite has one Delta for the low latitudes and one for the high latitudes, which meet at 54°35'.
There are three sets of designs:

- `corrected`, the default: the smallest Deltas that cover with at most 25 planes and inclinations up to 82
  degrees, each decided exactly. They are stored results of this program (`data/reviewer_experiments/`,
  whose README holds every setting).
- `any-planes`: the same with any number of planes and any inclination, often one satellite per plane.
- `paper`: the published ones, stored results of MATLAB gridsearches (data/global_constellations.csv in this
  folder). All four global Deltas have gaps, and so do three of the four composites. The table marks them.

The Stars follow from the street-of-coverage formula in all three. A search over every plane spacing finds
none smaller with polar orbits and the same stagger.

The table states each design so that it covers as printed (stated_design.py).
"""

import argparse
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Literal, get_args

from walkersim.exact_coverage.exact_check import ZoneRequirement
from walkersim.plotting.figures.designs import WalkerDesign, design_at, read_best_designs, read_designs
from walkersim.plotting.figures.output import figure_command, write_table
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.plotting.stated_design import (
    PrintedDesign,
    as_printed,
    gap_footnote,
    latitude_in_latex,
)
from walkersim.synthesis.analytical import WalkerStarDesign, design_walker_star
from walkersim.synthesis.smallest.layouts import star_to_check

DesignSet = Literal["corrected", "any-planes", "paper"]
PAPER_DELTAS = Path(__file__).parent / "data" / "global_constellations.csv"
CORRECTED = REPOSITORY / "data/reviewer_experiments/global"
HEIGHTS_KM = (500, 700, 1000, 1200)
DIVISION_DEG = 54 + 35 / 60
"""The latitude at which the two Deltas of the composite meet."""
GLOBE_DEG = (0.0, 90.0)
"""One hemisphere is enough: half an orbit later every satellite is exactly opposite."""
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

    @cached_property
    def printed(self) -> tuple[PrintedDesign, PrintedDesign, PrintedDesign, PrintedDesign]:
        """Return the Star, the Delta and the two shells as the table states them, each for its own band."""
        globe, low_latitudes, high_latitudes = (
            ZoneRequirement(band_deg, MIN_ELEVATION_DEG)
            for band_deg in (GLOBE_DEG, (GLOBE_DEG[0], DIVISION_DEG), (DIVISION_DEG, GLOBE_DEG[1]))
        )
        return (
            as_printed(star_to_check(self.star), globe),
            as_printed(self.delta.to_check(), globe),
            as_printed(self.low_latitude_delta.to_check(), low_latitudes),
            as_printed(self.high_latitude_delta.to_check(), high_latitudes),
        )


def global_constellations(orbit_height_km: float, designs: DesignSet = "corrected") -> GlobalConstellations:
    """Return the constellations at one of the paper's four orbit heights."""
    star = design_walker_star(orbit_height_km * 1000, GLOBE_DEG[0], MIN_ELEVATION_DEG)
    if designs == "paper":
        names = ("delta_global", "delta_low_latitude", "delta_high_latitude")
        deltas = [design_at(read_designs(PAPER_DELTAS, name), orbit_height_km) for name in names]
        return GlobalConstellations(star, *deltas)
    if designs == "any-planes":
        names = ("every_delta", "every_low_latitude", "every_high_latitude")
    else:
        # One limit for all heights. The paper's 80 degrees cannot be it: from 500 km such an orbit never sees
        # the pole.
        names = ("delta_to_82deg", "low_latitude_in_ranges", "high_latitude_in_ranges")
    deltas = [read_best_designs(CORRECTED / f"{name}.csv")[orbit_height_km] for name in names]
    return GlobalConstellations(star, *deltas)


def make(output_dir: Path, designs: DesignSet = "corrected") -> list[Path]:
    """Write `table-global-constellations.tex`."""
    constellations = [global_constellations(height_km, designs) for height_km in HEIGHTS_KM]
    rows = "\n".join(map(table_row, constellations))
    table = TABLE.replace("ROWS", rows).replace("FOOTNOTE", gap_footnote(rows, num_columns=6))
    table = table.replace("FAMILY", FAMILIES[designs]).replace("DIVISION", latitude_in_latex(DIVISION_DEG))
    path = write_table(
        output_dir / "table-global-constellations.tex",
        table.replace("MIN_ELEVATION", latitude_in_latex(MIN_ELEVATION_DEG)),
        command=figure_command("table-global-constellations", designs=designs_option(designs)),
        notes=f"Walker Deltas: {origin_of_deltas(designs)}. Walker Stars: computed now.",
        designs=[design for row in constellations for design in row.printed],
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
    planes = (
        "any number of planes"
        if designs == "any-planes"
        else "at most 25 planes, inclination at most 82 degrees"
    )
    return f"stored results of this program, data/reviewer_experiments/global, {planes}, each proven to cover"


def table_row(row: GlobalConstellations) -> str:
    """Return one line of the table: height, Star, Delta, composite total and its two parts."""
    star, delta, low_latitude_delta, high_latitude_delta = map(_cell, row.printed)
    height = f"{row.delta.orbit_height_km:g}"
    cells = [height, star, delta, f"{row.composite_num_sats}", low_latitude_delta, high_latitude_delta]
    return f"    {' & '.join(cells)} \\\\"


def _cell(printed: PrintedDesign) -> str:
    r"""Return total/planes/phasing and inclination, for example "112/8/4 90\textdegree{}"."""
    return rf"{printed.walker_notation} {printed.inclination}\textdegree{{}}{printed.mark}"


FAMILIES: dict[DesignSet, str] = {
    "corrected": r"The Deltas are the smallest that cover with $P \leq 25$ and $i \leq 82$\textdegree{}.",
    "any-planes": "The Deltas are the smallest that cover with any number of planes and any inclination.",
    "paper": "The Deltas are the published ones.",
}
"""What the caption says about the Deltas."""

TABLE = r"""
\begin{table*}[!t]
  \caption{Constellations for global coverage at each orbital altitude, minimum elevation MIN_ELEVATION. Each entry shows $T$/$P$/$F$ (satellites, planes and phasing; $T/P$ satellites per plane) and inclination $i$. FAMILY The planes of a Star are spaced by the exact street-of-coverage formula, and neighbouring planes are shifted by half a satellite spacing ($F = P/2$). The composite constellation combines two regional Walker-Delta constellations, each of which covers its own band of latitudes; $T$ is their combined count.}
  \label{tab:constellation_params}
  \centering
  \renewcommand{\arraystretch}{1.2}
  \begin{tabular}{c|l|l|r|l|l}
    \hline\hline
    & \textbf{Star} & \textbf{Delta} & \multicolumn{3}{c}{\textbf{Composite}} \\
    \textbf{Alt.~(km)} & $T$/$P$/$F$ $i$ & $T$/$P$/$F$ $i$ & $T$ & 0\textdegree{}--DIVISION & DIVISION--90\textdegree{} \\
    \hline
ROWS
    \hline\hline
FOOTNOTE  \end{tabular}
\end{table*}
"""  # noqa: E501
