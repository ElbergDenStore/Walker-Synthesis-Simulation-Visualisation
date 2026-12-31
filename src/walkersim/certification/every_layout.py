"""The smallest Walker Delta, or half-stagger Star: any number of planes and no steps between angles.

    walkersim certify every-layout regional_delta --output runs/every_delta.csv
    walkersim certify every-layout regional_delta --within-ranges --output runs/no_steps.csv
    walkersim certify every-layout star --output runs/every_star.csv

A grid search answers for its grid. A smaller Delta could have more planes than the grid allows, or an
inclination between two of its steps. A smaller Star could have its planes at another distance than the
street-of-coverage formula gives. This search leaves none of these out, for the region, the minimum elevation
and the orbit heights of a configuration. `--within-ranges` keeps to the configuration's ranges of planes,
satellites per plane and inclinations, and only fills in what lies between the steps.

**All angles at once.** A layout (`layouts.py`) leaves one angle open: the inclination of a Delta, the plane
spacing of a polar Star. Let m be the lowest margin at one value of this angle, at some place and phase. If
the angle changes by d, no satellite moves by more than c d, with c = 1 for a Delta. So at that place and
phase the margin stays below m + k c d, where k is the rate proven in `walkersim/exact_coverage/margin.py`
(1.01 to 1.04). If m is negative, every angle nearer than -m / (k c) has a gap too. The search checks the
middle of a range of angles, removes what that settles, and goes on with what is left. In the same way it
finds the largest margin that any angle gives.

**Orbit heights** are taken from the greatest downwards. A layout with a gap at every angle has one at every
lower height too (`candidates_left` in `walkersim/synthesis/sweep.py`), so it is searched once. This holds for
the Star as well, because its plane spacing is open instead of designed for each height.
"""

import logging
import math
import time
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from walkersim.certification.exact_search import design_columns, read_rows, write_rows
from walkersim.certification.layouts import DeltaLayout, Layout, StarLayout, layouts_of_size
from walkersim.config.synthesis import SynthesisConfig
from walkersim.exact_coverage.exact_check import (
    Design,
    ExactVerdict,
    ZoneRequirement,
    check_exactly,
    find_gap,
    is_confirmed_by_simulation,
)
from walkersim.exact_coverage.margin import margin_geometry
from walkersim.synthesis.exact_evaluation import zone_of
from walkersim.synthesis.parallel import MapInOrder, parallel_map

logger = logging.getLogger(__name__)

SHALLOW_GAP_deg = 0.02
"""If the first gap met is shallower, the deepest one is looked for, because it settles a wider range."""
FINEST_TOLERANCE_deg = 1e-3
"""The largest margin of a layout is not looked for more exactly than this."""
NARROWEST_RANGE_deg = 1e-7
"""A layout whose best margin is 0 to within this is reported as undecided."""


@dataclass(frozen=True)
class LayoutResult:
    """What is proven of one layout over its open angle."""

    best: Design | None
    """The covering design with the largest margin, or None if every angle searched has a gap."""
    margin_deg: float | None
    num_checks: int
    """How many angles were checked to settle all others."""


def best_design(
    zone: ZoneRequirement,
    orbit_height_m: float,
    layout: Layout,
    range_deg: tuple[float, float] | None = None,
) -> LayoutResult:
    """Return the design with the largest margin, or the proof that every angle in the range has a gap.

    `range_deg` is by default the whole range of the layout's open angle.
    """
    ranges = [range_deg or layout.open_range_deg]
    orbit_radius_m = layout.at(orbit_height_m, ranges[0][1]).orbit_radius_m
    geometry = margin_geometry(orbit_radius_m, zone.min_elevation_deg, zone.latitude_range_deg)
    margin_per_degree = geometry.rate_per_orbit_angle * layout.largest_move

    best, margin_deg = None, None
    num_checks = 0
    while ranges:
        low_deg, high_deg = ranges.pop(0)
        middle_deg = (low_deg + high_deg) / 2
        design = layout.at(orbit_height_m, middle_deg)
        tolerance_deg = _margin_tolerance_deg(layout, margin_deg)
        verdict = _verdict(design, zone, tolerance_deg / 10)
        num_checks += 1
        if verdict.is_covered and (margin_deg is None or verdict.margin_lower_bound_deg > margin_deg):
            best, margin_deg = design, verdict.margin_lower_bound_deg

        # Only a margin above this would change the answer.
        to_beat_deg = 0.0 if margin_deg is None else margin_deg + tolerance_deg
        reserve_deg = to_beat_deg - verdict.lowest_margin_deg
        if verdict.is_covered:
            # A check that stops early knows the margin less exactly than asked.
            reserve_deg = max(reserve_deg, tolerance_deg)
        settled_deg = reserve_deg / margin_per_degree
        if settled_deg < NARROWEST_RANGE_deg:
            raise ArithmeticError(f"{design} is undecided, so the smallest design is not known")
        ranges += [
            (first_deg, last_deg)
            for first_deg, last_deg in (
                (low_deg, middle_deg - settled_deg),
                (middle_deg + settled_deg, high_deg),
            )
            if first_deg < last_deg
        ]
    if best is not None:
        # The search knew the margin of the best design no more exactly than it needed.
        exact = check_exactly(best, zone, FINEST_TOLERANCE_deg / 10)
        margin_deg = max(margin_deg, exact.margin_lower_bound_deg)
    return LayoutResult(best, margin_deg, num_checks)


def _margin_tolerance_deg(layout: Layout, margin_deg: float | None) -> float:
    """Return how exactly the largest margin is wanted: a small one more exactly than a large one."""
    if margin_deg is None:
        return layout.margin_tolerance_deg
    return min(layout.margin_tolerance_deg, max(margin_deg / 3, FINEST_TOLERANCE_deg))


def _verdict(design: Design, zone: ZoneRequirement, tolerance_deg: float) -> ExactVerdict:
    """Return the margin of a design that covers, or a gap that the simulation confirms.

    The gap is a deep one if there is one, because it settles more angles.
    """
    verdict = find_gap(design, zone, tolerance_deg)
    if not verdict.is_covered and verdict.lowest_margin_deg > -SHALLOW_GAP_deg:
        verdict = check_exactly(design, zone, tolerance_deg)
    while -tolerance_deg < verdict.lowest_margin_deg and not verdict.is_covered and tolerance_deg > 1e-6:
        # The gap found may be much shallower than the deepest one, which lies within the tolerance.
        tolerance_deg /= 10
        verdict = check_exactly(design, zone, tolerance_deg)
    if not (verdict.is_covered or is_confirmed_by_simulation(design, zone, verdict)):
        raise ArithmeticError(f"{design} is undecided, so the smallest design is not known")
    return verdict


def search_every_layout(
    config: SynthesisConfig, path: Path, num_processes: int, within_ranges: bool = False
) -> None:
    """Find the smallest constellation at every orbit height of a configuration.

    `within_ranges` keeps to the configuration's ranges of planes, satellites per plane and, for a Delta,
    inclinations.

    Writes one row per orbit height to `path`, and every layout of the smallest size that covers to
    `<name>_layouts.csv`. A search that was stopped continues after the last orbit height in the files, which
    must have been made with the same configuration.
    """
    if config.verification != "exact":
        raise ValueError('this search is for a configuration with verification = "exact"')
    if config.kind == "star" and (config.inclination_deg.first, config.inclination_deg.last) != (90, 90):
        raise ValueError("this search is for polar Stars, with an inclination of 90 degrees")
    zone, within = zone_of(config), config if within_ranges else None
    layouts_path = path.with_name(f"{path.stem}_layouts.csv")
    rows, layout_rows = read_rows(path), read_rows(layouts_path)
    finished_km = {float(row["orbit_height_km"]) for row in rows}
    num_sats, left = 1, layouts_of_size(config.kind, 1, within)
    if rows:
        num_sats, lowest_km = int(rows[-1]["smallest_num_sats"]), rows[-1]["orbit_height_km"]
        left = [_layout_of(config.kind, row) for row in layout_rows if row["orbit_height_km"] == lowest_km]

    with parallel_map(num_processes) as map_in_order:
        for height_km in sorted(set(config.orbit_height_values_km()) - finished_km, reverse=True):
            row, covering = _search_height(config.kind, zone, height_km, num_sats, left, within, map_in_order)
            rows.append(row)
            layout_rows += covering
            write_rows(layouts_path, layout_rows)
            write_rows(path, rows)
            logger.info("%s km: %s satellites", row["orbit_height_km"], row["smallest_num_sats"])
            num_sats = row["smallest_num_sats"]
            left = [_layout_of(config.kind, one) for one in covering]


def _search_height(
    kind: str,
    zone: ZoneRequirement,
    height_km: float,
    num_sats: int,
    left: list[Layout],
    within: SynthesisConfig | None,
    map_in_order: MapInOrder,
) -> tuple[dict, list[dict]]:
    """Search one orbit height. `left` are the layouts of `num_sats` satellites that covered further up; all
    smaller ones are known to have gaps.

    Returns the row of this orbit height, and one row per covering layout, the largest margin first.
    """
    begin_s = time.perf_counter()
    largest_size = within.num_planes_range[1] * within.sats_per_plane_range[1] if within else math.inf
    inclinations_deg = (
        (within.inclination_deg.first, within.inclination_deg.last) if within and kind == "delta" else None
    )
    search = partial(best_design, zone, height_km * 1e3, range_deg=inclinations_deg)
    num_searched = num_checks = 0
    while True:
        results = map_in_order(search, left)
        num_searched += len(results)
        num_checks += sum(result.num_checks for result in results)
        covering = [(layout, one) for layout, one in zip(left, results, strict=True) if one.best is not None]
        if covering:
            break
        num_sats += 1
        if num_sats > largest_size:
            raise ValueError(f"no constellation within the ranges covers at {height_km:g} km")
        left = layouts_of_size(kind, num_sats, within)

    covering.sort(key=lambda pair: -pair[1].margin_deg)
    covering_rows = [_columns(layout, result) for layout, result in covering]
    best = covering_rows[0]
    row = {
        "orbit_height_km": best["orbit_height_km"],
        "smallest_num_sats": num_sats,
        "num_covering_layouts": len(covering),
        **{f"best_{name}": best[name] for name in list(best)[2:]},
        "num_smaller_layouts": sum(len(layouts_of_size(kind, size, within)) for size in range(1, num_sats)),
        "num_layouts_searched_here": num_searched,
        "num_checks_here": num_checks,
        "wall_time_s": f"{time.perf_counter() - begin_s:.0f}",
    }
    return row, covering_rows


def _columns(layout: Layout, result: LayoutResult) -> dict:
    return {
        **design_columns(result.best),
        layout.open_angle: f"{getattr(result.best, layout.open_angle):.6f}",
        "margin_deg": f"{result.margin_deg:.4f}",
    }


def _layout_of(kind: str, row: dict) -> Layout:
    num_planes, sats_per_plane = int(row["num_planes"]), int(row["sats_per_plane"])
    if kind == "star":
        return StarLayout(num_planes, sats_per_plane)
    return DeltaLayout(num_planes, sats_per_plane, int(row["phasing"]))
