"""The settings of the Walker Delta synthesis: search space and filter stages (paper Tables 1 and 2).

Every number is read from the preset `regional_delta`, so the tables cannot disagree with the search.
"""

import math
from pathlib import Path

from walkersim.angle_text import full_angle
from walkersim.config import SynthesisConfig, load_preset
from walkersim.plotting.figures.output import figure_command, write_table

NOTES = "Every number is read from the preset regional_delta."


def make_search_space(output_dir: Path) -> list[Path]:
    """Write `table-search-space.tex`."""
    path = write_table(
        output_dir / "table-search-space.tex",
        SEARCH_SPACE_TABLE.replace("ROWS", search_space_rows(load_preset("regional_delta"))),
        command=figure_command("table-search-space"),
        notes=NOTES,
    )
    return [path]


def search_space_rows(config: SynthesisConfig) -> str:
    """Return one line per parameter of the search."""
    heights = config.orbit_heights_km
    height_step_km = (heights.last - heights.first) / (heights.count - 1)
    inclinations = config.inclination_deg
    inclination_step_deg = (inclinations.last - inclinations.first) / (inclinations.count - 1)

    rows = {
        "Orbital Altitude": (
            rf"{heights.first:g}\text{{--}}{heights.last:g}\,km ({height_step_km:g}\,km steps)"
        ),
        "Number of orbital planes": _range(config.num_planes_range),
        "Satellites per plane": _range(config.sats_per_plane_range),
        "Inclination": (
            rf"${full_angle(inclinations.first)}^{{\circ}}$ to ${full_angle(inclinations.last)}^{{\circ}}$ "
            rf"({inclinations.count} steps, ${inclination_step_deg:.4f}^{{\circ}}$)"
        ),
        "Phasing factor": "$0$ to $(P-1)$",
    }
    return "\n".join(f"        {name} & {value} \\\\" for name, value in rows.items())


def make_filter_stages(output_dir: Path) -> list[Path]:
    """Write `table-filter-stages.tex`."""
    config = load_preset("regional_delta")
    table = FILTER_STAGES_TABLE.replace("ROWS", filter_stage_rows(config))
    path = write_table(
        output_dir / "table-filter-stages.tex",
        table.replace("TIME_STEP", f"{config.sample_time_s:g}"),
        command=figure_command("table-filter-stages"),
        notes=NOTES,
    )
    return [path]


def filter_stage_rows(config: SynthesisConfig) -> str:
    """Return one line per stage: duration, users, and samples = users x duration / time step."""
    rows = []
    for number, stage in enumerate(config.stages(), start=1):
        samples = stage.num_ues * stage.duration_s / config.sample_time_s
        cells = [
            f"{number}",
            f"{stage.duration_s / 3600:.0f}",
            f"{stage.num_ues}" if stage.num_ues < 1000 else _power_of_ten(stage.num_ues),
            _power_of_ten(samples),
        ]
        rows.append(f"        {' & '.join(cells)} \\\\")
    return "\n".join(rows)


def _range(limits: tuple[int, int]) -> str:
    return rf"${limits[0]}\text{{--}}{limits[1]}$"


def _power_of_ten(value: float) -> str:
    r"""Return a value with three digits, for example "$3.27 \times 10^3$"."""
    exponent = math.floor(math.log10(value))
    return rf"${value / 10**exponent:.2f} \times 10^{exponent}$"


SEARCH_SPACE_TABLE = r"""
\begin{table}[!b]
    \centering
    \caption{Parameters for Walker-Delta Constellation Synthesis}
    \label{tab:sim_params}
    \begin{tabular}{ll}
        \hline
        \textbf{Parameter} & \textbf{Value / Range} \\ \hline
ROWS
        \hline
    \end{tabular}
\end{table}
"""

FILTER_STAGES_TABLE = r"""
\begin{table}[!t]
    \centering
    \caption{Configuration of Filter Stages}
    \label{tab:multistage_setup}
    \begin{tabular}{lccc}
        \hline
        \textbf{Stage} & \textbf{Simulation Duration (h)} & \textbf{UEs} & \textbf{Samples} \\ \hline
ROWS
        \hline
        \multicolumn{4}{c}{\small \textbf{Time step:} TIME_STEP s} \\
        \hline
    \end{tabular}
\end{table}
"""
