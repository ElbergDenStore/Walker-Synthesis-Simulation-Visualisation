"""Which Walker Star is the right yardstick for a Walker Delta? The numbers behind docs/baseline.md.

    walkersim certify baseline --output runs/walker_star.csv

For the paper's region at every orbit height of its sweep, two questions are answered by the exact check of
`walkersim.exact_coverage`, which looks at every place and every time:

- Does the design of each plane-spacing rule cover, and with what margin?
- What is the smallest Star of each family: half-stagger, polar with any shift between planes, near-polar with
  any shift? These come from the search over all angles, `walkersim certify every-layout star --star FAMILY`
  (every_layout.py), whose results are stored.

Margins are central angles in degrees. A negative one is the radius of the largest hole in the coverage.
"""

from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import partial
from pathlib import Path

import numpy as np

from walkersim.certification.exact_search import read_rows, write_rows
from walkersim.config import load_preset
from walkersim.exact_coverage.exact_check import (
    EARTH_AXIS_FRAME,
    PAPER_FRAME,
    ZoneRequirement,
    check_exactly,
)
from walkersim.geometry.plane_spacing import PLANE_SPACING_RULES
from walkersim.synthesis.analytical import design_walker_star
from walkersim.synthesis.smallest.layouts import star_to_check

LIMITS = Path("data/reviewer_experiments/elevation_limits")
"""The paths of the stored results are within the repository."""
STORED_STARS = {
    "half_stagger": LIMITS / "smallest_star_20deg.csv",
    "polar": LIMITS / "smallest_polar_star_20deg.csv",
    "near_polar": LIMITS / "smallest_near_polar_star_20deg.csv",
}
"""The smallest Stars of each family in `STAR_FAMILIES` (layouts.py)."""
STORED_DELTAS = {
    "Deltas of the paper's grid": Path("data/certificate/exact_delta_earth_axis.csv"),
    "Deltas of any number of planes and any inclination": LIMITS / "every_delta_20deg.csv",
}
"""The smallest covering Deltas, from `walkersim certify search` and `certify every-layout`."""


def read_stored(path: Path) -> dict[float, dict[str, str]]:
    """Return the rows of a stored search by orbit height in km."""
    rows = read_rows(path)
    if not rows:
        raise FileNotFoundError(f"{path} is missing. Run this command from the root of the repository")
    return {float(row["orbit_height_km"]): row for row in rows}


def formula_columns(zone: ZoneRequirement, orbit_height_km: float) -> dict[str, object]:
    """Return the design of each plane-spacing rule at one orbit height, by column."""
    orbit_height_m = orbit_height_km * 1000
    tilted = replace(zone, earth_frame=PAPER_FRAME)
    row: dict[str, object] = {"orbit_height_km": f"{orbit_height_km:g}"}
    for rule in PLANE_SPACING_RULES:
        design = design_walker_star(
            orbit_height_m, zone.latitude_range_deg[0], zone.min_elevation_deg, plane_spacing=rule
        )
        star = star_to_check(design)
        row[f"{rule}_num_sats"] = design.num_sats
        row[f"{rule}_num_planes"] = design.num_planes
        row[f"{rule}_margin_deg"] = f"{check_exactly(star, zone).lowest_margin_deg:.4f}"
        row[f"{rule}_margin_axis_of_2000_deg"] = f"{check_exactly(star, tilted).lowest_margin_deg:.4f}"
    return row


def star_columns(family: str, star: dict[str, str]) -> dict[str, object]:
    """Return a row of the search for the smallest Star of a family, by column of the table."""
    return {
        f"{family}_num_sats": int(star["smallest_num_sats"]),
        f"{family}_num_planes": star["best_num_planes"],
        f"{family}_node_spacing_deg": star["best_plane_spacing_deg"],
        f"{family}_shift": f"{float(star['best_phasing']) / int(star['best_num_planes']):.4f}",
        f"{family}_inclination_deg": star["best_inclination_deg"],
        f"{family}_margin_deg": star["best_margin_deg"],
    }


def write_baseline(path: Path, num_processes: int) -> None:
    """Write the table of all orbit heights as CSV, and print what the Deltas save."""
    stars = {family: read_stored(stored) for family, stored in STORED_STARS.items()}
    deltas = {family: read_stored(stored) for family, stored in STORED_DELTAS.items()}
    search = load_preset("regional_delta")
    zone = ZoneRequirement(search.latitude_range_deg, search.min_elevation_deg, EARTH_AXIS_FRAME)
    heights_km = search.orbit_height_values_km()
    with ProcessPoolExecutor(num_processes) as processes:
        rows = list(processes.map(partial(formula_columns, zone), heights_km))
    for row, height_km in zip(rows, heights_km, strict=True):
        for family, stored in stars.items():
            row.update(star_columns(family, stored[height_km]))
    write_rows(path, rows)
    print(f"Wrote {path}")
    for family, stored in deltas.items():
        print_savings(rows, family, {km: int(row["smallest_num_sats"]) for km, row in stored.items()})


def print_savings(rows: Sequence[dict[str, object]], delta_family: str, num_sats: dict[float, int]) -> None:
    """Print how many satellites a family of covering Walker Deltas saves against each kind of Star."""
    print(f"{delta_family}: satellites saved in percent of the Star's")
    for star in (*PLANE_SPACING_RULES, *STORED_STARS):
        saved_pct = [
            100 * (1 - num_sats[float(row["orbit_height_km"])] / row[f"{star}_num_sats"]) for row in rows
        ]
        num_without_saving = sum(saved <= 0 for saved in saved_pct)
        print(
            f"  {star:20}  {min(saved_pct):5.1f} to {max(saved_pct):4.1f}, mean {np.mean(saved_pct):3.1f}, "
            f"none at {num_without_saving} of {len(rows)} heights"
        )
