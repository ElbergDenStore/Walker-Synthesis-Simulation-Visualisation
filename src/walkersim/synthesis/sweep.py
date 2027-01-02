"""The altitude sweep: the smallest constellation that covers a region, at each of many orbit heights.

    result = sweep(load_preset("regional_delta"), "runs/regional_delta")

The sweep starts at the greatest height, because a design that fails there also fails below and need not be
tried again (section III of the paper; `candidates_left` says when this is a proof). Every finished height is
written to disk at once, and a sweep that was stopped continues where it was. The files are described in
sweep_files.py.
"""

import argparse
import logging
import sys
from collections.abc import Sequence
from dataclasses import fields, replace
from pathlib import Path
from typing import Any

import numpy as np

from walkersim.config.backhaul import describe_backhaul, service_requirement
from walkersim.config.presets import load_config_or_preset, preset_names
from walkersim.config.result_folder import SEARCH, OtherContentError, check_folder
from walkersim.config.synthesis import SynthesisConfig
from walkersim.config.toml_files import SAMPLED_BEFORE, load_stored_config, save_config
from walkersim.processors import threads_or_all_processors
from walkersim.provenance import git_state, package_versions
from walkersim.synthesis.candidates import candidate_grid
from walkersim.synthesis.gridsearch import gridsearch
from walkersim.synthesis.gridsearch_result import GridsearchResult
from walkersim.synthesis.height_option import add_orbit_height_option, as_config_value
from walkersim.synthesis.search_log import table_head, table_row, totals
from walkersim.synthesis.sweep_files import (
    AltitudeResult,
    PassingDesign,
    StageCount,
    SweepResult,
    altitude_path,
    filter_performance,
    read_altitude,
    read_sweep,
    write_altitude,
    write_atomically,
    write_overview,
)

logger = logging.getLogger(__name__)


class OtherSearchError(ValueError):
    """The folder holds a search with another configuration, which must not be mixed with this one."""


def sweep(
    config: SynthesisConfig,
    folder: Path | str,
    *,
    num_threads: int | None = None,
    resume: bool = True,
    store_candidates: bool = True,
) -> SweepResult:
    """Search every orbit height of `config`, highest first, and write the results to `folder`.

    With `resume`, orbit heights that the folder already holds are not searched again; the folder must then
    have been made with an equal configuration. So a sampled search of an older program, with even steps and
    no closer look, is not continued in another way. Without `resume`, the orbit heights in the folder are
    deleted. A folder that holds anything but a search is refused either way.
    `store_candidates` also writes the table that says of every candidate why it was rejected. `num_threads`
    is how many processors to use, by default all.
    """
    folder = Path(folder)
    num_threads = threads_or_all_processors(num_threads)
    _prepare_folder(config, folder, resume)
    made_with = {"git": git_state(), "versions": package_versions(), "num_threads": num_threads}
    grid = candidate_grid(config)
    grid = grid[grid["num_sats"] >= config.min_num_sats]

    logger.info(table_head(config))
    above: AltitudeResult | None = None
    for orbit_height_km in sorted(set(config.orbit_height_values_km()), reverse=True):
        path = altitude_path(folder, orbit_height_km)
        if path.exists():
            above = read_altitude(path)
            logger.info(table_row(above, is_stored=True))
            continue
        candidates = (
            grid if above is None else candidates_left(config, grid, above.passing, above.undecided_indices)
        )
        search = gridsearch(config, orbit_height_km * 1e3, num_threads=num_threads, candidates=candidates)
        above = _altitude_result(search, made_with)
        if store_candidates:
            write_atomically(altitude_path(folder, orbit_height_km, ".h5"), search.candidates_to_hdf5)
        write_altitude(folder, above)
        write_overview(folder)
        logger.info(table_row(above))

    write_overview(folder)
    return read_sweep(folder)


def candidates_left(
    config: SynthesisConfig,
    grid: np.ndarray,
    passing_above: Sequence[PassingDesign],
    undecided_above: Sequence[int] = (),
) -> np.ndarray:
    """Return the part of the grid that can still pass, given the smallest designs that passed above and the
    `index` of those that were left undecided there.

    For a Walker Delta on circular two-body orbits, a gap at one height proves a gap at every lower one. The
    satellites pass through the same directions from the Earth's centre, whatever their height, and a
    satellite in a given direction stands lower for every user if it is nearer to the Earth. So the place and
    the arrangement of satellites that made the gap make it again. This takes a region that spans all
    longitudes, or time enough for the Earth to turn every longitude under every arrangement.

    What is left are the designs that passed above or were undecided, and the larger ones, which were not
    tried. The whole grid is left in the other cases:

    - The distance between the planes of a Walker Star is chosen for each height, so it is another design.
    - SGP4 moves satellites up and down by several kilometres, as much as heights differ in a sweep.
    - With a backhaul, a gap also depends on how the Earth is turned, because ground stations stand at fixed
      longitudes. Satellites at another height are elsewhere when the Earth has turned as far, and a limited
      time does not try every combination.

    With a coverage threshold below 100 %, chance decides whether a design with a small gap is accepted. Then
    only smaller designs are left out, as in the paper's sweep.
    """
    if config.kind == "star" or config.propagator != "kepler" or config.backhaul is not None:
        return grid
    if not passing_above:
        return grid if config.allows_gaps else grid[np.isin(grid["index"], undecided_above)]
    smallest_size = passing_above[0].num_sats
    is_larger = grid["num_sats"] > smallest_size
    if config.allows_gaps:
        return grid[is_larger | (grid["num_sats"] == smallest_size)]
    indices_above = [*(design.index for design in passing_above), *undecided_above]
    return grid[is_larger | np.isin(grid["index"], indices_above)]


def _prepare_folder(config: SynthesisConfig, folder: Path, resume: bool) -> None:
    """Create the folder with its configuration, or check that an existing one belongs to this sweep."""
    check_folder(folder, SEARCH)
    config_path, altitudes = folder / "config.toml", folder / "altitudes"
    if resume and config_path.exists():
        stored = load_stored_config(config_path)
        names = [field.name for field in fields(config)]
        different = [name for name in names if getattr(stored, name) != getattr(config, name)]
        if different:
            there = [f"{name} = {getattr(stored, name)}" for name in SAMPLED_BEFORE if name in different]
            raise OtherSearchError(
                f"{folder} holds a search with another {', '.join(different)}"
                + (f" (there: {', '.join(there)})" if there else "")
            )
    else:
        for orbit_height_file in altitudes.glob("*km.*"):
            orbit_height_file.unlink()
        folder.mkdir(parents=True, exist_ok=True)
        write_atomically(config_path, lambda path: save_config(config, path))
    # After the configuration, which says whose folder this is should the sweep stop here.
    altitudes.mkdir(exist_ok=True)


def _altitude_result(search: GridsearchResult, made_with: dict[str, Any]) -> AltitudeResult:
    """Collect what is stored of one search."""
    all_passing = search.passing
    smallest = all_passing[all_passing["num_sats"] == all_passing["num_sats"][:1]]
    margins_deg = search.margin_deg[search.is_passing][: len(smallest)]
    passing = tuple(
        PassingDesign(
            **{name: design[name].item() for name in design.dtype.names},
            margin_deg=None if np.isnan(margin_deg) else float(margin_deg),
        )
        for design, margin_deg in zip(smallest, margins_deg, strict=True)
    )
    stages = tuple(
        StageCount(name, *numbers)
        for name, *numbers in zip(
            search.stage_names,
            search.num_entered.tolist(),
            search.num_passed.tolist(),
            search.num_samples.sum(axis=0).tolist(),
            np.nansum(search.evaluation_time_s, axis=0).tolist(),
            strict=True,
        )
    )
    return AltitudeResult(
        orbit_height_km=search.orbit_height_m / 1e3,
        full_grid_size=search.full_grid_size,
        reduced_grid_size=search.reduced_grid_size,
        stages=stages,
        sizes=search.sizes,
        wall_time_s=search.wall_time_s,
        passing=passing,
        num_passed_in_total=len(all_passing),
        made_with=made_with,
        undecided_indices=search.undecided_indices,
    )


def main(arguments: Sequence[str] | None = None) -> int:
    """Run `walkersim synthesize grid` with the arguments after those words."""
    options = _parser().parse_args(arguments)

    logging.basicConfig(format="%(message)s")
    logging.getLogger("walkersim").setLevel(logging.DEBUG if options.verbose else logging.INFO)
    try:
        config = load_config_or_preset(options.config, SynthesisConfig)
        if options.orbit_height_km is not None:
            config = replace(config, orbit_heights_km=as_config_value(options.orbit_height_km))
        folder = options.output or Path("runs") / Path(options.config).stem
        sweep(
            config,
            folder,
            num_threads=options.threads,
            resume=not options.no_resume,
            store_candidates=not options.no_candidates,
        )
    except OtherSearchError as error:
        print(
            f"walkersim synthesize grid: {error}. Add --output DIR to write to another folder, or "
            "--no-resume to delete that search and start again",
            file=sys.stderr,
        )
        return 1
    except OtherContentError as error:
        print(
            f"walkersim synthesize grid: {error}. Add --output DIR to write to another folder",
            file=sys.stderr,
        )
        return 1
    except (ValueError, OSError) as error:
        print(f"walkersim synthesize grid: {error}", file=sys.stderr)
        return 1
    print(f"\n{totals(config, filter_performance(folder))}")
    print(f"Service requirement: {service_requirement(config.backhaul)}")
    if config.backhaul is not None:
        print(f"  {describe_backhaul(config.backhaul)}")
    print(f"Wrote {folder / 'optimal_constellations.csv'}")
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="walkersim synthesize grid",
        description="Search for the smallest constellation that covers a region, at each orbit height. "
        "A sweep that was stopped continues when the same command is given again.",
    )
    presets = ", ".join(preset_names(SynthesisConfig))
    parser.add_argument("config", help=f"a .toml file, or a preset: {presets}")
    parser.add_argument("--output", type=Path, metavar="DIR", help="folder (default: runs/<name of config>)")
    parser.add_argument("--threads", type=int, metavar="N", help="processors to use (default: all)")
    add_orbit_height_option(parser, "other orbit heights than the configuration's")
    parser.add_argument(
        "--no-resume", action="store_true", help="delete the finished orbit heights in the folder"
    )
    parser.add_argument(
        "--no-candidates",
        action="store_true",
        help="do not write the table that says why each candidate was rejected",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="also say, for each number of satellites, how the candidates failed and which came closest",
    )
    return parser
