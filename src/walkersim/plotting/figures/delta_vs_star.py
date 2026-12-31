"""The smallest Walker Delta against the smallest Walker Star (paper Fig. 9 and Table 4).

The Deltas come from the table of an altitude sweep, the Stars from the street-of-coverage formula. The
default is the sweep of this program; `--sweep data/paper_delta_sweep.csv` shows the one behind the published
paper.
"""

from dataclasses import asdict, dataclass
from functools import cached_property
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.angle_text import latitude_text
from walkersim.config import load_preset
from walkersim.exact_coverage.exact_check import ZoneRequirement
from walkersim.geometry.plane_spacing import PlaneSpacingRule
from walkersim.plotting.figures.designs import WalkerDesign, design_at
from walkersim.plotting.figures.output import figure_command, write_table
from walkersim.plotting.figures.stored_sweeps import (
    DELTA_SWEEP,
    add_arguments,
    option_unless_default,
    read_deltas,
    sweep_origin,
)
from walkersim.plotting.save import save_figure
from walkersim.plotting.stated_design import (
    PrintedDesign,
    as_printed,
    gap_footnote,
    latitude_in_latex,
)
from walkersim.plotting.style import BLUE, ORANGE, apply_style, axis_label, figure_title
from walkersim.synthesis.analytical import WalkerStarDesign, design_walker_star
from walkersim.synthesis.smallest.layouts import star_to_check

__all__ = ["Comparison", "add_arguments", "compare", "draw", "make_figure", "make_table", "table_row"]

TABLE_HEIGHTS_KM = (500, 700, 1000, 1200)


@dataclass(frozen=True)
class Comparison:
    """The smallest Star and the smallest Delta at one orbit height."""

    star: WalkerStarDesign
    delta: WalkerDesign

    @property
    def sats_saved(self) -> int:
        """How many satellites fewer the Delta has. Negative if it has more."""
        return self.star.num_sats - self.delta.num_sats

    @property
    def saving_pct(self) -> float:
        """The saving in percent of the Star's satellites."""
        return 100 * self.sats_saved / self.star.num_sats

    @cached_property
    def printed(self) -> tuple[PrintedDesign, PrintedDesign]:
        """Return the Star and the Delta as a table states them, for the paper's region."""
        region = load_preset("regional_delta")
        zone = ZoneRequirement(region.latitude_range_deg, region.min_elevation_deg)
        return as_printed(star_to_check(self.star), zone), as_printed(self.delta.to_check(), zone)


def compare(deltas: list[WalkerDesign], plane_spacing: PlaneSpacingRule = "ellipsoidal") -> list[Comparison]:
    """Return each Delta with the smallest Star at its height, for the paper's region.

    The published paper's Stars follow the rule `linearised` (plane_spacing.py).
    """
    region = load_preset("regional_delta")
    return [
        Comparison(
            star=design_walker_star(
                delta.orbit_height_km * 1000,
                region.latitude_range_deg[0],
                region.min_elevation_deg,
                plane_spacing=plane_spacing,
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
    star_sats = [row.star.num_sats for row in comparisons]
    delta_sats = [row.delta.num_sats for row in comparisons]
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
        "latitude": f"{latitude_text(south_deg)} to {latitude_text(north_deg)}",
        "min. elevation": f"{region.min_elevation_deg:g}°",
    }
    axes.set_title(figure_title("smallest walker constellations", parameters))
    return figure


def make_figure(output_dir: Path, sweep: Path = DELTA_SWEEP) -> list[Path]:
    """Write `Comparison_Delta_Star.png`."""
    region = load_preset("regional_delta")
    path = save_figure(
        draw(compare(read_deltas(sweep))),
        output_dir / "Comparison_Delta_Star.png",
        command=_command("delta-vs-star", sweep),
        config={
            "sweep": asdict(sweep_origin(sweep)),
            "latitude_range_deg": region.latitude_range_deg,
            "min_elevation_deg": region.min_elevation_deg,
        },
        seed=sweep_origin(sweep).seed,
        notes=_notes(sweep),
    )
    return [path]


def make_table(output_dir: Path, sweep: Path = DELTA_SWEEP) -> list[Path]:
    """Write `table-walker-comparison.tex`."""
    deltas = read_deltas(sweep)
    comparisons = compare([design_at(deltas, height_km) for height_km in TABLE_HEIGHTS_KM])
    region = load_preset("regional_delta")
    south, north = (latitude_in_latex(latitude_deg) for latitude_deg in region.latitude_range_deg)
    rows = "\n".join(table_row(comparison) for comparison in comparisons)
    table = TABLE.replace("ROWS", rows).replace("SOUTH", south).replace("NORTH", north)
    table = table.replace("MIN_ELEVATION", latitude_in_latex(region.min_elevation_deg))
    path = write_table(
        output_dir / "table-walker-comparison.tex",
        table.replace("FOOTNOTE", gap_footnote(rows, num_columns=12)),
        command=_command("table-walker-comparison", sweep),
        notes=_notes(sweep),
        designs=[design for comparison in comparisons for design in comparison.printed],
    )
    return [path]


def table_row(comparison: Comparison) -> str:
    """Return one line of the table: height, Star (T, P, S, i), Delta (T, P, S, F, i), difference."""
    star, delta = comparison.star, comparison.delta
    printed_star, printed_delta = comparison.printed
    cells = [
        f"{delta.orbit_height_km:g}",
        f"{star.num_sats}",
        f"{star.num_planes}",
        f"{star.sats_per_plane}",
        f"{printed_star.inclination}{printed_star.mark}",
        f"{delta.num_sats}",
        f"{delta.num_planes}",
        f"{delta.sats_per_plane}",
        f"{delta.phasing:g}",
        f"{printed_delta.inclination}{printed_delta.mark}",
        f"{comparison.sats_saved}",
        rf"{comparison.saving_pct:.1f}\%",
    ]
    return f"    {' & '.join(cells)} \\\\"


def _command(name: str, sweep: Path) -> str:
    return figure_command(name, sweep=option_unless_default(sweep, DELTA_SWEEP))


def _notes(sweep: Path) -> str:
    return f"Walker Deltas: {sweep_origin(sweep).sentence()}. Walker Stars: computed now."


TABLE = r"""
\begin{table}[!t]
  \caption{Walker constellation comparison for a subset of orbital altitudes. Region: SOUTH to NORTH N at all longitudes, minimum elevation MIN_ELEVATION. $T$ satellites in $P$ planes of $S$, phasing $F$, inclination $i$. The planes of a Star are spaced by the exact street-of-coverage formula, and neighbouring planes are shifted by half a satellite spacing.}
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
FOOTNOTE  \end{tabular}
\end{table}
"""  # noqa: E501
