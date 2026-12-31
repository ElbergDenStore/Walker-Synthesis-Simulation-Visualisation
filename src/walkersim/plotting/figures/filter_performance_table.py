"""How many candidates an altitude sweep decided, how, and how long it took (paper Table 3).

The definitions are those of plot_sweep_delta.m, summed over all orbit heights:

- *Constellations* of a stage are the candidates tested in it, whether they passed or not;
- *% of Prev.* is relative to the row above;
- *Avg. Samples*, places times time steps, and *Avg. Time* are per candidate tested in that stage, over all
  its start times. The time is measured on the processor that tested it;
- *Valid Constellations* are all candidates that passed the last stage, not one per orbit height.

The table has one of three forms, and its caption says which rule made the numbers:

- An exact search has no stages. Its rows are the candidates rejected at a gap and those proven to cover.
- A sampled search that rejects at the first gap leaves a stage as soon as it can, so the samples say what a
  stage really costs.
- With the coverage thresholds of the paper every candidate takes all samples of a stage. There is then no
  column of samples, and the table is laid out as in the paper.
"""

import argparse
import json
import re
from pathlib import Path

from walkersim.plotting.figures.output import figure_command, write_table
from walkersim.plotting.figures.stored_sweeps import (
    DELTA_SWEEP_FOLDER,
    STAR_SWEEP_FOLDER,
    check_sweep_folder,
    option_unless_default,
    sweep_origin,
)
from walkersim.synthesis.sweep_files import FilterPerformance, filter_performance, read_sweep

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
    config = read_sweep(sweep).config
    if config.verification == "exact":
        template, rows = EXACT_TABLE, exact_rows(performance)
    elif config.allows_gaps:
        template, rows = TABLE, table_rows(performance, shows_samples=False)
    else:
        template, rows = TABLE_WITH_SAMPLES, table_rows(performance, shows_samples=True)
    table = (
        template.replace("ROWS", rows)
        .replace("NUM_START_TIMES", f"{config.num_start_times}")
        .replace("NUM_ALTITUDES", f"{performance.num_altitudes}")
        .replace("HARDWARE", hardware(sweep))
        .replace("WALL_TIME", f"{performance.wall_time_s / 3600:.2f}")
        .replace("WALL_MINUTES", f"{performance.wall_time_s / 60:.1f}")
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


def table_rows(performance: FilterPerformance, shows_samples: bool) -> str:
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
    samples = ["--", "--", *(_whole(stage.mean_num_samples) for stage in performance.stages)]
    times = ["--", "--", *(_two_digits(stage.mean_evaluation_time_s) for stage in performance.stages)]
    columns = [
        names,
        [f"{count:,}" for count in counts],
        shares,
        *([samples] if shows_samples else []),
        times,
    ]
    return "\n".join(f"        {' & '.join(cells)} \\\\" for cells in zip(*columns, strict=True))


def exact_rows(performance: FilterPerformance) -> str:
    """Return one line for the full grid, the reduced grid, and each outcome of the exact check."""
    (exact,) = performance.stages
    rows = [
        ("Full grid", performance.full_grid_size, None),
        (r"Reduced grid$^{\mathrm{a}}$", performance.reduced_grid_size, performance.full_grid_size),
        ("Decided exactly", exact.num_entered, performance.reduced_grid_size),
        ("Rejected at a gap", exact.num_entered - exact.num_passed - performance.num_undecided, None),
        ("Proven to cover", exact.num_passed, None),
    ]
    if performance.num_undecided:
        rows.append(("Undecided", performance.num_undecided, None))
    lines = []
    for name, count, previous in rows:
        share = _share(count, previous) if previous else "--"
        samples, time = "--", "--"
        if name == "Decided exactly":
            samples, time = _whole(exact.mean_num_samples), _two_digits(exact.mean_evaluation_time_s)
        lines.append(f"        {name} & {count:,} & {share} & {samples} & {time} \\\\")
    return "\n".join(lines)


def hardware(sweep: Path) -> str:
    """Return the processor, if it is known, and the number of threads."""
    made_with = json.loads((sweep / "summary.json").read_text(encoding="utf-8"))["made_with"]
    num_threads = max(entry["num_threads"] for entry in made_with)
    is_stored = sweep.resolve() in (DELTA_SWEEP_FOLDER, STAR_SWEEP_FOLDER)
    processor = STORED_SWEEPS_PROCESSOR if is_stored else "processor not recorded"
    return f"{processor}, {num_threads} threads"


def _share(count: int, previous: int) -> str:
    return rf"{100 * count / previous:.1f}\%" if previous else "--"


def _whole(mean_num_samples: float | None) -> str:
    return "--" if mean_num_samples is None else f"{mean_num_samples:,.0f}"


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

TABLE_WITH_SAMPLES = (
    TABLE.replace(
        "constellations actually simulated at each filter stage.}",
        "constellations actually simulated at each filter stage. A constellation is rejected at its\n"
        "    first uncovered sample, and accepted without any from NUM_START_TIMES start times.}",
    )
    .replace(r"\begin{tabular}{lccc}", r"\begin{tabular}{lcccc}")
    .replace(r"\textbf{Avg.\ Time (s)}", r"\textbf{Avg.\ Samples} & \textbf{Avg.\ Time (s)}")
    .replace(r"\multicolumn{4}", r"\multicolumn{5}")
)

EXACT_CAPTION = r"""
    \caption{Performance of the Exact Search (NUM_ALTITUDES altitude runs, aggregated).
    The first two rows are search-space sizes. A constellation is rejected at the first uncovered place
    and time that is met, and accepted once its coverage margin is proven to be positive in the whole
    latitude band at all times. A sample is one place at one time.}"""

EXACT_TABLE = re.sub(
    r"\n    \\caption\{.*?\}(?=\n    \\label)", lambda _: EXACT_CAPTION, TABLE_WITH_SAMPLES, flags=re.DOTALL
).replace("WALL_TIME~h", "WALL_MINUTES~min")
