"""The main search, at one orbit height or many, and the command `walkersim synthesize numerical`.

    result = find_smallest(load_preset("greenland"), "runs/greenland")
    result.smallest                 # the fewest satellites
    result.heights[0].designs       # what fewer planes cost

The numbers come first: at every orbit height, from the greatest to the lowest, the designs with the fewest
satellites and with fewer planes, each with the first angles that cover. Only then does the search look for
better angles, so that nobody waits for a margin to learn a number. Everything that is proven is on disk at
once, and a search that was stopped continues where it was. `search.py` has the search itself,
`result_files.py` the files. `progress.py` writes what is known while the search runs, and ends it if it was
given a time.
"""

import argparse
import logging
import math
import sys
import time
from collections.abc import Sequence
from dataclasses import fields, replace
from functools import partial
from pathlib import Path
from typing import get_args

from walkersim.config.presets import load_config_or_preset, preset_names
from walkersim.config.result_folder import SMALLEST_SEARCH, OtherContentError, check_folder
from walkersim.config.smallest_search import SmallestSearchConfig
from walkersim.config.toml_files import load_config, save_config
from walkersim.processors import threads_or_all_processors
from walkersim.provenance import git_state, package_versions
from walkersim.synthesis.height_option import add_orbit_height_option, as_config_value
from walkersim.synthesis.parallel import MapInOrder, parallel_map
from walkersim.synthesis.sides import Side
from walkersim.synthesis.smallest.found_design import FoundDesign
from walkersim.synthesis.smallest.layouts import STAR_FAMILIES, DeltaFamily, Family
from walkersim.synthesis.smallest.progress import Progress, TimeIsUpError
from walkersim.synthesis.smallest.report import first_answer, meaning, question, tables
from walkersim.synthesis.smallest.result_files import (
    KindResult,
    SmallestSearchResult,
    height_path,
    not_searched_yet,
    read_height,
    read_search,
    write_designs,
    write_height,
    zone_of,
)
from walkersim.synthesis.smallest.search import FamilySearch, with_larger_margin
from walkersim.synthesis.sweep import OtherSearchError
from walkersim.synthesis.sweep_files import write_atomically

logger = logging.getLogger(__name__)

LAYOUTS_PER_PROCESSOR = 8
"""How many layouts are handed out at a time; affects only the speed."""
QUICKEST_FIRST = ("star", "delta")
"""The order in which the kinds are searched. A size has one layout of a Star for each number of planes and
many of a Delta, so the Stars mostly give an answer within seconds, also where the Deltas take minutes."""


def family_of(config: SmallestSearchConfig, kind: str) -> Family:
    """Return the constellations of one kind that a configuration allows."""
    planes = (1, config.max_num_planes or math.inf)
    if kind == "star":
        return replace(STAR_FAMILIES["half-stagger"], num_planes_range=planes)
    return DeltaFamily(config.inclination_range_deg, num_planes_range=planes)


def find_smallest(
    config: SmallestSearchConfig,
    folder: Path | str,
    *,
    num_threads: int | None = None,
    resume: bool = True,
    max_minutes: float | None = None,
    side: Side | None = None,
) -> SmallestSearchResult:
    """Search every orbit height of `config` and write the results to `folder`.

    With `resume`, orbit heights that the folder holds finished are not searched again; the folder must then
    have been made with an equal configuration. Without it, they are deleted. `num_threads` is how many
    processors to use, by default all. The result does not depend on it.

    After `max_minutes` the search ends and returns what is proven until then: see `is_finished` of the
    result, of an orbit height and of a kind. `side` puts the users in the simulations of the designs on
    another side of the equator (`walkersim/synthesis/sides.py`).
    """
    folder = Path(folder)
    num_threads = threads_or_all_processors(num_threads)
    _prepare_folder(config, folder, resume)
    made_with = {"git": git_state(), "versions": package_versions(), "num_threads": num_threads}
    progress = Progress(folder, made_with, max_minutes, side)
    with parallel_map(num_threads) as map_in_order:
        try:
            _search_heights(config, folder, num_threads, map_in_order, progress)
            _look_for_larger_margins(config, folder, map_in_order, progress)
        except TimeIsUpError:
            logger.info(f"Stopped after {max_minutes:g} minutes, as asked.")
    search = read_search(folder)
    write_designs(search, side)
    return search


def _search_heights(
    config: SmallestSearchConfig,
    folder: Path,
    num_threads: int,
    map_in_order: MapInOrder,
    progress: Progress,
) -> None:
    """Find the designs at every orbit height, from the greatest to the lowest."""
    at_once = 1 if num_threads == 1 else LAYOUTS_PER_PROCESSOR * num_threads
    searches = {
        kind: FamilySearch(zone_of(config), family_of(config, kind), progress.watched(map_in_order), at_once)
        for kind in config.kinds
    }
    for height_km in sorted(set(config.orbit_height_values_km()), reverse=True):
        path = height_path(folder, height_km)
        stored = {kind.kind: kind for kind in read_height(path).kinds} if path.exists() else {}
        if not stored:
            progress.begin(height_km, [not_searched_yet(kind) for kind in config.kinds])
        elif not all(kind.is_finished for kind in stored.values()):
            progress.begin(height_km, list(stored.values()))
        for kind in sorted(config.kinds, key=QUICKEST_FIRST.index):
            if kind in stored:
                _continue_after(searches[kind], stored[kind])
            if kind not in stored or not stored[kind].is_finished:
                _search_kind(searches[kind], kind, height_km, progress)


def _search_kind(search: FamilySearch, kind: str, height_km: float, progress: Progress) -> None:
    """Find the designs of one kind at one orbit height."""
    begin_s = time.perf_counter()
    designs: list[FoundDesign] = []

    def known(searched_to: int, is_finished: bool = False) -> KindResult:
        return _kind_result(search, kind, designs, begin_s, searched_to, is_finished)

    progress.follow(known)
    for design in search.designs_at(height_km * 1e3):
        designs.append(design)
        result = known(search.searched_to)
        progress.has_found(result)
        if len(designs) == 1:  # the answer, before what fewer planes cost
            logger.info(first_answer(height_km, result))
    result = known(search.searched_to, is_finished=True)
    progress.has_found(result)
    if not designs:
        logger.info(first_answer(height_km, result))


def _kind_result(
    search: FamilySearch,
    kind: str,
    designs: Sequence[FoundDesign],
    begin_s: float,
    searched_to: int,
    is_finished: bool,
) -> KindResult:
    return KindResult(
        kind=kind,
        designs=tuple(designs),
        lower_bound=None if math.isinf(search.lower_bound) else int(search.lower_bound),
        searched_to=searched_to,
        planes_that_never_cover=tuple(sorted(search.planes_that_never_cover)),
        num_undecided=len(search.undecided),
        undecided_planes=tuple(sorted(search.undecided_planes)),
        num_layouts=search.num_layouts,
        search_time_s=time.perf_counter() - begin_s,
        is_finished=is_finished,
    )


def _continue_after(search: FamilySearch, known: KindResult) -> None:
    """Tell a search what is known of its kind, at a finished orbit height, which settles as much for the
    lower ones, or at the height where it was stopped."""
    search.planes_that_never_cover |= set(known.planes_that_never_cover)
    if known.num_undecided:
        return
    if known.designs:
        search.smallest_above = known.designs[0].num_sats
    elif not known.is_finished:
        search.smallest_above = max(search.smallest_above, known.searched_to + 1)


def _look_for_larger_margins(
    config: SmallestSearchConfig, folder: Path, map_in_order: MapInOrder, progress: Progress
) -> None:
    """Give the designs of every orbit height better angles, one kind after the other."""
    for height in read_search(folder).heights:
        if height.has_best_margins:
            continue
        kinds = []
        for kind in height.kinds:
            progress.check_time()
            improve = partial(with_larger_margin, zone_of(config), family_of(config, kind.kind))
            kinds.append(replace(kind, designs=tuple(map_in_order(improve, kind.designs))))
        write_height(folder, replace(height, kinds=tuple(kinds), has_best_margins=True))


def _prepare_folder(config: SmallestSearchConfig, folder: Path, resume: bool) -> None:
    """Create the folder with its configuration, or check that an existing one belongs to this search."""
    check_folder(folder, SMALLEST_SEARCH)
    config_path = folder / "config.toml"
    if resume and config_path.exists():
        stored = load_config(config_path)
        names = [field.name for field in fields(config)]
        different = [name for name in names if getattr(stored, name) != getattr(config, name)]
        if different:
            raise OtherSearchError(f"{folder} holds a search with another {', '.join(different)}")
    else:
        for height_file in (folder / "heights").glob("*km.json"):
            height_file.unlink()
        folder.mkdir(parents=True, exist_ok=True)
        write_atomically(config_path, lambda path: save_config(config, path))
    (folder / "heights").mkdir(exist_ok=True)


def main(arguments: Sequence[str] | None = None) -> int:
    """Run `walkersim synthesize numerical` with the arguments after those words."""
    options = _parser().parse_args(arguments)
    logging.basicConfig(format="%(message)s")
    logging.getLogger("walkersim").setLevel(logging.DEBUG if options.verbose else logging.INFO)
    try:
        config = load_config_or_preset(options.config, SmallestSearchConfig)
        if options.orbit_height_km is not None:
            config = replace(config, orbit_heights_km=as_config_value(options.orbit_height_km))
        if options.max_planes is not None:
            config = replace(config, max_num_planes=options.max_planes)
        folder = options.output or Path("runs") / Path(options.config).stem
        print(f"{question(config)}\n", flush=True)
        search = find_smallest(
            config,
            folder,
            num_threads=options.threads,
            resume=not options.no_resume,
            max_minutes=options.max_minutes,
            side=options.side,
        )
    except OtherSearchError as error:
        print(
            f"walkersim synthesize numerical: {error}. Add --output DIR to write to another folder, or "
            "--no-resume to delete that search and start again",
            file=sys.stderr,
        )
        return 1
    except OtherContentError as error:
        print(
            f"walkersim synthesize numerical: {error}. Add --output DIR to write to another folder",
            file=sys.stderr,
        )
        return 1
    except (ValueError, OSError) as error:
        print(f"walkersim synthesize numerical: {error}", file=sys.stderr)
        return 1
    print("\n\n".join(filter(None, ["", tables(search), meaning(search)])).removeprefix("\n"))
    if search.smallest is not None:
        print(
            f"\nWrote {folder / 'designs.csv'}, and each design to simulate or view in {folder / 'designs'}"
        )
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="walkersim synthesize numerical",
        description="Find the constellation with the fewest satellites that covers a region at all times, "
        "and what designs with fewer planes cost. A search that was stopped continues when the same command "
        "is given again.",
    )
    presets = ", ".join(preset_names(SmallestSearchConfig))
    parser.add_argument("config", help=f"a .toml file, or a preset: {presets}")
    parser.add_argument("--output", type=Path, metavar="DIR", help="folder (default: runs/<name of config>)")
    parser.add_argument("--threads", type=int, metavar="N", help="processors to use (default: all)")
    add_orbit_height_option(parser, "other orbit heights than the configuration's")
    parser.add_argument(
        "--max-planes",
        type=int,
        metavar="P",
        help="use no more planes than this (default: the configuration's)",
    )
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
        "--no-resume", action="store_true", help="delete the finished orbit heights in the folder"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="also say after each number of satellites that it is not enough",
    )
    return parser
