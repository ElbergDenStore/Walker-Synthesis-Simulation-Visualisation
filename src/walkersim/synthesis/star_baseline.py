"""Which Walker Star is the right yardstick for a Walker Delta? The numbers behind docs/baseline.md.

    uv run python -m walkersim.synthesis.star_baseline data/baseline/walker_star.csv

For the paper's region at every orbit height of its sweep, two questions are answered by the exact check of
`walkersim.exact_coverage`, which looks at every place and every time:

- Does the design of each plane-spacing rule cover, and with what margin?
- What is the smallest polar Star that covers at all, however wide its seam (`smallest_polar_star`)?

Margins are central angles in degrees. A negative one is the radius of the largest hole in the coverage.
"""

import argparse
import csv
import math
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path

import numpy as np

from walkersim._core import CircularOrbit
from walkersim.config import load_preset
from walkersim.exact_coverage.exact_check import ZoneRequirement
from walkersim.exact_coverage.margin import MarginGeometry
from walkersim.exact_coverage.worst_point import Pattern, WorstPoint, find_worst_point
from walkersim.propagation import walker_star_orbits_with_seam
from walkersim.synthesis.analytical import MAX_SATS_PER_PLANE, design_walker_star
from walkersim.synthesis.plane_spacing import (
    PLANE_SPACING_RULES,
    footprint_circle,
    spherical_spacing,
    street_half_width,
)

EXACT_DELTAS = Path("data/certificate/exact_delta_earth_axis.csv")
"""The smallest covering Deltas, from `walkersim certify search`; the path is within the repository."""

SPACING_STEP_deg = 0.01
"""How far below the largest co-rotating spacing a candidate is placed, so that it has a margin there."""


@dataclass(frozen=True)
class PolarStar:
    """A polar Walker Star, given by the spacing between its co-rotating planes."""

    num_planes: int
    sats_per_plane: int
    node_spacing_deg: float

    def orbits(self, orbit_height_m: float) -> list[CircularOrbit]:
        """Return the orbit of every satellite."""
        seam_deg = 180 - (self.num_planes - 1) * self.node_spacing_deg
        ratio = seam_deg / self.node_spacing_deg
        return walker_star_orbits_with_seam(orbit_height_m, 90.0, self.num_planes, self.sats_per_plane, ratio)


def lowest_margin_deg(orbits: Sequence[CircularOrbit], sats_per_plane: int, zone: ZoneRequirement) -> float:
    """Return the lowest coverage margin over the zone and over all time, to within 0.001 degrees."""
    return math.degrees(_worst_point(orbits, sats_per_plane, zone, stop_at_gap=False).margin)


def is_covered(orbits: Sequence[CircularOrbit], sats_per_plane: int, zone: ZoneRequirement) -> bool:
    """Return whether every place of the zone is proven to have a satellite at all times."""
    return _worst_point(orbits, sats_per_plane, zone, stop_at_gap=True).lower_bound >= 0


def _worst_point(
    orbits: Sequence[CircularOrbit], sats_per_plane: int, zone: ZoneRequirement, stop_at_gap: bool
) -> WorstPoint:
    pattern = Pattern(orbits, zone.inertial_to_earth)
    south, north = np.radians(zone.latitude_range_deg).tolist()
    return find_worst_point(
        pattern,
        MarginGeometry(pattern.orbit_radius_m, zone.min_elevation_deg, zone.latitude_range_deg),
        latitude_range=(south, north),
        longitude_range=(0, 2 * math.pi),
        phase_range=(0, 2 * math.pi / sats_per_plane),
        stop_at_gap=stop_at_gap,
    )


def smallest_polar_star(orbit_height_m: float, zone: ZoneRequirement) -> PolarStar:
    """Return the polar Star with the fewest satellites that covers the zone, whatever its seam.

    The street of coverage asks for a seam that closes even where the satellites of both planes are at their
    worst at the same time. Satellites that pass each other do so at fixed latitudes, so this happens at
    a few latitudes only, mostly not at the lowest one, and the seam may be wider.

    The other planes have no such reserve: beyond `max_co_rotating` they leave a gap. Whatever is left
    belongs to the seam. Moving the two seam planes apart takes every satellite of one plane further from
    every place between the planes, so if a design has a gap at this narrowest seam, no spacing closes it.
    That makes one check per number of planes and satellites enough. Neighbouring planes are always staggered
    by half a satellite spacing. A design that covers only within `SPACING_STEP_deg` of one spacing is missed.
    """
    circle = footprint_circle(
        orbit_height_m, math.radians(zone.latitude_range_deg[0]), math.radians(zone.min_elevation_deg)
    )
    # At its widest, a plane reaches gamma to either side; a seam of twice that is always open.
    reach_deg = math.degrees(math.asin(min(1.0, math.sin(circle.radius) / math.cos(circle.latitude))))
    candidates = []
    for sats_per_plane in range(1, MAX_SATS_PER_PLANE + 1):
        street = street_half_width(circle.radius, sats_per_plane)
        if street == 0:
            continue
        spacing = spherical_spacing(circle.radius, street, circle.latitude, math.pi / 2)
        node_spacing_deg = math.degrees(spacing.max_co_rotating) - SPACING_STEP_deg
        for num_planes in range(2, 20):
            if (num_planes - 1) * node_spacing_deg <= 180 - 2 * reach_deg:
                continue
            # With more planes than needed, the seam closes completely.
            fitting_deg = min(node_spacing_deg, 180 / (num_planes - 1))
            candidates.append(PolarStar(num_planes, sats_per_plane, fitting_deg))
    candidates.sort(key=lambda star: (star.num_planes * star.sats_per_plane, star.num_planes))
    for star in candidates:
        if is_covered(star.orbits(orbit_height_m), star.sats_per_plane, zone):
            return with_largest_margin(star, orbit_height_m, zone)
    raise ValueError(f"no polar Star covers the zone at {orbit_height_m / 1000:g} km")


def with_largest_margin(star: PolarStar, orbit_height_m: float, zone: ZoneRequirement) -> PolarStar:
    """Return the same Star with the plane spacing that gives it the largest margin.

    A narrower spacing helps the co-rotating planes and hurts the seam, so the margin has one maximum.
    """

    def margin(spacing_deg: float) -> float:
        moved = replace(star, node_spacing_deg=spacing_deg)
        return lowest_margin_deg(moved.orbits(orbit_height_m), star.sats_per_plane, zone)

    low_deg, high_deg = 0.9 * star.node_spacing_deg, star.node_spacing_deg
    while high_deg - low_deg > SPACING_STEP_deg:
        third_deg = (high_deg - low_deg) / 3
        if margin(low_deg + third_deg) < margin(high_deg - third_deg):
            low_deg += third_deg
        else:
            high_deg -= third_deg
    return replace(star, node_spacing_deg=(low_deg + high_deg) / 2)


def row_of_height(zone: ZoneRequirement, orbit_height_km: float) -> dict[str, object]:
    """Return everything about one orbit height, by column."""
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

    smallest = smallest_polar_star(orbit_height_m, zone)
    margin_deg = lowest_margin_deg(smallest.orbits(orbit_height_m), smallest.sats_per_plane, zone)
    row["smallest_num_sats"] = smallest.num_planes * smallest.sats_per_plane
    row["smallest_num_planes"] = smallest.num_planes
    row["smallest_node_spacing_deg"] = f"{smallest.node_spacing_deg:.2f}"
    row["smallest_margin_deg"] = f"{margin_deg:.4f}"
    return row


def main(arguments: Sequence[str] | None = None) -> int:
    """Write the table of all orbit heights as CSV."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("output", type=Path, help="CSV file to write")
    parser.add_argument("--processes", type=int, default=2, help="default: %(default)s")
    options = parser.parse_args(arguments)

    search = load_preset("regional_delta")
    zone = ZoneRequirement(search.latitude_range_deg, search.min_elevation_deg, "equator_of_date")
    with ProcessPoolExecutor(options.processes) as processes:
        heights_km = search.orbit_height_values_km()
        rows = list(processes.map(partial(row_of_height, zone), heights_km))
    options.output.parent.mkdir(parents=True, exist_ok=True)
    with options.output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {options.output}")
    print_savings(rows)
    return 0


def print_savings(rows: Sequence[dict[str, object]], delta_file: Path = EXACT_DELTAS) -> None:
    """Print how many satellites the smallest covering Walker Deltas save against each kind of Star."""
    with delta_file.open(newline="", encoding="utf-8") as file:
        num_sats = {
            float(row["orbit_height_km"]): int(row["smallest_num_sats"]) for row in csv.DictReader(file)
        }
    print("Satellites saved by the smallest Walker Delta that covers, percent of the Star's:")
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


if __name__ == "__main__":
    raise SystemExit(main())
