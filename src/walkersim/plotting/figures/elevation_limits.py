"""The smallest Walker Delta against the smallest half-stagger Walker Star for three minimum elevations.

Reviewer 3 of the paper asked whether the saving of the Delta holds for 10 and 30 degrees too. All counts are
stored results in `data/reviewer_experiments/elevation_limits/`, whose README says how they were made. For 20
degrees the smallest Star that may also choose its shift and its inclination is known, and has fewer satellites
at a few heights. The figures leave it out, so that all three limits show the same kind of Star. Both
constellations are the smallest that cover, each decided exactly:

- the half-stagger Star has polar orbits, co-rotating planes at equal distances, whatever those are, and
  neighbours shifted by half a satellite spacing (docs/baseline.md);
- the Delta has any number of planes and any inclination. The table also has the smallest one within the
  paper's search space, which ends at 25 planes and 25 satellites per plane.
"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.angle_text import latitude_text
from walkersim.config import load_preset
from walkersim.geometry.plane_spacing import coverage_half_angle
from walkersim.plotting.figures.designs import read_best_designs
from walkersim.plotting.figures.output import figure_command, write_table
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import SERIES_COLORS, apply_style, axis_label, figure_title

RESULTS = REPOSITORY / "data/reviewer_experiments/elevation_limits"
MIN_ELEVATIONS_DEG = (10, 20, 30)
TABLE_HEIGHTS_KM = (500, 700, 1000, 1200)
REGION_DEG = load_preset("regional_delta").latitude_range_deg
SOUTH_DEG, NORTH_DEG = REGION_DEG
REGION_TEXT = f"{latitude_text(SOUTH_DEG)} to {latitude_text(NORTH_DEG)}"


@dataclass(frozen=True)
class SmallestCounts:
    """Satellites of the smallest constellations for one minimum elevation, all arrays `[height]`."""

    min_elevation_deg: int
    orbit_heights_km: np.ndarray
    star: np.ndarray
    delta: np.ndarray
    delta_in_ranges: np.ndarray

    def saving_pct(self, delta: np.ndarray) -> np.ndarray:
        """Return how many percent fewer satellites a Delta has than the Star."""
        return 100 * (1 - delta / self.star)


def smallest_counts(min_elevation_deg: int) -> SmallestCounts:
    """Read the stored counts for one minimum elevation, the lowest orbit first."""
    star, delta, delta_in_ranges = (
        read_best_designs(RESULTS / f"{name}_{min_elevation_deg}deg.csv")
        for name in ("smallest_star", "every_delta", "delta_in_ranges")
    )
    heights_km = sorted(star)
    counts = [
        np.array([designs[height_km].num_sats for height_km in heights_km])
        for designs in (star, delta, delta_in_ranges)
    ]
    return SmallestCounts(min_elevation_deg, np.array(heights_km), *counts)


def draw(limits: list[SmallestCounts]) -> Figure:
    """Draw the counts of both types against orbit height, one colour per minimum elevation."""
    apply_style()
    figure, axes = plt.subplots()
    # The highest limit first, so that the legend has the order of the curves.
    for limit, color in reversed(list(zip(limits, SERIES_COLORS, strict=False))):
        # Larger, open circles for the Star stay visible where both have the same count.
        star_style = {"fillstyle": "none", "markersize": 5, "markeredgewidth": 0.9}
        name = f"{limit.min_elevation_deg}°"
        axes.plot(limit.orbit_heights_km, limit.star, "o", color=color, label=f"Star, {name}", **star_style)
        axes.plot(limit.orbit_heights_km, limit.delta, ".", color=color, label=f"Delta, {name}", markersize=4)
    axes.set_yscale("log")
    axes.set_yticks([20, 30, 50, 100, 200, 300], ["20", "30", "50", "100", "200", "300"])
    axes.minorticks_off()
    axes.set(
        ylim=(18, 700), xlabel=axis_label("orbit height", "km"), ylabel=axis_label("total satellites", None)
    )
    axes.legend(loc="upper right", ncols=3, columnspacing=1.2, handletextpad=0.3)
    parameters = {
        "min. elevation": ", ".join(f"{limit.min_elevation_deg}°" for limit in limits),
        "latitude": REGION_TEXT,
    }
    axes.set_title(figure_title("smallest walker constellations", parameters))
    return figure


def footprint_radius_deg(limit: SmallestCounts) -> np.ndarray:
    """Return the radius of a footprint, an angle at the Earth's centre, at the region's south, `[height]`."""
    latitude, min_elevation = np.radians([SOUTH_DEG, limit.min_elevation_deg]).tolist()
    return np.degrees(
        [
            coverage_half_angle(height_km * 1e3, latitude, min_elevation)
            for height_km in limit.orbit_heights_km.tolist()
        ]
    )


def draw_saving(limits: list[SmallestCounts]) -> Figure:
    """Draw what the Delta saves against the radius of a footprint, one colour per minimum elevation."""
    apply_style()
    figure, axes = plt.subplots()
    for limit, color, marker in zip(limits, SERIES_COLORS, "osD", strict=False):
        axes.plot(
            footprint_radius_deg(limit),
            limit.saving_pct(limit.delta),
            marker,
            color=color,
            markersize=4,
            label=f"Min. Elevation {limit.min_elevation_deg}°",
        )
    axes.axhline(0, color="black", linewidth=0.8)
    axes.set(
        xlabel=axis_label("footprint radius at the Earth's centre", "deg"),
        ylabel=axis_label("satellites saved by the delta", "%"),
    )
    axes.legend(loc="upper left")
    parameters = {"orbit height": "500 to 1200 km", "latitude": REGION_TEXT}
    axes.set_title(figure_title("walker delta against half-stagger walker star", parameters))
    return figure


def make_figure(output_dir: Path) -> list[Path]:
    """Write `Elevation_Limits.png`: satellites against orbit height."""
    return _save(draw, output_dir / "Elevation_Limits.png", "elevation-limits")


def make_saving(output_dir: Path) -> list[Path]:
    """Write `Saving_vs_Footprint.png`: what the Delta saves against the size of a footprint."""
    return _save(draw_saving, output_dir / "Saving_vs_Footprint.png", "saving-vs-footprint")


def _save(draw_limits: Callable[[list[SmallestCounts]], Figure], path: Path, name: str) -> list[Path]:
    path = save_figure(
        draw_limits([smallest_counts(elevation) for elevation in MIN_ELEVATIONS_DEG]),
        path,
        command=figure_command(name),
        config={
            "results": RESULTS.relative_to(REPOSITORY).as_posix(),
            "min_elevations_deg": MIN_ELEVATIONS_DEG,
            "latitude_range_deg": REGION_DEG,
        },
        notes=NOTES,
    )
    return [path]


def make_table(output_dir: Path) -> list[Path]:
    """Write `table-elevation-limits.tex`."""
    blocks = [table_rows(smallest_counts(elevation)) for elevation in MIN_ELEVATIONS_DEG]
    path = write_table(
        output_dir / "table-elevation-limits.tex",
        TABLE.replace("ROWS", "\n    \\hline\n".join(blocks)),
        command=figure_command("table-elevation-limits"),
        notes=NOTES,
    )
    return [path]


def table_rows(limit: SmallestCounts) -> str:
    """Return the lines of one minimum elevation: four orbit heights, and the mean saving over all."""
    saving_in_ranges_pct = limit.saving_pct(limit.delta_in_ranges)
    saving_pct = limit.saving_pct(limit.delta)
    lines = []
    for height_km in TABLE_HEIGHTS_KM:
        at = limit.orbit_heights_km.tolist().index(height_km)
        cells = [
            rf"{limit.min_elevation_deg}\textdegree{{}}" if height_km == TABLE_HEIGHTS_KM[0] else "",
            f"{height_km}",
            f"{limit.star[at]}",
            f"{limit.delta_in_ranges[at]}",
            rf"{saving_in_ranges_pct[at]:.1f}\%",
            f"{limit.delta[at]}",
            rf"{saving_pct[at]:.1f}\%",
        ]
        lines.append(f"    {' & '.join(cells)} \\\\")
    means = rf"{saving_in_ranges_pct.mean():.1f}\% & & {saving_pct.mean():.1f}\%"
    return "\n".join([*lines, rf"    & mean of {len(limit.star)} & & & {means} \\"])


NOTES = (
    "Stored results of this program, data/reviewer_experiments/elevation_limits: Walker Deltas of any "
    "planes, phasing and inclination; polar Walker Stars of any plane spacing, "
    "staggered by half a satellite spacing; each decided exactly."
)

TABLE = r"""
\begin{table}[!t]
  \caption{Smallest Walker Constellations for Three Minimum Elevations}
  \label{tab:elevation_limits}
  \centering
  \renewcommand{\arraystretch}{1.2}
  \begin{tabular}{cc|c|cc|cc}
    \hline\hline
    \textbf{Min.} & \textbf{Alt.} & \textbf{Star$^*$}
    & \multicolumn{2}{c|}{\textbf{Delta, $P, S \leq 25$}}
    & \multicolumn{2}{c}{\textbf{Delta, any $P, S$}} \\
    \textbf{elev.} & \textbf{(km)} & $T$ & $T$ & saved & $T$ & saved \\
    \hline
ROWS
    \hline\hline
    \multicolumn{7}{l}{$^*$ Polar, any plane spacing, half-spacing stagger} \\
  \end{tabular}
\end{table}
"""
