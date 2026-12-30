"""Throughput of users spread evenly and of users placed by population, under the same Walker Star (report).

18 332 users for three hours at 12 GHz.
"""

import argparse
from dataclasses import replace
from pathlib import Path

from walkersim.config import SimulationConfig
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.report_runs import (
    add_run_argument,
    population_users_config,
    require_link,
    run_for_figure,
    save_run_figure,
    star_config,
)
from walkersim.plotting.figures.run_statistics import draw_panel

NOTES = (
    "The report's numbers are higher, for reasons that docs/findings.md lists: its beams exceeded the PFD "
    "target, every beam had the whole band although three channels were in use, and only 15 beams of the "
    "serving satellite counted as interference. The report's run also spaced the planes of the Walker Star "
    "for latitude 0, which --seam-latitude-deg 0 repeats, not for the southern edge of the region."
)


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the options of both figures."""
    add_run_argument(parser)
    parser.add_argument(
        "--seam-latitude-deg",
        type=float,
        help="latitude for which the planes of the Walker Star are spaced; the report's run used 0 (without "
        "this option: the southern edge of the region)",
    )


def make_uniform(output_dir: Path, **options) -> list[Path]:
    """Write `cdf_uniform.png`. The options are those of `add_arguments`."""
    return _make(output_dir / "cdf_uniform.png", "throughput-uniform", star_config(), **options)


def make_population(output_dir: Path, run: Path | None = None, **options) -> list[Path]:
    """Write `cdf_population.png`. The options are those of `add_arguments`."""
    name = "throughput-population"
    config = replace(star_config(), users=population_users_config(name, run))
    return _make(output_dir / "cdf_population.png", name, config, run=run, **options)


def _make(
    path: Path,
    name: str,
    config: SimulationConfig,
    run: Path | None = None,
    seam_latitude_deg: float | None = None,
) -> list[Path]:
    if run is not None and seam_latitude_deg is not None:
        raise SystemExit(f"{name}: --run shows a finished run, which --seam-latitude-deg cannot change")
    constellation = replace(config.constellation, seam_latitude_deg=seam_latitude_deg)
    figure_run = run_for_figure(replace(config, constellation=constellation), run)
    require_link(figure_run, name)
    return save_run_figure(
        draw_panel(figure_run.run),
        path,
        figure_run,
        command=figure_command(name, run=run, seam_latitude_deg=seam_latitude_deg),
        about_report=NOTES,
    )
