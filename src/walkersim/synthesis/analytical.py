"""The smallest Walker Star from the street-of-coverage method (section II-A of the paper, algorithm 1).

`design_walker_star` designs for one orbit height, `sweep_walker_star` for many. The geometry is in
plane_spacing.py, with the rules to choose from. docs/baseline.md compares the rules with each other and with
what the constellations really cover.
"""

import argparse
import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from walkersim._core import CircularOrbit
from walkersim.angle_text import full_angle, latitude_text
from walkersim.geometry.plane_spacing import (
    PLANE_SPACING_RULES,
    FootprintCircle,
    PlaneSpacing,
    PlaneSpacingRule,
    footprint_of,
    linearised_spacing,
    spherical_spacing,
    street_half_width,
)
from walkersim.propagation import walker_star_orbits_with_seam
from walkersim.synthesis.height_option import add_orbit_height_option

MAX_SATS_PER_PLANE = 60
"""Where the search ends. Optimal designs have 12 to 25 from 500 to 1200 km."""


@dataclass(frozen=True)
class WalkerStarDesign:
    """A Walker Star that covers everything from `min_latitude_deg` to the pole at all times.

    The two `max_..._spacing_deg` are the largest differences in ascending node without a gap.
    `co_rotating_spacing_deg` and `counter_rotating_spacing_deg` are those that `orbits` places the planes
    with: the spare angle is shared so that their ratio is `seam_ratio`.
    """

    orbit_height_m: float
    min_latitude_deg: float
    min_elevation_deg: float
    inclination_deg: float
    plane_spacing: PlaneSpacingRule
    num_planes: int
    sats_per_plane: int
    coverage_half_angle_deg: float
    street_half_width_deg: float
    max_co_rotating_spacing_deg: float
    max_counter_rotating_spacing_deg: float
    seam_ratio: float

    @property
    def num_sats(self) -> int:
        """Number of satellites in the constellation."""
        return self.num_planes * self.sats_per_plane

    @property
    def phasing(self) -> float:
        """Walker phasing F = P / 2: each plane is half an in-plane spacing ahead of the one before."""
        return self.num_planes / 2

    @property
    def co_rotating_spacing_deg(self) -> float:
        """Difference in ascending node between successive planes."""
        return 180 / (self.num_planes - 1 + self.seam_ratio)

    @property
    def counter_rotating_spacing_deg(self) -> float:
        """What is left of the 180 degrees between the last plane and the first, at the seam."""
        return 180 - (self.num_planes - 1) * self.co_rotating_spacing_deg

    def orbits(self) -> list[CircularOrbit]:
        """Return the orbit of every satellite."""
        return walker_star_orbits_with_seam(
            self.orbit_height_m, self.inclination_deg, self.num_planes, self.sats_per_plane, self.seam_ratio
        )


@dataclass(frozen=True, eq=False)
class WalkerStarSweep:
    """Designs over orbit height. Every array is `[height]`, with NaN where no design exists."""

    orbit_heights_m: np.ndarray
    num_planes: np.ndarray
    sats_per_plane: np.ndarray
    num_sats: np.ndarray
    min_latitude_deg: float
    min_elevation_deg: float
    inclination_deg: float
    plane_spacing: PlaneSpacingRule
    designs: tuple[WalkerStarDesign | None, ...]


def design_walker_star(
    orbit_height_m: float,
    min_latitude_deg: float,
    min_elevation_deg: float,
    inclination_deg: float = 90.0,
    plane_spacing: PlaneSpacingRule = "ellipsoidal",
    min_sats_per_plane: int = 1,
) -> WalkerStarDesign | None:
    """Return the Walker Star with the fewest satellites, or None if there is none.

    Tries every number of satellites per plane, from `min_sats_per_plane` upwards, and takes the planes each
    one needs (`planes_needed`). Of two designs with equal totals, the one with fewer satellites per plane is
    kept. `plane_spacing` is explained in plane_spacing.py.
    """
    _check_design_arguments(min_latitude_deg, plane_spacing)
    highest_latitude_deg = min(inclination_deg, 180 - inclination_deg)
    if highest_latitude_deg <= min_latitude_deg:
        return None

    # From here on, angles without a unit in their name are in radians, as in plane_spacing.py.
    circle = footprint_of(
        plane_spacing, orbit_height_m, math.radians(min_latitude_deg), math.radians(min_elevation_deg)
    )

    best = None
    for sats_per_plane in range(min_sats_per_plane, MAX_SATS_PER_PLANE + 1):
        gamma_street = street_half_width(circle.radius, sats_per_plane)
        spacing = _spacing(plane_spacing, circle, gamma_street, math.radians(inclination_deg))
        if spacing is None:
            continue

        num_planes = planes_needed(spacing)
        if best is not None and num_planes * sats_per_plane >= best.num_sats:
            continue
        best = WalkerStarDesign(
            orbit_height_m=orbit_height_m,
            min_latitude_deg=min_latitude_deg,
            min_elevation_deg=min_elevation_deg,
            inclination_deg=inclination_deg,
            plane_spacing=plane_spacing,
            num_planes=num_planes,
            sats_per_plane=sats_per_plane,
            coverage_half_angle_deg=math.degrees(circle.radius),
            street_half_width_deg=math.degrees(gamma_street),
            max_co_rotating_spacing_deg=math.degrees(spacing.max_co_rotating),
            max_counter_rotating_spacing_deg=math.degrees(spacing.max_counter_rotating),
            seam_ratio=spacing.seam_ratio,
        )
    return best


def _spacing(
    rule: PlaneSpacingRule, circle: FootprintCircle, gamma_street: float, inclination: float
) -> PlaneSpacing | None:
    """Return how far apart the planes may be, or None if the street of a plane is too narrow to close a
    seam."""
    if gamma_street == 0:
        return None
    spacing_on_circle = linearised_spacing if rule == "linearised" else spherical_spacing
    spacing = spacing_on_circle(circle.radius, gamma_street, circle.latitude, inclination)
    return spacing if spacing.max_counter_rotating > 0 else None


def _check_design_arguments(min_latitude_deg: float, plane_spacing: PlaneSpacingRule) -> None:
    if not 0 <= min_latitude_deg < 90:
        raise ValueError(f"min_latitude_deg must be from 0 to below 90, got {min_latitude_deg}")
    if plane_spacing not in PLANE_SPACING_RULES:
        raise ValueError(f"unknown plane_spacing {plane_spacing!r}, known are {PLANE_SPACING_RULES}")


def planes_needed(spacing: PlaneSpacing) -> int:
    """Return the number of planes, equation (7) of the paper.

    N_planes = ceil((C / 2 - counter-rotating spacing) / co-rotating spacing) + 1

    Half the circumference C / 2 is pi here, because the spacings are differences in ascending node.
    Near the pole one street can cover everything; one plane is then the least there can be.
    """
    gaps_between_co_rotating_planes = (math.pi - spacing.max_counter_rotating) / spacing.max_co_rotating
    return max(1, math.ceil(gaps_between_co_rotating_planes) + 1)


def sweep_walker_star(
    orbit_heights_m: Sequence[float] | np.ndarray,
    min_latitude_deg: float,
    min_elevation_deg: float,
    inclination_deg: float = 90.0,
    plane_spacing: PlaneSpacingRule = "ellipsoidal",
) -> WalkerStarSweep:
    """Design a Walker Star for each orbit height."""
    heights_m = np.asarray(orbit_heights_m, dtype=float)
    designs = tuple(
        design_walker_star(height_m, min_latitude_deg, min_elevation_deg, inclination_deg, plane_spacing)
        for height_m in heights_m.tolist()
    )

    def values(name: str) -> np.ndarray:
        """Return one property of every design, NaN where there is none."""
        return np.array([math.nan if design is None else getattr(design, name) for design in designs])

    return WalkerStarSweep(
        orbit_heights_m=heights_m,
        num_planes=values("num_planes"),
        sats_per_plane=values("sats_per_plane"),
        num_sats=values("num_sats"),
        min_latitude_deg=min_latitude_deg,
        min_elevation_deg=min_elevation_deg,
        inclination_deg=inclination_deg,
        plane_spacing=plane_spacing,
        designs=designs,
    )


def main(arguments: Sequence[str] | None = None) -> int:
    """Print the design table for the given arguments (default: the paper's Nordic case)."""
    parser = argparse.ArgumentParser(
        prog="walkersim synthesize analytical",
        description="Smallest Walker Star by the street-of-coverage method",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    add_orbit_height_option(parser, "orbit heights", default=list(range(500, 1201, 50)))
    parser.add_argument(
        "--min-latitude-deg", type=float, default=54 + 35 / 60, help="lowest latitude to cover"
    )
    parser.add_argument(
        "--min-elevation-deg", type=float, default=20.0, help="lowest elevation at which a satellite counts"
    )
    parser.add_argument("--inclination-deg", type=float, default=90.0, help="orbit inclination")
    parser.add_argument(
        "--plane-spacing",
        choices=PLANE_SPACING_RULES,
        default="ellipsoidal",
        help="rule for the spacing between planes; linearised is the published paper's",
    )
    options = parser.parse_args(arguments)

    sweep = sweep_walker_star(
        [height_km * 1000 for height_km in options.orbit_height_km],
        options.min_latitude_deg,
        options.min_elevation_deg,
        options.inclination_deg,
        options.plane_spacing,
    )
    print(format_design_table(sweep))
    return 0


def format_design_table(sweep: WalkerStarSweep) -> str:
    """Return the designs of a sweep as a text table, one line per orbit height."""
    lines = [
        f"Walker Star, minimum latitude {latitude_text(sweep.min_latitude_deg)}, "
        f"minimum elevation {sweep.min_elevation_deg:g} deg, "
        f"inclination {full_angle(sweep.inclination_deg)} deg, plane spacing: {sweep.plane_spacing}",
        "Height (km)  Planes  Sats/plane  Total  Plane spacing (deg)          Seam (deg)",
    ]
    for height_m, design in zip(sweep.orbit_heights_m, sweep.designs, strict=True):
        if design is None:
            lines.append(f"{height_m / 1000:11g}  no design")
            continue
        lines.append(
            f"{height_m / 1000:11g}  {design.num_planes:6d}  {design.sats_per_plane:10d}  "
            f"{design.num_sats:5d}  {full_angle(design.co_rotating_spacing_deg):>19}  "
            f"{full_angle(design.counter_rotating_spacing_deg):>18}"
        )
    return "\n".join(lines)
