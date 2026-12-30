"""How many candidates each filter stage of an altitude sweep simulated, and how long it took (paper Table 3).

The definitions are those of plot_sweep_delta.m, summed over all orbit heights:

- *Constellations* of a stage are the candidates simulated in it, whether they passed or not;
- *% of Prev.* is relative to the row above;
- *Avg. Time* is per candidate simulated in that stage, measured on the thread that simulated it;
- *Valid Constellations* are all candidates that passed the last stage, not one per orbit height.
"""

import argparse
import json
from pathlib import Path

from walkersim.plotting.figures.output import figure_command, write_table
from walkersim.plotting.figures.stored_sweeps import (
    DELTA_SWEEP_FOLDER,
    STAR_SWEEP_FOLDER,
    check_sweep_folder,
    option_unless_default,
    sweep_origin,
)
from walkersim.synthesis.sweep_files import FilterPerformance, filter_performance

STORED_SWEEPS_PROCESSOR = "shared four-core Intel Xeon at 2.10\\,GHz"
"""From data/sweeps/README.md; the sweep itself does not record its processor."""


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the option of this table."""
    parser.add_argument(
        "--sweep",
        type=Path,
        default=DELTA_SWEEP_FOLDER,
        metavar="DIR",
        help="folder of an altitude sweep",
    )


def make(output_dir: Path, sweep: Path = DELTA_SWEEP_FOLDER) -> list[Path]:
    """Write `table-filter-performance.tex`."""
    check_sweep_folder(sweep)
    performance = filter_performance(sweep)
    table = (
        TABLE.replace("ROWS", table_rows(performance))
        .replace("NUM_ALTITUDES", f"{performance.num_altitudes}")
        .replace("HARDWARE", hardware(sweep))
        .replace("WALL_TIME", f"{performance.wall_time_s / 3600:.2f}")
        .replace("NUM_VALID", f"{performance.num_valid_designs}")
    )
    path = write_table(
        output_dir / "table-filter-performance.tex",
        table,
        command=figure_command(
            "table-filter-performance", sweep=option_unless_default(sweep, DELTA_SWEEP_FOLDER)
        ),
        notes=f"Counted in {sweep_origin(sweep).sentence()}.",
    )
    return [path]


def table_rows(performance: FilterPerformance) -> str:
    """Return one line for the full grid, the reduced grid and each stage."""
    counts = [
        performance.full_grid_size,
        performance.reduced_grid_size,
        *(stage.num_entered for stage in performance.stages),
    ]
    names = [
        "Full grid",
        r"Reduced grid$^{\mathrm{a}}$",
        *(f"Simulated, stage {number}" for number in range(1, len(performance.stages) + 1)),
    ]
    shares = ["--", *(_share(count, previous) for previous, count in zip(counts, counts[1:], strict=False))]
    times = ["--", "--", *(_two_digits(stage.mean_evaluation_time_s) for stage in performance.stages)]
    return "\n".join(
        f"        {name} & {count:,} & {share} & {time} \\\\"
        for name, count, share, time in zip(names, counts, shares, times, strict=True)
    )


def hardware(sweep: Path) -> str:
    """Return the processor, if it is known, and the number of threads."""
    made_with = json.loads((sweep / "summary.json").read_text(encoding="utf-8"))["made_with"]
    num_threads = max(entry["num_threads"] for entry in made_with)
    is_stored = sweep.resolve() in (DELTA_SWEEP_FOLDER, STAR_SWEEP_FOLDER)
    processor = STORED_SWEEPS_PROCESSOR if is_stored else "processor not recorded"
    return f"{processor}, {num_threads} threads"


def _share(count: int, previous: int) -> str:
    return rf"{100 * count / previous:.1f}\%" if previous else "--"


def _two_digits(time_s: float | None) -> str:
    """Return a time with two significant digits, or a dash for a stage that no candidate reached."""
    return "--" if time_s is None else f"{time_s:#.2g}".removesuffix(".")


TABLE = r"""
\begin{table}[!t]
    \centering
    \caption{Multi-Stage Filtering Performance (NUM_ALTITUDES altitude runs, aggregated).
    The first two rows are search-space sizes; the remaining rows give the number of
    constellations actually simulated at each filter stage.}
    \label{tab:multistage_results}
    \begin{tabular}{lccc}
        \hline
        \textbf{Stage} & \textbf{Constellations} & \textbf{\% of Prev.} & \textbf{Avg.\ Time (s)} \\ \hline
ROWS
        \hline
        \multicolumn{4}{l}{\small $^{\mathrm{a}}$After altitude-monotone reduction, \Sec{sec:enh_monotone}.} \\
        \multicolumn{4}{l}{\small \textbf{Hardware:} HARDWARE.} \\
        \multicolumn{4}{l}{\small \textbf{Total Wall Time:} WALL_TIME~h \hspace{0.5cm} \textbf{Valid Constellations:} NUM_VALID} \\
        \hline
    \end{tabular}
\end{table}
"""  # noqa: E501
