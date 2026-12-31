"""The altitude sweep: the smallest constellation that covers a region, at each of many orbit heights.

    result = sweep(load_preset("regional_delta"), "runs/Master_Sweep")

The sweep starts at the greatest height, because a design that fails there also fails below and need not be
tried again (section III of the paper; `candidates_left` says when this is a proof). Every finished height is
written to disk at once, and a sweep that was stopped continues where it was. The files are described in
sweep_files.py.
"""

import argparse
import logging
import os
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np

from walkersim.config.backhaul import describe_backhaul, service_requirement
from walkersim.config.presets import load_preset, preset_names
from walkersim.config.synthesis import EvenlySpaced, SynthesisConfig
from walkersim.config.toml_files import load_config, save_config
from walkersim.provenance import git_state, package_versions
from walkersim.synthesis.candidates import candidate_grid
from walkersim.synthesis.gridsearch import GridsearchResult, gridsearch
from walkersim.synthesis.stages import stages_of
from walkersim.synthesis.sweep_files import (
    SAMPLED_EVIDENCE,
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
    config: SynthesisConfig,
    folder: Path | str,
    *,
    num_threads: int | None = None,
    resume: bool = True,
    store_candidates: bool = True,
) -> SweepResult:
    """Search every orbit height of `config`, highest first, and write the results to `folder`.

    With `resume`, orbit heights that the folder already holds are not searched again; the folder must then
    have been made with an equal configuration. Without it, the orbit heights in the folder are deleted.
    `store_candidates` also writes the table that says of every candidate why it was rejected.
    """
    folder = Path(folder)
    _prepare_folder(config, folder, resume)
    num_threads = num_threads or os.cpu_count()
    made_with = {"git": git_state(), "versions": package_versions(), "num_threads": num_threads}
    grid = candidate_grid(config)
    grid = grid[grid["num_sats"] >= config.min_num_sats]

    above: AltitudeResult | None = None
    for orbit_height_km in sorted(config.orbit_heights_km.values().tolist(), reverse=True):
        path = altitude_path(folder, orbit_height_km)
        if path.exists():
            above = read_altitude(path)
            continue
        candidates = grid if above is None else candidates_left(config, grid, above.passing)
        search = gridsearch(config, orbit_height_km * 1e3, num_threads=num_threads, candidates=candidates)
        above = _altitude_result(search, made_with)
        if store_candidates:
            write_atomically(altitude_path(folder, orbit_height_km, ".h5"), search.candidates_to_hdf5)
        write_altitude(folder, above)
        write_overview(folder)
        _log_altitude(above)

    write_overview(folder)
    return read_sweep(folder)


def candidates_left(
    config: SynthesisConfig, grid: np.ndarray, passing_above: Sequence[PassingDesign]
) -> np.ndarray:
    """Return the part of the grid that can still pass, given the smallest designs that passed above.

    For a Walker Delta on circular two-body orbits, a gap at one height proves a gap at every lower one. The
    satellites pass through the same directions from the Earth's centre, whatever their height, and a
    satellite in a given direction stands lower for every user if it is nearer to the Earth. So the place and
    the arrangement of satellites that made the gap make it again. This takes a region that spans all
    longitudes, or time enough for the Earth to turn every longitude under every arrangement.

    What is left are the designs that passed above and the larger ones, which were not tried. The whole grid
    is left in the other cases:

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
    allows_no_gap = all(stage.allows_no_gap for stage in stages_of(config))
    if not passing_above:
        return grid[:0] if allows_no_gap else grid
    smallest_size = passing_above[0].num_sats
    is_larger = grid["num_sats"] > smallest_size
    if not allows_no_gap:
        return grid[is_larger | (grid["num_sats"] == smallest_size)]
    indices_above = [design.index for design in passing_above]
    return grid[is_larger | np.isin(grid["index"], indices_above)]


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


def _altitude_result(search: GridsearchResult, made_with: dict[str, Any]) -> AltitudeResult:
    """Collect what is stored of one search."""
    all_passing = search.passing
    smallest = all_passing[all_passing["num_sats"] == all_passing["num_sats"][:1]]
    passing = tuple(
        PassingDesign(**{name: design[name].item() for name in PassingDesign.__dataclass_fields__})
        for design in smallest
    )
    stages = tuple(
        StageCount(stage.name, *numbers)
        for stage, *numbers in zip(
            search.stages,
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
    )


def main(arguments: Sequence[str] | None = None) -> int:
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
    parser.add_argument(
        "--no-candidates",
        action="store_true",
        help="do not write the table that says why each candidate was rejected",
    )
    options = parser.parse_args(arguments)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    try:
        config = _load(options.config)
        if options.heights_km is not None:
            config = replace(config, orbit_heights_km=options.heights_km)
        folder = options.output or Path("runs") / config.run_name
        sweep(
            config,
            folder,
            num_threads=options.threads,
            resume=not options.no_resume,
            store_candidates=not options.no_candidates,
        )
    except (ValueError, OSError) as error:
        print(f"walkersim synthesize numerical: {error}", file=sys.stderr)
        return 1
    print(format_filter_table(filter_performance(folder)))
    print(f"Service requirement: {service_requirement(config.backhaul)}")
    if config.backhaul is not None:
        print(f"  {describe_backhaul(config.backhaul)}\n  {SAMPLED_EVIDENCE}")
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
    lines = ["Stage         Constellations  % of previous  Samples each  Mean time (s)"]
    rows = [
        ("Full grid", performance.full_grid_size, "-", "-"),
        ("Reduced grid", performance.reduced_grid_size, "-", "-"),
    ]
    for stage in performance.stages:
        samples = f"{stage.mean_num_samples:,.0f}" if stage.num_entered else "-"
        mean_time = f"{stage.mean_evaluation_time_s:.2g}" if stage.num_entered else "-"
        rows.append((stage.name, stage.num_entered, samples, mean_time))
    previous = None
    for name, count, samples, mean_time in rows:
        share = f"{100 * count / previous:.2f}" if previous else "-"
        lines.append(f"{name:12}  {count:14,}  {share:>13}  {samples:>12}  {mean_time:>13}")
        previous = count
    lines.append(
        f"{performance.num_altitudes} orbit heights, {performance.wall_time_s / 3600:.2f} h, "
        f"{performance.num_valid_designs} valid designs"
    )
    return "\n".join(lines)


def _log_altitude(altitude: AltitudeResult) -> None:
    size = "no design" if altitude.selected is None else f"{altitude.selected.num_sats} satellites"
    logger.info(
        "%g km: %s, %d passing, %.1f s",
        altitude.orbit_height_km,
        size,
        len(altitude.passing),
        altitude.wall_time_s,
    )
