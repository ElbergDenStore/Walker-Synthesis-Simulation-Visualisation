"""The standard figures of a simulation run, drawn from its run folder.

    walkersim figure run runs/my_run                        every figure, into runs/my_run/figures/
    walkersim figure run runs/my_run --only Map_Mean_Sats
    walkersim figure run runs/my_run --plain                the maps, with titles that everybody understands
    walkersim figure run runs/a --compare runs/b runs/c     the CDFs of three runs in one plot each

A figure whose data the run does not have is skipped, and the reason printed.
"""

import argparse
import shlex
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.coverage import NO_SATELLITE
from walkersim.plotting.figures import run_maps, run_statistics
from walkersim.plotting.figures.region_map import land_file
from walkersim.plotting.in_view_option import add_in_view_option
from walkersim.plotting.save import save_figure
from walkersim.results import SavedRun, load_run


@dataclass(frozen=True)
class RunFigure:
    """How to draw one figure from a run, and which part of the result it needs."""

    draw: Callable[..., Figure]
    needs: Literal["coverage", "service", "link"]
    is_map: bool = False
    has_plain_words: bool = False
    """Whether it can be drawn with `--plain`. Its `draw` then takes `is_plain`."""
    shows_enough: bool = False
    """Whether it shows who has enough satellites in view. Its `draw` then takes `min_satellites_in_view`."""


RUN_FIGURES = {
    "Map_UE_Distribution": RunFigure(run_maps.draw_users, "coverage", is_map=True),
    "Map_Mean_Sats": RunFigure(
        run_maps.draw_mean_satellites, "coverage", is_map=True, has_plain_words=True, shows_enough=True
    ),
    "Map_Min_Sats": RunFigure(run_maps.draw_min_satellites, "coverage", is_map=True, shows_enough=True),
    "Map_Coverage_Prob": RunFigure(run_maps.draw_coverage, "coverage", is_map=True, shows_enough=True),
    "Map_Mean_Throughput": RunFigure(
        run_maps.draw_mean_throughput, "link", is_map=True, has_plain_words=True
    ),
    "Elevation_distribution": RunFigure(run_statistics.draw_elevation, "service"),
    "nadir_steering_distribution": RunFigure(run_statistics.draw_steering_angle, "service"),
    "Global_Stats": RunFigure(run_statistics.draw_panel, "link"),
}

COMPARISON_FIGURES = {
    "Throughput_CDF": RunFigure(run_statistics.draw_throughput_cdf, "link"),
    "SINR_CDF": RunFigure(run_statistics.draw_sinr_cdf, "link"),
}
"""Their `draw` takes several runs by name. They are also drawn for a single run."""

COMPARISON_ENDING = "_Comparison"
"""Added to the file name when several runs are drawn, so that the figure of the single run stays."""


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the run folders and the choice of figures to the command line."""
    parser.set_defaults(output=None)
    parser.epilog = "Without --output, the figures go to the folder `figures` in the run folder."
    parser.add_argument("run", type=_run_folder, metavar="RUN", help="run folder of walkersim simulate")
    parser.add_argument(
        "--compare",
        type=_run_folder,
        nargs="+",
        default=[],
        metavar="RUN",
        help="draw only the CDFs, with these runs in the same plot; the folder names are the legend",
    )
    parser.add_argument(
        "--only",
        nargs="+",
        choices=[*RUN_FIGURES, *COMPARISON_FIGURES],
        metavar="NAME",
        help=f"draw only these figures: {', '.join([*RUN_FIGURES, *COMPARISON_FIGURES])}",
    )
    parser.add_argument(
        "--plain",
        action="store_true",
        help="draw only the maps that need no knowledge of satellites, with plain titles",
    )
    add_in_view_option(parser)


def make(
    output_dir: Path | None,
    run: Path,
    compare: list[Path] | None = None,
    only: list[str] | None = None,
    plain: bool = False,
    min_satellites_in_view: int = 1,
) -> list[Path]:
    """Write the figures of a run, print which were skipped and why, and return the paths of the PNGs.

    `min_satellites_in_view` is how many satellites a place needs at once to count as covered.
    """
    folders = {folder.resolve().name: folder for folder in [run, *(compare or [])]}
    if len(folders) < 1 + len(compare or []):
        raise SystemExit("walkersim figure run: the run folders need different names, for the legend")
    runs = {name: load_run(folder) for name, folder in folders.items()}

    available = COMPARISON_FIGURES if compare else RUN_FIGURES | COMPARISON_FIGURES
    if plain:
        available = {name: figure for name, figure in available.items() if figure.has_plain_words}
    paths = []
    for name in only or available:
        missing = "it has no plain words" if plain else "it shows one run only"
        reason = missing if name not in available else _why_not(name, runs, min_satellites_in_view)
        if reason is not None:
            print(f"Skipped {name}: {reason}")
            continue
        shown = runs if name in COMPARISON_FIGURES else next(iter(runs.values()))
        settings = {"is_plain": True} if plain else {}
        if available[name].shows_enough:
            settings["min_satellites_in_view"] = min_satellites_in_view
        figure = available[name].draw(shown, **settings)
        ending = COMPARISON_ENDING if compare else ""
        path = (output_dir or run / "figures") / f"{name}{ending}.png"
        command = _command(name, output_dir, run, compare, plain, settings.get("min_satellites_in_view", 1))
        _save(figure, path, runs, folders, command=command)
        plt.close(figure)
        paths.append(path)
    return paths


def _why_not(name_of_figure: str, runs: dict[str, SavedRun], min_satellites_in_view: int) -> str | None:
    """Return why the figure cannot be drawn from these runs, or None if it can."""
    figure = (RUN_FIGURES | COMPARISON_FIGURES)[name_of_figure]
    counts_times = name_of_figure == "Map_Coverage_Prob" and min_satellites_in_view > 1
    for name, run in runs.items():
        result = run.result
        if figure.needs == "link" and result.link is None:
            return f"{name} was simulated without a link"
        if (figure.needs == "service" or counts_times) and result.service is None:
            return f"{name} has no service history (simulate it with --store-service)"
        if figure.needs != "coverage" and np.all(result.service.serving_satellite == NO_SATELLITE):
            return f"no user of {name} ever sees a satellite"
    if figure.is_map:
        try:
            land_file()
        except OSError as error:
            return f"the coastlines are not on this machine and cannot be downloaded ({error})"
    return None


def _save(
    figure: Figure, path: Path, runs: dict[str, SavedRun], folders: dict[str, Path], command: str
) -> None:
    """Save the figure with the configuration, seed and origin of its runs in the sidecar."""
    first = next(iter(runs.values()))
    is_single = len(runs) == 1
    save_figure(
        figure,
        path,
        command=command,
        config=first.config if is_single else {name: asdict(run.config) for name, run in runs.items()},
        seed=first.details["seed"] if is_single else None,
        notes="; ".join(_origin(folders[name], run) for name, run in runs.items()),
    )


def _origin(folder: Path, run: SavedRun) -> str:
    git = run.details["git"]
    changes = " with uncommitted changes" if git["dirty"] else ""
    return f"run folder {folder}, simulated at commit {git['commit']}{changes}"


def _command(
    name: str,
    output_dir: Path | None,
    run: Path,
    compare: list[Path] | None,
    plain: bool,
    min_satellites_in_view: int,
) -> str:
    """Return the command that draws this one figure again."""
    words = ["walkersim", "figure", "run", str(run), "--only", name]
    if compare:
        words += ["--compare", *map(str, compare)]
    if plain:
        words.append("--plain")
    if min_satellites_in_view > 1:
        words += ["--min-satellites-in-view", str(min_satellites_in_view)]
    if output_dir is not None:
        words += ["--output", str(output_dir)]
    return shlex.join(words)


def _run_folder(text: str) -> Path:
    folder = Path(text)
    if not (folder / "result.h5").is_file():
        raise argparse.ArgumentTypeError(f"{text} is not a run folder: it has no result.h5")
    return folder
