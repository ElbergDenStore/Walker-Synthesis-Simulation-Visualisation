"""The main search, at one orbit height or many, and the command `walkersim synthesize numerical`.

    result = find_smallest(load_preset("greenland"), "runs/greenland")
    result.smallest                 # the fewest satellites
    result.answer_is                # "the smallest", or what else may be said of it (`result_files.py`)
    result.heights[0].designs       # what fewer planes cost

The numbers come first: at every orbit height, from the greatest to the lowest, the designs with the fewest
satellites and with fewer planes, each with the first angles that cover. Only then does the search look for
better angles, so that nobody waits for a margin to learn a number. Every finished height is on disk at once,
and a search that was stopped continues where it was. `search.py` has the search itself, `result_files.py` the
files.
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

from walkersim.config.presets import load_config_or_preset, preset_names
from walkersim.config.result_folder import SMALLEST_SEARCH, OtherContentError, check_folder
from walkersim.config.smallest_search import SmallestSearchConfig
from walkersim.config.toml_files import load_config, save_config
from walkersim.processors import threads_or_all_processors
from walkersim.provenance import git_state, package_versions
from walkersim.synthesis.height_option import add_orbit_height_option, as_config_value
from walkersim.synthesis.parallel import MapInOrder, parallel_map
from walkersim.synthesis.smallest.found_design import FoundDesign, as_undecided
from walkersim.synthesis.smallest.layouts import STAR_FAMILIES, DeltaFamily, Family
from walkersim.synthesis.smallest.report import first_answer, meaning, question, tables
from walkersim.synthesis.smallest.result_files import (
    HeightResult,
    KindResult,
    SmallestSearchResult,
    height_path,
    read_height,
    read_search,
    write_height,
    zone_of,
)
from walkersim.synthesis.smallest.search import FamilySearch, with_larger_margin
from walkersim.synthesis.sweep import OtherSearchError
from walkersim.synthesis.sweep_files import write_atomically

logger = logging.getLogger(__name__)

LAYOUTS_PER_PROCESSOR = 8
"""How many layouts are handed out at a time; affects only the speed."""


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
) -> SmallestSearchResult:
    """Search every orbit height of `config` and write the results to `folder`.

    With `resume`, orbit heights that the folder already holds are not searched again; the folder must then
    have been made with an equal configuration. Without it, they are deleted. `num_threads` is how many
    processors to use, by default all. The result does not depend on it.
    """
    folder = Path(folder)
    num_threads = threads_or_all_processors(num_threads)
    _prepare_folder(config, folder, resume)
    made_with = {"git": git_state(), "versions": package_versions(), "num_threads": num_threads}
    heights_km = sorted(set(config.orbit_height_values_km()), reverse=True)
    with parallel_map(num_threads) as map_in_order:
        at_once = 1 if num_threads == 1 else LAYOUTS_PER_PROCESSOR * num_threads
        searches = {
            kind: FamilySearch(zone_of(config), family_of(config, kind), map_in_order, at_once)
            for kind in config.kinds
        }
        for height_km in heights_km:
            path = height_path(folder, height_km)
            if path.exists():
                _continue_after(searches, read_height(path))
                continue
            write_height(
                folder, HeightResult(height_km, _search_height(searches, height_km), False, made_with)
            )
        for height in read_search(folder).heights:
            if not height.has_best_margins:
                write_height(folder, _with_larger_margins(config, height, map_in_order))
    return read_search(folder)


def _search_height(searches: dict[str, FamilySearch], height_km: float) -> tuple[KindResult, ...]:
    """Find the designs of all kinds at one orbit height, one kind after the other."""
    kinds: list[KindResult] = []
    for number, (kind, search) in enumerate(searches.items(), start=1):
        smallest_known = min((one.designs[0].num_sats for one in kinds if one.designs), default=math.inf)
        come_next = list(searches)[number:]
        kinds.append(_search_kind(search, kind, height_km, smallest_known, come_next))
    return tuple(kinds)


def _search_kind(
    search: FamilySearch, kind: str, height_km: float, smallest_known: float, come_next: Sequence[str]
) -> KindResult:
    """Find the designs of one kind at one orbit height. The kinds before it need `smallest_known` satellites,
    and those that `come_next` may need fewer than this one."""
    begin_s = time.perf_counter()
    designs: list[FoundDesign] = []
    for design in search.designs_at(height_km * 1e3, smallest_known):
        designs.append(design)
        if len(designs) == 1:  # the answer, before what fewer planes cost
            logger.info(first_answer(height_km, _kind_result(search, kind, designs, begin_s), come_next))
    result = _kind_result(search, kind, designs, begin_s)
    if not designs:
        logger.info(first_answer(height_km, result, come_next))
    return result


def _kind_result(
    search: FamilySearch, kind: str, designs: Sequence[FoundDesign], begin_s: float
) -> KindResult:
    return KindResult(
        kind=kind,
        designs=tuple(designs),
        lower_bound=None if math.isinf(search.lower_bound) else int(search.lower_bound),
        searched_to=search.searched_to,
        planes_that_never_cover=tuple(sorted(search.planes_that_never_cover)),
        num_undecided=len(search.undecided),
        undecided_planes=tuple(sorted(search.undecided_planes)),
        num_layouts=search.num_layouts,
        search_time_s=time.perf_counter() - begin_s,
        undecided_layouts=tuple(map(as_undecided, search.undecided + search.undecided_with_fewer_planes)),
        complete_up_to=None if math.isinf(search.complete_up_to) else int(search.complete_up_to),
    )


def _continue_after(searches: dict[str, FamilySearch], height: HeightResult) -> None:
    """Tell the searches what a finished orbit height has settled for the lower ones."""
    for kind in height.kinds:
        searches[kind.kind].planes_that_never_cover |= set(kind.planes_that_never_cover)
        if kind.designs and not kind.num_undecided:
            searches[kind.kind].smallest_above = kind.designs[0].num_sats


def _with_larger_margins(
    config: SmallestSearchConfig, height: HeightResult, map_in_order: MapInOrder
) -> HeightResult:
    """Return the result of an orbit height with better angles for its designs."""
    kinds = []
    for kind in height.kinds:
        improve = partial(with_larger_margin, zone_of(config), family_of(config, kind.kind))
        kinds.append(replace(kind, designs=tuple(map_in_order(improve, kind.designs))))
    return replace(height, kinds=tuple(kinds), has_best_margins=True)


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
        search = find_smallest(config, folder, num_threads=options.threads, resume=not options.no_resume)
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
    except ArithmeticError as error:
        print(
            f"walkersim synthesize numerical: a check of the program on itself failed: {error}. So there is "
            "no answer. This is a fault of the program and not of the question; please report it.",
            file=sys.stderr,
        )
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
        "--no-resume", action="store_true", help="delete the finished orbit heights in the folder"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="also say after each number of satellites that it is not enough",
    )
    return parser
