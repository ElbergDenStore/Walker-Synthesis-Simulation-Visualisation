"""Every layout of the smallest size, each at its best angles.

    walkersim certify every-layout regional_delta --output runs/every_delta.csv
    walkersim certify every-layout regional_delta --within-ranges --output runs/no_steps.csv
    walkersim certify every-layout star --star near-polar --output runs/every_star.csv

`walkersim synthesize numerical` ends at the first design of the smallest size, the one with the fewest
planes. This experiment uses the same search (`walkersim/synthesis/smallest/search.py`) and then goes through
all layouts of that size. Of each it finds the angles with the largest margin, and proves that no others have
a larger one, to within the tolerance of the layout. It takes the region, the minimum elevation and the orbit
heights from the configuration of a grid search. `--within-ranges` keeps to that configuration's ranges of
planes, satellites per plane and inclinations, and only fills in what lies between the steps. `--star` says
which angles of a Star are open (`layouts.py`).
"""

import logging
import time
from dataclasses import replace
from functools import partial
from pathlib import Path

from walkersim.angle_text import full_angle
from walkersim.certification.exact_search import design_columns, read_rows, write_rows
from walkersim.config.synthesis import SynthesisConfig
from walkersim.exact_coverage.exact_check import EARTH_AXIS_FRAME, ZoneRequirement
from walkersim.synthesis.candidates import zone_of
from walkersim.synthesis.parallel import MapInOrder, parallel_map
from walkersim.synthesis.smallest.best_angles import LayoutResult, best_design
from walkersim.synthesis.smallest.layouts import (
    STAR_FAMILIES,
    DeltaFamily,
    Family,
    Layout,
    StarLayout,
    layouts_of_size,
)
from walkersim.synthesis.smallest.search import FamilySearch

logger = logging.getLogger(__name__)

LAYOUTS_PER_PROCESS = 8
"""How many layouts are handed out at a time; affects only the speed."""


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
    family = _family(config, within_ranges, star)
    layouts_path = path.with_name(f"{path.stem}_layouts.csv")
    rows, layout_rows = read_rows(path), read_rows(layouts_path)
    finished_km = {float(row["orbit_height_km"]) for row in rows}
    # The layouts are written first, so a search that was stopped may have left some without their height.
    layout_rows = [row for row in layout_rows if float(row["orbit_height_km"]) in finished_km]

    with parallel_map(num_processes) as map_in_order:
        search = FamilySearch(zone, family, map_in_order, LAYOUTS_PER_PROCESS * num_processes)
        if rows:
            _continue_after(search, family, rows[-1], layout_rows)
        for height_km in sorted(set(config.orbit_height_values_km()) - finished_km, reverse=True):
            row, covering_rows = _search_height(search, zone, family, height_km, map_in_order)
            rows.append(row)
            layout_rows += covering_rows
            write_rows(layouts_path, layout_rows)
            write_rows(path, rows)
            num_sats, time_s = row["smallest_num_sats"], row["wall_time_s"]
            logger.info("%s km: %s satellites in %s s", row["orbit_height_km"], num_sats, time_s)


def _family(config: SynthesisConfig, within_ranges: bool, star: str) -> Family:
    """Return the constellations to search: all of a kind, or those in the configuration's ranges."""
    family = STAR_FAMILIES[star] if config.kind == "star" else DeltaFamily()
    if not within_ranges:
        return family
    family = replace(
        family,
        num_planes_range=config.num_planes_range,
        sats_per_plane_range=config.sats_per_plane_range,
    )
    if config.kind == "star":
        return family
    return replace(family, inclination_range_deg=(config.inclination_deg.first, config.inclination_deg.last))


def _continue_after(search: FamilySearch, family: Family, last: dict, layout_rows: list[dict]) -> None:
    """Tell a new search what the last orbit height in the files has settled for lower ones."""
    size = search.smallest_above = int(last["smallest_num_sats"])
    covered = [row for row in layout_rows if row["orbit_height_km"] == last["orbit_height_km"]]
    search.layouts_with_gaps = {
        layout for layout in layouts_of_size(size, family) if not any(_is_of(row, layout) for row in covered)
    }


def _is_of(row: dict, layout: Layout) -> bool:
    """Return whether a row of the file of covering layouts is about this layout of the same size."""
    if int(row["num_planes"]) != layout.num_planes:
        return False
    return isinstance(layout, StarLayout) or float(row["phasing"]) == layout.phasing


def _search_height(
    search: FamilySearch,
    zone: ZoneRequirement,
    family: Family,
    height_km: float,
    map_in_order: MapInOrder,
) -> tuple[dict, list[dict]]:
    """Return the row of one orbit height, and one row per covering layout, the largest margin first."""
    begin_s = time.perf_counter()
    smallest = next(search.designs_at(height_km * 1e3), None)
    if search.undecided:
        raise ArithmeticError(
            f"{search.undecided[0]} is undecided, so the smallest constellation is not known"
        )
    if smallest is None:
        raise ValueError(f"no constellation within the ranges covers at {height_km:g} km")
    size = smallest.num_sats
    left = [one for one in layouts_of_size(size, family) if one not in search.layouts_with_gaps]
    results = map_in_order(partial(best_design, zone, height_km * 1e3), left)
    pairs = list(zip(left, results, strict=True))
    search.layouts_with_gaps |= {layout for layout, result in pairs if result.best is None}
    covering = [pair for pair in pairs if pair[1].best is not None]
    covering.sort(key=lambda pair: -pair[1].margin_deg)

    covering_rows = [_columns(layout, result) for layout, result in covering]
    best = covering_rows[0].copy()
    del best["num_sats"]  # it is `smallest_num_sats`
    row = {
        "orbit_height_km": best.pop("orbit_height_km"),
        "smallest_num_sats": size,
        "num_covering_layouts": len(covering),
        **{f"best_{name}": best[name] for name in best},
        "num_smaller_layouts": sum(len(layouts_of_size(smaller, family)) for smaller in range(1, size)),
        "num_layouts_searched_here": search.num_layouts + len(left),
        "num_checks_here": search.num_checks + sum(result.num_checks for result in results),
        "wall_time_s": f"{time.perf_counter() - begin_s:.0f}",
    }
    return row, covering_rows


def _columns(layout: Layout, result: LayoutResult) -> dict:
    return {
        **design_columns(result.best),
        **{name: full_angle(getattr(result.best, name)) for name in layout.open_columns},
        "margin_deg": f"{result.margin_deg:.4f}",
    }
