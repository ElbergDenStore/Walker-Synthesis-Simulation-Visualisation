"""The altitude sweep: the smallest constellation that covers a region, at each of many orbit heights.

    result = sweep(load_preset("regional_delta"), "runs/Master_Sweep")

A constellation that covers a region also covers it from a greater orbit height. The sweep therefore starts
at the greatest height and skips, at each next one, the sizes that were already too small (section III of the
paper, run_altitude_sweep.m). Every finished height is written to disk at once, and a sweep that was stopped
continues where it was. The files are described in sweep_files.py.
"""

import argparse
import logging
import os
import sys
import time
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np

from walkersim.config.presets import load_preset, preset_names
from walkersim.config.synthesis import EvenlySpaced, SynthesisConfig
from walkersim.config.toml_files import load_config, save_config
from walkersim.provenance import git_state, package_versions
from walkersim.synthesis.candidates import candidate_grid
from walkersim.synthesis.gridsearch import GridsearchResult, gridsearch
from walkersim.synthesis.stages import Stage, draw_start_time, stages_of, worst_coverage_pct
from walkersim.synthesis.sweep_files import (
    AltitudeResult,
    FilterPerformance,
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


def sweep(
    config: SynthesisConfig, output_folder: Path | str, *, num_threads: int | None = None, resume: bool = True
) -> SweepResult:
    """Search every orbit height of `config`, highest first, and write the results to `output_folder`.

    With `resume`, orbit heights that the folder already holds are not searched again; the folder must then
    have been made with an equal configuration. Without it, the orbit heights in the folder are deleted.
    """
    folder = Path(output_folder)
    _prepare_folder(config, folder, resume)
    num_threads = num_threads or os.cpu_count()
    made_with = {"git": git_state(), "versions": package_versions(), "num_threads": num_threads}

    hint_total_sats = config.min_total_sats
    near_misses: tuple[int, ...] = ()
    for orbit_height_km in sorted(config.orbit_heights_km.values().tolist(), reverse=True):
        path = altitude_path(folder, orbit_height_km)
        if path.exists():
            altitude = read_altitude(path)
        else:
            begin_s = time.perf_counter()
            search, new_near_misses = search_with_hint(
                config, orbit_height_km * 1e3, hint_total_sats, near_misses, num_threads
            )
            altitude = _altitude_result(
                search,
                hint_total_sats=hint_total_sats,
                num_rechecked=len(near_misses),
                near_misses=new_near_misses,
                wall_time_s=time.perf_counter() - begin_s,
                made_with=made_with,
            )
            write_atomically(altitude_path(folder, orbit_height_km, ".csv"), search.to_csv)
            write_altitude(folder, altitude)
            write_overview(folder)
            _log_altitude(altitude)
        near_misses = altitude.near_misses
        if altitude.selected is not None:
            hint_total_sats = altitude.selected.total_sats

    write_overview(folder)
    return read_sweep(folder)


def search_with_hint(
    config: SynthesisConfig,
    orbit_height_m: float,
    hint_total_sats: int,
    near_misses: Sequence[int],
    num_threads: int | None = None,
) -> tuple[GridsearchResult, tuple[int, ...]]:
    """Search one orbit height from `hint_total_sats` upwards. Return the result and the new near misses.

    The hint is the smallest size that passed at a greater orbit height. A hint that is too large would
    silently give a constellation that is larger than necessary, here and at every orbit height below. That
    happens if a smaller design covers the region, but failed above by an unlucky start time.

    Such a design is a near miss: a candidate, given by its index in the full grid, that has fewer satellites
    than the hint and passed the first stage above, but not all stages. The near misses are simulated again
    here. If one passes, the search starts at its size instead.

    Trying whole sizes below the hint would cost far more and protect less, because the sizes that can cover
    a region have gaps: at 700 km designs of 96 and 100 satellites do, but none of 98 or 99.
    """
    stages = stages_of(config)
    candidates = candidate_grid(config)[list(near_misses)]
    count_stages = partial(_num_stages_passed, config, orbit_height_m, stages)
    with ThreadPoolExecutor(num_threads or os.cpu_count()) as threads:
        num_stages_passed = np.array(list(threads.map(count_stages, candidates)), dtype=int)

    passing_sizes = candidates["total_sats"][num_stages_passed == len(stages)].tolist()
    if passing_sizes:
        logger.info("%d satellites also cover the region: searching from there", min(passing_sizes))
    first_size = min([hint_total_sats, *passing_sizes])
    search = gridsearch(replace(config, min_total_sats=first_size), orbit_height_m, stages, num_threads)

    is_near_miss = search.passed[:, 0] & ~search.passed[:, -1]
    if len(search.passing):
        is_near_miss &= search.candidates["total_sats"] < search.passing["total_sats"][0]
    still_near = candidates["index"][(num_stages_passed > 0) & (candidates["total_sats"] < first_size)]
    return search, (*still_near.tolist(), *search.candidates["index"][is_near_miss].tolist())


def _num_stages_passed(
    config: SynthesisConfig, orbit_height_m: float, stages: Sequence[Stage], candidate: np.void
) -> int:
    """Simulate one candidate as `gridsearch` does, and return how many stages it passes."""
    start_time_utc = draw_start_time(config, int(candidate["index"]))
    for num_passed, stage in enumerate(stages):
        if not stage.passes(worst_coverage_pct(config, orbit_height_m, candidate, stage, start_time_utc)):
            return num_passed
    return len(stages)


def representative_design(passing: Sequence[PassingDesign]) -> PassingDesign:
    """Return the design whose inclination is nearest the middle of the passing band.

    The band goes from the lowest to the highest inclination in `passing`, which holds designs of equal size.
    They are equally good by the criterion of the search, and the middle of the band is farthest from failing.
    Of two designs equally near, the first in the order of the grid is taken: fewer planes, then lower
    phasing, then lower inclination. MATLAB stores whichever design a worker finished first.

    If the designs differ in planes or phasing, their inclinations need not form one unbroken band. The rule
    is applied to all of them together nevertheless.
    """
    inclinations_deg = [design.inclination_deg for design in passing]
    middle_deg = (min(inclinations_deg) + max(inclinations_deg)) / 2
    # Rounded, so that equal distances compare as equal.
    return min(passing, key=lambda design: round(abs(design.inclination_deg - middle_deg), 9))


def _prepare_folder(config: SynthesisConfig, folder: Path, resume: bool) -> None:
    """Create the folder with its configuration, or check that an existing one belongs to this sweep."""
    config_path = folder / "config.toml"
    (folder / "altitudes").mkdir(parents=True, exist_ok=True)
    if resume and config_path.exists():
        if load_config(config_path) != config:
            raise ValueError(f"{config_path} is another configuration; use another folder or do not resume")
        return
    for orbit_height_file in (folder / "altitudes").glob("*km.*"):
        orbit_height_file.unlink()
    write_atomically(config_path, lambda path: save_config(config, path))


def _altitude_result(search: GridsearchResult, **stored_unchanged: Any) -> AltitudeResult:
    """Collect what is stored of one search; `stored_unchanged` are the fields that do not come from it."""
    all_passing = search.passing
    smallest = all_passing[all_passing["total_sats"] == all_passing["total_sats"][:1]]
    passing = tuple(
        PassingDesign(**{name: design[name].item() for name in PassingDesign.__dataclass_fields__})
        for design in smallest
    )
    stage_times_s = np.nansum(search.evaluation_time_s, axis=0).tolist()
    stages = zip(
        search.stages, search.num_entered.tolist(), search.num_passed.tolist(), stage_times_s, strict=True
    )
    return AltitudeResult(
        orbit_height_km=search.orbit_height_m / 1e3,
        full_grid_size=search.full_grid_size,
        reduced_grid_size=search.reduced_grid_size,
        stages=tuple(StageCount(stage.name, *numbers) for stage, *numbers in stages),
        selected=representative_design(passing) if passing else None,
        passing=passing,
        num_passed_in_total=len(all_passing),
        **stored_unchanged,
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run `walkersim synthesize numerical` with the arguments after those words."""
    parser = argparse.ArgumentParser(
        prog="walkersim synthesize numerical",
        description="Search for the smallest constellation that covers a region, at each orbit height. "
        "A sweep that was stopped continues when the same command is given again.",
    )
    parser.add_argument("config", help=f"a .toml file, or a preset: {', '.join(preset_names())}")
    parser.add_argument("--output", type=Path, metavar="DIR", help="folder (default: runs/<run_name>)")
    parser.add_argument("--threads", type=int, metavar="N", help="default: the number of processors")
    parser.add_argument(
        "--heights-km",
        type=parse_heights,
        metavar="FIRST:STEP:LAST",
        help="other orbit heights than the configuration's, for example 500:10:1200, or a single one",
    )
    parser.add_argument(
        "--no-resume", action="store_true", help="delete the finished orbit heights in the folder"
    )
    options = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    try:
        config = _load(options.config)
        if options.heights_km is not None:
            config = replace(config, orbit_heights_km=options.heights_km)
        folder = options.output or Path("runs") / config.run_name
        sweep(config, folder, num_threads=options.threads, resume=not options.no_resume)
    except (ValueError, OSError) as error:
        print(f"walkersim synthesize numerical: {error}", file=sys.stderr)
        return 1
    print(format_filter_table(filter_performance(folder)))
    print(f"Wrote {folder / 'optimal_constellations.csv'}")
    return 0


def _load(name_or_path: str) -> SynthesisConfig:
    """Load a TOML file or, without the ending .toml, a preset."""
    config = load_config(name_or_path) if name_or_path.endswith(".toml") else load_preset(name_or_path)
    if not isinstance(config, SynthesisConfig):
        raise ValueError(f"{name_or_path} describes a simulation, not a search: use walkersim simulate")
    return config


def parse_heights(text: str) -> EvenlySpaced:
    """Read orbit heights written as `first:step:last`, or as a single number."""
    numbers = [float(part) for part in text.split(":")]
    if len(numbers) == 1:
        return EvenlySpaced(first=numbers[0], last=numbers[0], count=1)
    first, step, last = numbers
    count = round((last - first) / step) + 1
    if not np.isclose(first + (count - 1) * step, last):
        raise argparse.ArgumentTypeError(f"{text}: steps of {step:g} from {first:g} do not reach {last:g}")
    return EvenlySpaced(first=first, last=last, count=count)


def format_filter_table(performance: FilterPerformance) -> str:
    """Return the paper's multi-stage filtering table as text."""
    rows = [
        ("Full grid", performance.full_grid_size, None),
        ("Reduced grid", performance.reduced_grid_size, None),
        *((stage.name, stage.num_entered, stage.mean_evaluation_time_s) for stage in performance.stages),
    ]
    lines = ["Stage         Constellations  % of previous  Mean time (s)"]
    previous = None
    for name, count, mean_time_s in rows:
        share = f"{100 * count / previous:.2f}" if previous else "-"
        time_text = "-" if mean_time_s is None else f"{mean_time_s:.4f}"
        lines.append(f"{name:12}  {count:14,}  {share:>13}  {time_text:>13}")
        previous = count
    lines.append(
        f"{performance.num_altitudes} orbit heights, {performance.wall_time_s / 3600:.2f} h, "
        f"{performance.num_valid_designs} valid designs"
    )
    return "\n".join(lines)


def _log_altitude(altitude: AltitudeResult) -> None:
    size = "no design" if altitude.selected is None else f"{altitude.selected.total_sats} satellites"
    logger.info(
        "%g km: %s, %d passing, %.1f s",
        altitude.orbit_height_km,
        size,
        len(altitude.passing),
        altitude.wall_time_s,
    )
