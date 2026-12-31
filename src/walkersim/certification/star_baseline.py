"""Which Walker Star is the right yardstick for a Walker Delta? The numbers behind docs/baseline.md.

    walkersim certify baseline --output data/baseline/walker_star.csv

For the paper's region at every orbit height of its sweep, two questions are answered by the exact check of
`walkersim.exact_coverage`, which looks at every place and every time:

- Does the design of each plane-spacing rule cover, and with what margin?
- What is the smallest half-stagger Star? That is a polar Star whose co-rotating planes are equally far apart,
  at any distance, with neighbours shifted by half a satellite spacing. These come from the search over every
  plane spacing, `walkersim certify every-layout star` (every_layout.py).

Margins are central angles in degrees. A negative one is the radius of the largest hole in the coverage.
"""

import math
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import partial
from pathlib import Path

import numpy as np

from walkersim._core import CircularOrbit
from walkersim.certification.exact_search import read_rows, write_rows
from walkersim.config import load_preset
from walkersim.exact_coverage.exact_check import ZoneRequirement
from walkersim.exact_coverage.margin import MarginGeometry
from walkersim.exact_coverage.worst_point import Pattern, find_worst_point
from walkersim.geometry.plane_spacing import PLANE_SPACING_RULES
from walkersim.synthesis.analytical import design_walker_star

EXACT_DELTAS = Path("data/certificate/exact_delta_earth_axis.csv")
"""The smallest covering Deltas, from `walkersim certify search`; the path is within the repository."""

EVERY_DELTA = Path("data/reviewer_experiments/elevation_limits/every_delta_20deg.csv")
"""The smallest covering Deltas of any number of planes and any inclination."""
SMALLEST_STARS = Path("data/reviewer_experiments/elevation_limits/smallest_star_20deg.csv")
"""The smallest half-stagger Stars, from `walkersim certify every-layout star`."""


def lowest_margin_deg(orbits: Sequence[CircularOrbit], sats_per_plane: int, zone: ZoneRequirement) -> float:
    """Return the lowest coverage margin over the zone and over all time, to within 0.001 degrees."""
    pattern = Pattern(orbits, zone.inertial_to_earth)
    south, north = np.radians(zone.latitude_range_deg).tolist()
    worst = find_worst_point(
        pattern,
        MarginGeometry(pattern.orbit_radius_m, zone.min_elevation_deg, zone.latitude_range_deg),
        latitude_range=(south, north),
        longitude_range=(0, 2 * math.pi),
        phase_range=(0, 2 * math.pi / sats_per_plane),
    )
    return math.degrees(worst.margin)


def formula_columns(zone: ZoneRequirement, orbit_height_km: float) -> dict[str, object]:
    """Return the design of each plane-spacing rule at one orbit height, by column."""
    orbit_height_m = orbit_height_km * 1000
    tilted = replace(zone, earth_frame="iau_2006")
    row: dict[str, object] = {"orbit_height_km": f"{orbit_height_km:g}"}
    for rule in PLANE_SPACING_RULES:
        design = design_walker_star(
            orbit_height_m, zone.latitude_range_deg[0], zone.min_elevation_deg, plane_spacing=rule
        )
        orbits = design.orbits()
        row[f"{rule}_num_sats"] = design.num_sats
        row[f"{rule}_num_planes"] = design.num_planes
        row[f"{rule}_margin_deg"] = f"{lowest_margin_deg(orbits, design.sats_per_plane, zone):.4f}"
        margin_tilted_deg = lowest_margin_deg(orbits, design.sats_per_plane, tilted)
        row[f"{rule}_margin_axis_of_2000_deg"] = f"{margin_tilted_deg:.4f}"

    return row


def smallest_star_columns(orbit_height_km: float) -> dict[str, object]:
    """Return the smallest half-stagger Star at one orbit height, by column."""
    rows = {float(row["orbit_height_km"]): row for row in read_rows(SMALLEST_STARS)}
    star = rows[orbit_height_km]
    return {
        "smallest_num_sats": int(star["smallest_num_sats"]),
        "smallest_num_planes": star["best_num_planes"],
        "smallest_node_spacing_deg": star["best_plane_spacing_deg"],
        "smallest_margin_deg": star["best_margin_deg"],
    }


def write_baseline(path: Path, num_processes: int) -> None:
    """Write the table of all orbit heights as CSV, and print what the Deltas save."""
    search = load_preset("regional_delta")
    zone = ZoneRequirement(search.latitude_range_deg, search.min_elevation_deg, "equator_of_date")
    with ProcessPoolExecutor(num_processes) as processes:
        heights_km = search.orbit_height_values_km()
        rows = list(processes.map(partial(formula_columns, zone), heights_km))
    rows = [
        {**row, **smallest_star_columns(height_km)} for row, height_km in zip(rows, heights_km, strict=True)
    ]
    write_rows(path, rows)
    print(f"Wrote {path}")
    print_savings(rows, "Deltas of the paper's grid", EXACT_DELTAS)
    print_savings(rows, "Deltas of any number of planes and any inclination", EVERY_DELTA)


def print_savings(rows: Sequence[dict[str, object]], delta_family: str, delta_file: Path) -> None:
    """Print how many satellites a family of covering Walker Deltas saves against each kind of Star."""
    num_sats = {float(row["orbit_height_km"]): int(row["smallest_num_sats"]) for row in read_rows(delta_file)}
    print(f"{delta_family}: satellites saved in percent of the Star's")
    for star in (*PLANE_SPACING_RULES, "smallest"):
        saved_pct = []
        for row in rows:
            delta = num_sats[float(row["orbit_height_km"])]
            saved_pct.append(100 * (1 - delta / row[f"{star}_num_sats"]))
        num_without_saving = sum(saved <= 0 for saved in saved_pct)
        print(
            f"  {star:20}  {min(saved_pct):5.1f} to {max(saved_pct):4.1f}, mean {np.mean(saved_pct):3.1f}, "
            f"none at {num_without_saving} of {len(rows)} heights"
        )
