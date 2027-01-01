"""The command `walkersim synthesize best-elevation`: how high can so many satellites always keep one?

    walkersim synthesize best-elevation greenland --num-sats 45
    walkersim synthesize best-elevation configs/best_elevation.toml

    result = find_best_elevation(load_config("configs/best_elevation.toml"), "runs/best_elevation")
    result.best.min_elevation_deg, result.best.design

The configuration is a `BestElevationConfig`, or one of the main search. The latter gives the region, the
orbit heights and the limits, its minimum elevation is left out, and `--num-sats` says how many satellites
there are. What is proven is on disk while the search runs (`progress.py`), and a search that was stopped,
also because the time that it was given is over, continues where it was.
"""

import argparse
import logging
import sys
from collections.abc import Sequence
from dataclasses import fields, replace
from pathlib import Path
from typing import get_args

from walkersim.config.presets import load_config_or_preset, preset_names
from walkersim.config.result_folder import BEST_ELEVATION, OtherContentError, check_folder
from walkersim.config.smallest_search import BestElevationConfig, SmallestSearchConfig, ZoneSearchConfig
from walkersim.config.toml_files import load_config, save_config
from walkersim.processors import threads_or_all_processors
from walkersim.provenance import git_state, package_versions
from walkersim.synthesis.best_elevation.one_height import nothing_known, search_height
from walkersim.synthesis.best_elevation.progress import Progress
from walkersim.synthesis.best_elevation.report import answer, meaning, question, tables
from walkersim.synthesis.best_elevation.result_files import read_height, read_search, write_designs
from walkersim.synthesis.best_elevation.search_result import BestElevationResult
from walkersim.synthesis.height_option import add_orbit_height_option, as_config_value
from walkersim.synthesis.parallel import parallel_map
from walkersim.synthesis.sides import Side
from walkersim.synthesis.smallest.command import LAYOUTS_PER_PROCESSOR
from walkersim.synthesis.smallest.progress import TimeIsUpError
from walkersim.synthesis.smallest.result_files import height_path
from walkersim.synthesis.sweep import OtherSearchError
from walkersim.synthesis.sweep_files import write_atomically

logger = logging.getLogger(__name__)


def find_best_elevation(
    config: BestElevationConfig,
    folder: Path | str,
    *,
    num_threads: int | None = None,
    resume: bool = True,
    max_minutes: float | None = None,
    side: Side | None = None,
) -> BestElevationResult:
    """Search every orbit height of `config`, the greatest first, and write the results to `folder`.

    With `resume`, what the folder already holds is not searched again; the folder must then have been made
    with an equal configuration. Without it, all that an earlier search left is deleted: its orbit
    heights, finished or not, and its designs. `num_threads` is how many processors to use, by
    default all. The result does not depend on it.

    After `max_minutes` the search ends and returns what is proven until then: see `is_finished` of the
    result, of an orbit height and of a kind. `side` puts the users in the simulations of the designs on
    another side of the equator (`walkersim/synthesis/sides.py`).
    """
    folder = Path(folder)
    num_threads = threads_or_all_processors(num_threads)
    _prepare_folder(config, folder, resume)
    made_with = {"git": git_state(), "versions": package_versions(), "num_threads": num_threads}
    progress = Progress(folder, max_minutes, side)
    at_once = 1 if num_threads == 1 else LAYOUTS_PER_PROCESSOR * num_threads
    with parallel_map(num_threads) as map_in_order:
        try:
            for height_km in sorted(set(config.orbit_height_values_km()), reverse=True):
                path = height_path(folder, height_km)
                height = read_height(path) if path.exists() else nothing_known(config, height_km, made_with)
                if not height.is_finished:
                    search_height(config, height, progress.watched(map_in_order, at_once), progress)
        except TimeIsUpError:
            logger.info(f"Stopped after {max_minutes:g} minutes, as asked.")
    search = read_search(folder)
    write_designs(search, side)
    return search


def _prepare_folder(config: BestElevationConfig, folder: Path, resume: bool) -> None:
    """Create the folder with its configuration, or check that an existing one belongs to this search.

    Without `resume`, all results of an earlier search are deleted. A folder with files but no `config.toml`
    is refused by `check_folder`."""
    check_folder(folder, BEST_ELEVATION)
    config_path = folder / "config.toml"
    if resume and config_path.exists():
        stored = load_config(config_path)
        names = [field.name for field in fields(config)]
        different = [name for name in names if getattr(stored, name) != getattr(config, name)]
        if different:
            raise OtherSearchError(f"{folder} holds a search with another {', '.join(different)}")
    else:
        old_files = [*(folder / "heights").glob("*km.json"), *(folder / "designs").glob("*km_*.toml")]
        for path in [*old_files, folder / "designs.csv", folder / "best_design.toml"]:
            path.unlink(missing_ok=True)
        folder.mkdir(parents=True, exist_ok=True)
        write_atomically(config_path, lambda path: save_config(config, path))
    (folder / "heights").mkdir(exist_ok=True)


def main(arguments: Sequence[str] | None = None) -> int:
    """Run `walkersim synthesize best-elevation` with the arguments after those words."""
    options = _parser().parse_args(arguments)
    logging.basicConfig(format="%(message)s")
    logging.getLogger("walkersim").setLevel(logging.INFO)
    try:
        config = _config_from(options)
        name = f"{Path(options.config).stem}_{config.num_sats}_satellites"
        folder = options.output or Path("runs") / name
        print(f"{question(config)}\n", flush=True)
        search = find_best_elevation(
            config,
            folder,
            num_threads=options.threads,
            resume=not options.no_resume,
            max_minutes=options.max_minutes,
            side=options.side,
        )
    except OtherSearchError as error:
        return _refused(
            f"{error}. Add --output DIR to write to another folder, or --no-resume to delete that search and "
            "start again"
        )
    except OtherContentError as error:
        return _refused(f"{error}. Add --output DIR to write to another folder")
    except (ValueError, OSError) as error:
        return _refused(str(error))
    print()
    answers = "\n\n".join(answer(config, height) for height in search.heights)
    print("\n\n".join(filter(None, [answers, tables(search), meaning(search)])))
    if search.best is not None:
        print(
            f"\nWrote {folder / 'designs.csv'}, and each design to simulate or view in {folder / 'designs'}"
        )
    return 0


def _refused(problem: str) -> int:
    print(f"walkersim synthesize best-elevation: {problem}", file=sys.stderr)
    return 1


def _config_from(options: argparse.Namespace) -> BestElevationConfig:
    """Return the configuration that a person named, with the changes of the command line."""
    config = load_config_or_preset(options.config, ZoneSearchConfig)
    changes = {
        "num_sats": options.num_sats,
        "kind": options.kind,
        "max_num_planes": options.max_planes,
        "min_satellites_in_view": options.min_satellites_in_view,
    }
    if options.orbit_height_km is not None:
        changes["orbit_heights_km"] = as_config_value(options.orbit_height_km)
    changes = {name: value for name, value in changes.items() if value is not None}
    if isinstance(config, BestElevationConfig):
        return replace(config, **changes)
    if options.num_sats is None:
        raise ValueError(f"{options.config} does not say how many satellites there are: add --num-sats N")
    shared = {field.name: getattr(config, field.name) for field in fields(ZoneSearchConfig)}
    return BestElevationConfig(**shared | changes)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="walkersim synthesize best-elevation",
        description="Find the constellation of at most so many satellites that always keeps one highest "
        "above the horizon, everywhere in a region, and what fewer planes cost. A search that was stopped "
        "continues when the same command is given again.",
    )
    presets = ", ".join(preset_names(SmallestSearchConfig))
    parser.add_argument(
        "config",
        help="a .toml file for this search or for `walkersim synthesize numerical`, whose minimum elevation "
        f"is then left out, or a preset: {presets}",
    )
    parser.add_argument("--num-sats", type=int, metavar="N", help="how many satellites there are at most")
    parser.add_argument("--kind", choices=("delta", "star", "both"), help="Walker Delta, Walker Star or both")
    parser.add_argument("--max-planes", type=int, metavar="P", help="use no more planes than this")
    parser.add_argument(
        "--min-satellites-in-view", type=int, metavar="K", help="satellites that every place needs at once"
    )
    add_orbit_height_option(parser, "other orbit heights than the configuration's")
    parser.add_argument(
        "--output", type=Path, metavar="DIR", help="folder (default: runs/<name of config>_<N>_satellites)"
    )
    parser.add_argument("--threads", type=int, metavar="N", help="processors to use (default: all)")
    parser.add_argument(
        "--max-minutes",
        type=float,
        metavar="M",
        help="stop after this time and keep what is proven until then (default: no limit)",
    )
    parser.add_argument(
        "--side",
        choices=get_args(Side),
        help="put the users of the simulations into the same latitudes south of the equator, or on both "
        "sides of it, where the constellation serves them just as well (default: the region of the search)",
    )
    parser.add_argument(
        "--no-resume", action="store_true", help="delete what an earlier search left in the folder"
    )
    return parser
