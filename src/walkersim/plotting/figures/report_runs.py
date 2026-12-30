"""The simulations behind the report's figures, and what the figures record about them.

A figure asks `run_for_figure` for its run. That is the simulation described here, run on the spot, or a run
folder that the user names with `--run`. `save_run_figure` saves the figure with the settings of that run.
"""

import argparse
import os
from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.config import ExcludedBox, SimulationConfig, UserConfig, load_preset
from walkersim.link.setup import LinkSetup
from walkersim.plotting.figures.population_density import RASTER_NAME, RASTER_VARIABLE, raster_path
from walkersim.plotting.save import save_figure
from walkersim.results import SavedRun, load_run
from walkersim.simulate import simulate

WEST_DEG = -(73 + 10 / 60)
EAST_DEG = 33.5
HOUR_S = 3600
PEOPLE_PER_UE = 3000
NUM_POPULATION_UES = 18_332
"""One user per 3000 of the 55 million people in the region. The uniform users are as many."""

CANADA = (
    ExcludedBox(latitude_range_deg=(50, 70), longitude_range_deg=(-180, -55)),
    ExcludedBox(latitude_range_deg=(70, 75), longitude_range_deg=(-180, -60)),
)
"""The part of Canada within the region, which the project does not serve. The border lies in Baffin Bay: the
coast of Greenland reaches 55 degrees west at 70 north and 58 at 75 north. North of that, the region ends at
73 degrees west, where hardly anybody lives."""


@dataclass(frozen=True)
class FigureRun:
    """The run that a figure shows, and where it comes from."""

    run: SavedRun
    folder: Path | None
    """The folder given with `--run`; None if the run was simulated for the figure."""
    has_report_settings: bool

    def notes(self, about_report: str) -> str:
        """Return the notes for the sidecar. `about_report` holds only for the report's settings."""
        if self.folder is None:
            return f"Simulated for this figure. {about_report}"
        commit = self.run.details["git"]["commit"]
        sentences = [f"Drawn from run folder {self.folder}, simulated at commit {commit}."]
        link = self.run.result.link
        if link is not None and not link.setup_is_from_config:
            sentences.append("Its gain, power and beams were given by hand, not by the configuration.")
        sentences.append(
            about_report if self.has_report_settings else "Its settings are not those of the report's figure."
        )
        return " ".join(sentences)


def star_config() -> SimulationConfig:
    """Return the Walker Star, users and downlink of compare_ue_distribution.m: three hours at 1000 km."""
    preset = load_preset("default_walker_star")
    return replace(
        preset,
        duration_s=3 * HOUR_S - 1,
        constellation=replace(preset.constellation, num_planes=5, sats_per_plane=13, phasing=2.5),
        users=uniform_users(NUM_POPULATION_UES),
        link=replace(preset.link, bandwidth_Hz=250e6, target_PFD_dBW_m2_MHz=-123),
    )


def uniform_users(num_ues: int) -> UserConfig:
    """Return users with an equal area each, between the longitudes of the report's region."""
    return UserConfig(kind="equal_area", num_ues=num_ues, longitude_range_deg=(WEST_DEG, EAST_DEG))


def population_users_config(figure_name: str, folder: Path | None) -> UserConfig:
    """Return the report's users by population, or end the program if the raster is needed but missing.

    With a run folder the users are read from there, so the raster is not needed.
    """
    raster = Path(RASTER_NAME) if folder else population_raster(figure_name)
    return UserConfig(
        kind="population",
        people_per_ue=PEOPLE_PER_UE,
        population_file=str(raster),
        longitude_range_deg=(WEST_DEG, EAST_DEG),
        excluded_boxes=CANADA,
    )


def population_raster(figure_name: str) -> Path:
    """Return the path of the WorldPop raster, or end the program with a message that says how to set it."""
    if not os.environ.get(RASTER_VARIABLE):
        raise SystemExit(
            f"{figure_name} needs the WorldPop raster {RASTER_NAME}, which is not in the repository. "
            f"Set the environment variable {RASTER_VARIABLE} to its path."
        )
    return raster_path()


def add_run_argument(parser: argparse.ArgumentParser) -> None:
    """Add `--run` to the command line of a figure."""
    parser.add_argument(
        "--run", type=Path, metavar="DIR", help="draw this run folder instead of simulating the report's run"
    )


def run_for_figure(
    report_config: SimulationConfig, folder: Path | None, link_setup: LinkSetup | None = None
) -> FigureRun:
    """Read the run in `folder` or, without one, simulate the report's settings."""
    if folder is None:
        return FigureRun(simulated_run(report_config, link_setup), None, has_report_settings=True)
    if not (folder / "result.h5").is_file():
        raise SystemExit(f"--run {folder}: this is not a run folder, it has no result.h5")
    run = load_run(folder)
    is_same = _without_raster_path(run.config) == _without_raster_path(report_config)
    return FigureRun(run, folder, has_report_settings=is_same)


def simulated_run(config: SimulationConfig, link_setup: LinkSetup | None = None) -> SavedRun:
    """Simulate and return the result as if it had been read from a run folder."""
    result = simulate(config, link_setup=link_setup, store_service=True)
    seed = None if config.users.kind == "equal_area" else config.users.seed
    return SavedRun(config, result, {"seed": seed})


def save_run_figure(
    figure: Figure,
    path: Path,
    figure_run: FigureRun,
    *,
    command: str,
    about_report: str,
    more_settings: Mapping[str, Any] | None = None,
) -> list[Path]:
    """Save the figure with settings, seed and origin of its run, close it, and return its path in a list."""
    run = figure_run.run
    saved = save_figure(
        figure,
        path,
        command=command,
        config=asdict(run.config) | dict(more_settings or {}),
        seed=run.details["seed"],
        notes=figure_run.notes(about_report),
    )
    plt.close(figure)
    return [saved]


def require_link(figure_run: FigureRun, figure_name: str) -> None:
    """End the program if the run has no link budget, which only a run folder of the user can lack."""
    if figure_run.run.result.link is None:
        raise SystemExit(f"{figure_name} needs a run with a link; {figure_run.folder} has none")


def _without_raster_path(config: SimulationConfig) -> dict[str, Any]:
    """Return the settings without the place of the population raster, which differs between computers."""
    settings = asdict(config)
    settings["users"].pop("population_file")
    return settings
