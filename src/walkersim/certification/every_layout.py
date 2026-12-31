"""The smallest Walker Delta or Star, with no steps between angles and any number of planes.

    walkersim certify every-layout regional_delta --output runs/every_delta.csv
    walkersim certify every-layout regional_delta --within-ranges --output runs/no_steps.csv
    walkersim certify every-layout star --star near-polar --output runs/every_star.csv

A grid search answers for its grid. A smaller Delta could have more planes than the grid allows, or an
inclination between two of its steps. A smaller Star could have its planes at another distance than the
street-of-coverage formula gives, or shifted by something else than half a satellite spacing. This search
leaves none of these out, for the region, the minimum elevation and the orbit heights of a configuration.
`--within-ranges` keeps to the configuration's ranges of planes, satellites per plane and inclinations, and
only fills in what lies between the steps. `--star` says which angles of a Star are open (`layouts.py`).

**All angles at once.** For each layout of planes, satellites per plane and phasing, `best_angles.py` proves
that every choice of the open angles leaves a gap, or finds the choice with the largest margin.

**Orbit heights** are taken from the greatest downwards. A layout with a gap at every choice of angles has one
at every lower height too (`candidates_left` in `walkersim/synthesis/sweep.py`), so it is searched once. This
holds for the Star as well, because its angles are open instead of designed for each height.
"""

import logging
import math
import time
from collections import deque
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from walkersim.angle_text import full_angle
from walkersim.certification.best_angles import LayoutResult, best_design
from walkersim.certification.exact_search import design_columns, read_rows, write_rows
from walkersim.certification.layouts import STAR_FAMILIES, Layout, StarLayout, layouts_of_size
from walkersim.config.synthesis import SynthesisConfig
from walkersim.exact_coverage.exact_check import EARTH_AXIS_FRAME, ZoneRequirement
from walkersim.synthesis.candidates import zone_of

logger = logging.getLogger(__name__)

SIZES_AT_ONCE = 3
"""How many sizes are searched at the same time; affects only the speed."""
LayoutsOfSize = Callable[[int], list[Layout]]
"""All layouts to search that have a given number of satellites."""


def search_every_layout(
    config: SynthesisConfig,
    path: Path,
    num_processes: int,
    within_ranges: bool = False,
    star: str = "half-stagger",
) -> None:
    """Find the smallest constellation at every orbit height of a configuration.

    `within_ranges` keeps to the configuration's ranges of planes, satellites per plane and, for a Delta,
    inclinations. `star` is a name in `STAR_FAMILIES` and says which angles of a Star are open.

    Writes one row per orbit height to `path`, and every layout of the smallest size that covers to
    `<name>_layouts.csv`. A search that was stopped continues after the last orbit height in the files, which
    must have been made with the same arguments.
    """
    zone = zone_of(config)
    if config.verification != "exact" or zone.earth_frame != EARTH_AXIS_FRAME:
        raise ValueError('this search is for a configuration with verification = "exact"')
    largest_size = config.num_planes_range[1] * config.sats_per_plane_range[1] if within_ranges else math.inf
    layouts = partial(
        layouts_of_size,
        family=STAR_FAMILIES[star] if config.kind == "star" else None,
        within=config if within_ranges else None,
    )
    layouts_path = path.with_name(f"{path.stem}_layouts.csv")
    rows, layout_rows = read_rows(path), read_rows(layouts_path)
    finished_km = {float(row["orbit_height_km"]) for row in rows}
    # The layouts are written first, so a search that was stopped may have left some without their height.
    layout_rows = [row for row in layout_rows if float(row["orbit_height_km"]) in finished_km]
    num_sats, left = 1, layouts(1)
    if rows:
        num_sats, lowest_km = int(rows[-1]["smallest_num_sats"]), rows[-1]["orbit_height_km"]
        covered = [row for row in layout_rows if row["orbit_height_km"] == lowest_km]
        left = [one for one in layouts(num_sats) if any(_covered_in(row, one) for row in covered)]

    with ProcessPoolExecutor(num_processes) as processes:
        for height_km in sorted(set(config.orbit_height_values_km()) - finished_km, reverse=True):
            row, covering_rows, left = _search_height(
                zone, height_km, num_sats, left, layouts, largest_size, processes
            )
            num_sats = row["smallest_num_sats"]
            rows.append(row)
            layout_rows += covering_rows
            write_rows(layouts_path, layout_rows)
            write_rows(path, rows)
            logger.info("%s km: %s satellites in %s s", row["orbit_height_km"], num_sats, row["wall_time_s"])


def _search_height(
    zone: ZoneRequirement,
    height_km: float,
    num_sats: int,
    left: list[Layout],
    layouts: LayoutsOfSize,
    largest_size: float,
    processes: ProcessPoolExecutor,
) -> tuple[dict, list[dict], list[Layout]]:
    """Search one orbit height. `left` are the layouts of `num_sats` satellites that covered further up; all
    smaller ones are known to have gaps.

    Returns the row of this orbit height, one row per covering layout, the largest margin first, and the
    covering layouts.
    """
    begin_s = time.perf_counter()
    search = partial(best_design, zone, height_km * 1e3)
    num_searched = num_checks = 0
    sizes = _sizes_in_order(search, num_sats, left, layouts, largest_size, processes)
    for size, searched, results in sizes:
        num_searched += len(results)
        num_checks += sum(result.num_checks for result in results)
        covering = [pair for pair in zip(searched, results, strict=True) if pair[1].best is not None]
        if covering:
            num_sats = size
            sizes.close()  # cancels the larger sizes
            break
    else:
        raise ValueError(f"no constellation within the ranges covers at {height_km:g} km")

    covering.sort(key=lambda pair: -pair[1].margin_deg)
    covering_rows = [_columns(layout, result) for layout, result in covering]
    best = covering_rows[0].copy()
    del best["num_sats"]  # it is `smallest_num_sats`
    row = {
        "orbit_height_km": best.pop("orbit_height_km"),
        "smallest_num_sats": num_sats,
        "num_covering_layouts": len(covering),
        **{f"best_{name}": best[name] for name in best},
        "num_smaller_layouts": sum(len(layouts(size)) for size in range(1, num_sats)),
        "num_layouts_searched_here": num_searched,
        "num_checks_here": num_checks,
        "wall_time_s": f"{time.perf_counter() - begin_s:.0f}",
    }
    return row, covering_rows, [layout for layout, _ in covering]


def _sizes_in_order(
    search: Callable[[Layout], LayoutResult],
    num_sats: int,
    left: list[Layout],
    layouts: LayoutsOfSize,
    largest_size: float,
    processes: ProcessPoolExecutor,
) -> Iterator[tuple[int, list[Layout], list[LayoutResult]]]:
    """Give a size, its layouts and what is proven of each, from `num_sats` satellites upwards.

    If the layouts `left` of the first size do not end the search, the next sizes are started together,
    because the few layouts of one size do not keep all processes busy.
    """
    results = [processes.submit(search, layout) for layout in left]
    waiting = deque([(num_sats, left, results)])
    try:
        while waiting:
            size, searched, results = waiting.popleft()
            yield size, searched, [result.result() for result in results]
            while len(waiting) < SIZES_AT_ONCE and num_sats < largest_size:
                num_sats += 1
                following = layouts(num_sats)
                waiting.append((num_sats, following, [processes.submit(search, one) for one in following]))
    finally:
        for _, _, results in waiting:
            for result in results:
                result.cancel()


def _columns(layout: Layout, result: LayoutResult) -> dict:
    return {
        **design_columns(result.best),
        **{name: full_angle(getattr(result.best, name)) for name in layout.open_columns},
        "margin_deg": f"{result.margin_deg:.4f}",
    }


def _covered_in(row: dict, layout: Layout) -> bool:
    """Return whether a row of the file of covering layouts is about this layout of the same size."""
    if int(row["num_planes"]) != layout.num_planes:
        return False
    return isinstance(layout, StarLayout) or float(row["phasing"]) == layout.phasing
