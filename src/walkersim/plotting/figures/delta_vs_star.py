"""The smallest Walker Delta against the smallest Walker Star (paper Fig. 9 and Table 4).

The Deltas come from a file with the result of an altitude sweep, the Stars from the street-of-coverage
formula. The default file is the sweep behind the paper; `--sweep` takes any other file with the same
columns, for example data/optimal_constellations.csv.
"""

import argparse
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.config import load_preset
from walkersim.plotting.figures.designs import WalkerDesign, design_at, read_designs
from walkersim.plotting.figures.output import figure_command, write_table
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import BLUE, ORANGE, apply_style, axis_label, figure_title
from walkersim.synthesis.analytical import WalkerStarDesign, design_walker_star

PAPER_SWEEP = Path(__file__).parents[4] / "data" / "paper_delta_sweep.csv"
TABLE_HEIGHTS_KM = (500, 700, 1000, 1200)

PAPER_SWEEP_NOTES = (
    "Walker Deltas: stored result of the MATLAB sweep of 2026-05-22 (data/paper_delta_sweep.csv). "
    "Walker Stars: computed now."
)


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the options of this figure and this table."""
    parser.add_argument(
        "--sweep",
        type=Path,
        default=PAPER_SWEEP,
        metavar="CSV",
        help="Walker Deltas of an altitude sweep for the region of the preset regional_delta",
    )


@dataclass(frozen=True)
class Comparison:
    """The smallest Star and the smallest Delta at one orbit height."""

    star: WalkerStarDesign
    delta: WalkerDesign

    @property
    def sats_saved(self) -> int:
        """How many satellites fewer the Delta has. Negative if it has more."""
        return self.star.total_sats - self.delta.total_sats

    @property
    def saving_pct(self) -> float:
        """The saving in percent of the Star's satellites."""
        return 100 * self.sats_saved / self.star.total_sats


def compare(deltas: list[WalkerDesign]) -> list[Comparison]:
    """Return each Delta with the smallest Star at its height, for the paper's region."""
    region = load_preset("regional_delta")
    return [
        Comparison(
            star=design_walker_star(
                delta.orbit_height_km * 1000, region.latitude_range_deg[0], region.min_elevation_deg
            ),
            delta=delta,
        )
        for delta in deltas
    ]


def draw(comparisons: list[Comparison]) -> Figure:
    """Draw the satellite counts of both types against orbit height."""
    region = load_preset("regional_delta")
    heights_km = np.array([row.delta.orbit_height_km for row in comparisons])

    apply_style()
    figure, axes = plt.subplots()
    # Larger, open circles for the Star stay visible where both have the same count.
    star_sats = [row.star.total_sats for row in comparisons]
    delta_sats = [row.delta.total_sats for row in comparisons]
    axes.plot(
        heights_km,
        star_sats,
        "o",
        color=ORANGE,
        fillstyle="none",
        markeredgewidth=1.2,
        label="Walker Star (Analytical)",
    )
    axes.plot(heights_km, delta_sats, ".", color=BLUE, label="Walker Delta (Numerical)")
    axes.set(xlabel=axis_label("orbit height", "km"), ylabel=axis_label("total satellites", None))
    axes.legend(loc="upper right")
    south_deg, north_deg = region.latitude_range_deg
    parameters = {
        "latitude": f"{south_deg:.1f}° to {north_deg:.1f}°",
        "min. elevation": f"{region.min_elevation_deg:g}°",
    }
    axes.set_title(figure_title("smallest walker constellations", parameters))
    return figure


def make_figure(output_dir: Path, sweep: Path = PAPER_SWEEP) -> list[Path]:
    """Write `Comparison_Delta_Star.png`."""
    region = load_preset("regional_delta")
    path = save_figure(
        draw(compare(read_designs(sweep, "walker_delta"))),
        output_dir / "Comparison_Delta_Star.png",
        command=_command("delta-vs-star", sweep),
        config={
            "sweep": sweep.name,
            "latitude_range_deg": region.latitude_range_deg,
            "min_elevation_deg": region.min_elevation_deg,
        },
        notes=_notes(sweep),
    )
    return [path]


def make_table(output_dir: Path, sweep: Path = PAPER_SWEEP) -> list[Path]:
    """Write `table-walker-comparison.tex`."""
    deltas = read_designs(sweep, "walker_delta")
    comparisons = compare([design_at(deltas, height_km) for height_km in TABLE_HEIGHTS_KM])
    path = write_table(
        output_dir / "table-walker-comparison.tex",
        TABLE.replace("ROWS", "\n".join(table_row(comparison) for comparison in comparisons)),
        command=_command("table-walker-comparison", sweep),
        notes=_notes(sweep),
    )
    return [path]


def table_row(comparison: Comparison) -> str:
    """Return one line of the table: height, Star (T, P, S, i), Delta (T, P, S, F, i), difference."""
    star, delta = comparison.star, comparison.delta
    cells = [
        f"{delta.orbit_height_km:g}",
        f"{star.total_sats}",
        f"{star.num_planes}",
        f"{star.sats_per_plane}",
        f"{star.inclination_deg:.0f}",
        f"{delta.total_sats}",
        f"{delta.num_planes}",
        f"{delta.sats_per_plane}",
        f"{delta.phasing:g}",
        f"{delta.inclination_deg:.2f}",
        f"{comparison.sats_saved}",
        rf"{comparison.saving_pct:.1f}\%",
    ]
    return f"    {' & '.join(cells)} \\\\"


def _command(name: str, sweep: Path) -> str:
    return figure_command(name, sweep=None if sweep == PAPER_SWEEP else sweep)


def _notes(sweep: Path) -> str:
    if sweep == PAPER_SWEEP:
        return PAPER_SWEEP_NOTES
    return f"Walker Deltas: read from {sweep}. Walker Stars: computed now."


TABLE = r"""
\begin{table}[!t]
  \caption{Walker Constellation Comparison for Subset of Orbital Altitudes}
  \label{tab:walker_comparison}
  \centering
  \renewcommand{\arraystretch}{1.2}
  \begin{tabular}{c|cccc|ccccc|cc}
    \hline\hline
    & \multicolumn{4}{c|}{\textbf{Walker-Star (SOC)}}
    & \multicolumn{5}{c|}{\textbf{Walker-Delta}}
    & \multicolumn{2}{c}{\textbf{Difference}} \\
    \textbf{Alt.} & $T$ & $P$ & $S$ & $i$ (°)
    & $T$ & $P$ & $S$ & $F$ & $i$ (°)
    & $\Delta T$ & \% \\
    \textbf{(km)} & & & & & & & & & & & \\
    \hline
ROWS
    \hline\hline
  \end{tabular}
\end{table}
"""
