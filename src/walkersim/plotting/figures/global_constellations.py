"""The constellations for global coverage: a Star, a Delta, and two Deltas combined (paper Table 5).

The composite has one Delta for the low latitudes and one for the high latitudes, which meet at 54.6 degrees.
The Stars follow from the street-of-coverage formula. The Deltas are stored results of MATLAB gridsearches
(data/global_constellations.csv in this folder).
"""

from dataclasses import dataclass
from pathlib import Path

from walkersim.plotting.figures.designs import WalkerDesign, design_at, read_designs
from walkersim.plotting.figures.output import figure_command, write_table
from walkersim.synthesis.analytical import WalkerStarDesign, design_walker_star

STORED_DELTAS = Path(__file__).parent / "data" / "global_constellations.csv"
HEIGHTS_KM = (500, 700, 1000, 1200)
MIN_LATITUDE_DEG = 0.0
MIN_ELEVATION_DEG = 20.0


@dataclass(frozen=True)
class GlobalConstellations:
    """The three ways to cover the globe from one orbit height."""

    star: WalkerStarDesign
    delta: WalkerDesign
    low_latitude_delta: WalkerDesign
    high_latitude_delta: WalkerDesign

    @property
    def composite_total_sats(self) -> int:
        """Satellites of the two regional Deltas together."""
        return self.low_latitude_delta.total_sats + self.high_latitude_delta.total_sats


def global_constellations(orbit_height_km: float) -> GlobalConstellations:
    """Return the constellations at one of the stored heights, 500 to 1200 km in steps of 100."""

    def stored(constellation_type: str) -> WalkerDesign:
        return design_at(read_designs(STORED_DELTAS, constellation_type), orbit_height_km)

    return GlobalConstellations(
        star=design_walker_star(orbit_height_km * 1000, MIN_LATITUDE_DEG, MIN_ELEVATION_DEG),
        delta=stored("delta_global"),
        low_latitude_delta=stored("delta_low_latitude"),
        high_latitude_delta=stored("delta_high_latitude"),
    )


def make(output_dir: Path) -> list[Path]:
    """Write `table-global-constellations.tex`."""
    path = write_table(
        output_dir / "table-global-constellations.tex",
        TABLE.replace("ROWS", "\n".join(table_row(height_km) for height_km in HEIGHTS_KM)),
        command=figure_command("table-global-constellations"),
        notes="Walker Deltas: stored results of MATLAB gridsearches of May 2026. Walker Stars: computed now.",
    )
    return [path]


def table_row(orbit_height_km: float) -> str:
    """Return one line of the table: height, Star, Delta, composite total and its two parts."""
    designs = global_constellations(orbit_height_km)
    cells = [
        f"{orbit_height_km:g}",
        _cell(designs.star),
        _cell(designs.delta),
        f"{designs.composite_total_sats}",
        _cell(designs.low_latitude_delta),
        _cell(designs.high_latitude_delta),
    ]
    return f"    {' & '.join(cells)} \\\\"


def _cell(design: WalkerDesign | WalkerStarDesign) -> str:
    r"""Return total/planes and inclination, for example "112/8 90\textdegree{}"."""
    return rf"{design.total_sats}/{design.num_planes} {design.inclination_deg:.0f}\textdegree{{}}"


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
