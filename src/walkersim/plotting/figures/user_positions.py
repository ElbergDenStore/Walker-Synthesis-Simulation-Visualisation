"""Where the report's users are: spread evenly over the region, and placed by population."""

from dataclasses import replace
from pathlib import Path

from walkersim.config import SimulationConfig
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.report_runs import (
    add_run_argument,
    population_users_config,
    run_for_figure,
    save_run_figure,
    star_config,
)
from walkersim.plotting.figures.run_maps import draw_users

add_arguments = add_run_argument

UNIFORM_NOTES = (
    "As many users as in the report, placed by the same method. There, larger points hide the land."
)
POPULATION_NOTES = (
    "The report's users are another random draw from the same raster, so single points differ. People "
    "west of 55 W (75 W north of 75 N) are left out, as in the report (docs/findings.md, finding 24)."
)


def make_uniform(output_dir: Path, run: Path | None = None) -> list[Path]:
    """Write `ue_uniform.png`."""
    return _make(output_dir / "ue_uniform.png", "users-uniform", star_config(), run, UNIFORM_NOTES)


def make_population(output_dir: Path, run: Path | None = None) -> list[Path]:
    """Write `ue_population.png`."""
    name = "users-population"
    config = replace(star_config(), users=population_users_config(name, run))
    return _make(output_dir / "ue_population.png", name, config, run, POPULATION_NOTES)


def _make(
    path: Path, name: str, config: SimulationConfig, folder: Path | None, about_report: str
) -> list[Path]:
    if folder is None:
        config = replace(config, link=None, duration_s=0)  # the map shows only the users
    figure_run = run_for_figure(config, folder)
    return save_run_figure(
        draw_users(figure_run.run),
        path,
        figure_run,
        command=figure_command(name, run=folder),
        about_report=about_report,
    )
