"""The smallest design of the whole grid at every orbit height, decided exactly for every candidate.

This is the grid search again with the exact check instead of sampled simulations. It rests on nothing the
sampled search found. At each orbit height, from the greatest downwards:

- Candidates are checked by number of satellites, smallest first, until a size has a design that covers.
- A Walker Delta that has a gap at one height has one at every lower height, so it is not checked again
  there. Seen from a point on the ground, a satellite that comes down along the line from the Earth's centre
  only sinks towards the horizon; and a delta has the same directions at the same phases whatever its
  height. A Walker Star does not: its seam depends on the height. All its candidates are checked at every
  height.
- Every gap is looked up in the kernel of the grid search too, at the place and time found.

The files are one row per orbit height, `<name>.csv`, and one row per covering design, `<name>_designs.csv`.
"""

import csv
import logging
import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from functools import partial
from pathlib import Path

import numpy as np

from walkersim.angle_text import full_angle
from walkersim.config.synthesis import SynthesisConfig
from walkersim.exact_coverage.exact_check import (
    Design,
    ZoneRequirement,
    check_exactly,
    find_gap,
    is_confirmed_by_simulation,
)
from walkersim.synthesis.candidates import candidate_grid, tiers

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class HeightSummary:
    """What the exact search found at one orbit height."""

    orbit_height_km: float
    smallest_num_sats: int
    num_covering: int
    """Designs of that size that cover, with the Earth's axis of the start time."""
    num_covering_for_a_year: int
    num_with_gap: int
    """Candidates of that size that have a gap."""
    num_smaller: int
    """Candidates with fewer satellites; each has a gap here or, for a delta, at a greater height."""
    num_smaller_checked_here: int
    num_gaps_confirmed: int
    """Gaps found here, of all sizes, that the simulation kernel also finds."""


def search_exactly(config: SynthesisConfig, earth_frame: str, name: Path, num_processes: int) -> None:
    """Search all orbit heights of a configuration and write the two files."""
    if config.backhaul is not None or config.propagator != "kepler":
        raise ValueError("the exact check holds for two-body orbits and users only, without a backhaul")
    zone = ZoneRequirement(
        config.latitude_range_deg, config.min_elevation_deg, earth_frame, config.start_time_utc
    )
    zone.axis_motion_deg  # noqa: B018  computed once here, then sent along to the processes
    grid = candidate_grid(config)
    all_tiers = tiers(grid)
    first_tier = 0
    summaries: list[HeightSummary] = []
    covering_rows: list[dict] = []
    with ProcessPoolExecutor(num_processes) as processes:
        for height_km in sorted(config.orbit_height_values_km(), reverse=True):
            tier, summary, covering = _search_height(
                config.kind, zone, height_km, grid, all_tiers, first_tier, processes
            )
            if config.kind == "delta":
                first_tier = tier
            summaries.append(summary)
            covering_rows += covering
            logger.info(
                "%g km: %d satellites, %d covering", height_km, summary.smallest_num_sats, len(covering)
            )
            write_rows(name.with_suffix(".csv"), [asdict(s) for s in summaries])
            write_rows(name.with_name(name.stem + "_designs.csv"), covering_rows)


def _search_height(
    kind: str,
    zone: ZoneRequirement,
    height_km: float,
    grid: np.ndarray,
    all_tiers: list[slice],
    first_tier: int,
    processes: ProcessPoolExecutor,
) -> tuple[int, HeightSummary, list[dict]]:
    """Check tier after tier. Return the number of the first tier with a covering design, and the rows."""
    num_confirmed = num_gaps = num_with_gap = 0
    for number in range(first_tier, len(all_tiers)):
        candidates = grid[all_tiers[number]]
        designs = [design_of(kind, height_km, candidate) for candidate in candidates]
        outcomes = list(processes.map(partial(_gap_outcome, zone), designs, chunksize=16))
        num_with_gap = sum(outcome != "covers" for outcome in outcomes)
        num_gaps += num_with_gap
        num_confirmed += outcomes.count("gap confirmed")
        covering = [d for d, outcome in zip(designs, outcomes, strict=True) if outcome == "covers"]
        if covering:
            break
    else:
        raise ValueError(f"no candidate covers the zone at {height_km} km")

    verdicts = list(processes.map(partial(check_exactly, zone=zone), covering))
    num_sats = covering[0].num_planes * covering[0].sats_per_plane
    summary = HeightSummary(
        orbit_height_km=height_km,
        smallest_num_sats=num_sats,
        num_covering=len(covering),
        num_covering_for_a_year=sum(verdict.is_covered_for_a_year for verdict in verdicts),
        num_with_gap=num_with_gap,
        num_smaller=all_tiers[number].start,
        num_smaller_checked_here=num_gaps - num_with_gap,
        num_gaps_confirmed=num_confirmed,
    )
    rows = [
        {**design_columns(design), "lowest_margin_deg": f"{verdict.lowest_margin_deg:.4f}"}
        for design, verdict in zip(covering, verdicts, strict=True)
    ]
    return number, summary, rows


def _gap_outcome(zone: ZoneRequirement, design: Design) -> str:
    """Return `covers`, `gap confirmed`, or `gap` if the kernel does not see the gap."""
    verdict = find_gap(design, zone)
    if verdict.is_covered:
        return "covers"
    if verdict.is_undecided:
        raise ArithmeticError(f"{design} is undecided, so the smallest design is not known")
    if is_confirmed_by_simulation(design, zone, verdict):
        return "gap confirmed"
    # The first gap met can be too shallow for two programs to agree on; the deepest place decides.
    deepest = check_exactly(design, zone)
    return "gap confirmed" if is_confirmed_by_simulation(design, zone, deepest) else "gap"


def design_of(kind: str, orbit_height_km: float, candidate: np.void) -> Design:
    """Return one element of `candidate_grid` as a design at an orbit height."""
    return Design(
        kind=kind,
        orbit_height_m=orbit_height_km * 1e3,
        inclination_deg=float(candidate["inclination_deg"]),
        num_planes=int(candidate["num_planes"]),
        sats_per_plane=int(candidate["sats_per_plane"]),
        phasing=float(candidate["phasing"]),
    )


def design_columns(design: Design) -> dict:
    """Return the columns that name a design in every file of `data/certificate`.

    Numbers have all the digits they need to be read back unchanged: a design at the edge of coverage may
    cover, but not with six decimals.
    """
    return {
        "orbit_height_km": f"{design.orbit_height_m / 1e3:g}",
        "num_sats": design.num_planes * design.sats_per_plane,
        "num_planes": design.num_planes,
        "sats_per_plane": design.sats_per_plane,
        "phasing": full_angle(design.phasing),
        "inclination_deg": full_angle(design.inclination_deg),
    }


def write_rows(path: Path, rows: list[dict]) -> None:
    """Write dictionaries with equal keys as CSV, whole or not at all."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial_path = path.with_suffix(".partial")
    with open(partial_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    os.replace(partial_path, path)


def read_rows(path: Path) -> list[dict[str, str]]:
    """Return the rows that `write_rows` wrote, or none if there is no such file."""
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))
