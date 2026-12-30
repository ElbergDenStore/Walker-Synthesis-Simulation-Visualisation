"""The smallest Walker Star from the street-of-coverage method (section II-A of the paper, algorithm 1).

`design_walker_star` designs for one orbit height, `sweep_walker_star` for many. The geometry is in
plane_spacing.py. The MATLAB code is calculate_walker_star.m.
"""

import argparse
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np

from walkersim.synthesis.plane_spacing import (
    PlaneSpacing,
    coverage_half_angle,
    exact_spherical_spacing,
    paper_spacing,
    street_half_width,
)

MAX_SATS_PER_PLANE = 60
"""Where the search ends, as in MATLAB."""

PlaneSpacingRule = Literal["paper", "exact_spherical"]


@dataclass(frozen=True)
class WalkerStarDesign:
    """A Walker Star that covers everything from `min_latitude_deg` to the pole at all times.

    The two `max_..._spacing_deg` are the largest differences in ascending node without a gap.
    `co_rotating_spacing_deg` and `counter_rotating_spacing_deg` are the ones to place the planes with:
    the spare angle is shared so that their ratio is `seam_ratio`.

    For inclined orbits the paper's seam ratio ignores the drift of the tracks (see `paper_spacing`), so the
    seam it gives is wider than `max_counter_rotating_spacing_deg` allows. Polar designs are not affected.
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
    plane_spacing: PlaneSpacingRule = "paper",
) -> WalkerStarDesign | None:
    """Return the Walker Star with the fewest satellites, or None if there is none.

    Tries every number of satellites per plane and takes the planes each one needs (`planes_needed`).
    Of two designs with equal totals, the one with fewer satellites per plane is kept.

    `plane_spacing` selects the paper's spacing, which reproduces the MATLAB code, or the exact spacing
    on a sphere, which exists for polar orbits only.
    """
    _check_design_arguments(min_latitude_deg, inclination_deg, plane_spacing)
    highest_latitude_deg = min(inclination_deg, 180 - inclination_deg)
    if highest_latitude_deg <= min_latitude_deg:
        return None

    # From here on, angles without a unit in their name are in radians, as in plane_spacing.py.
    min_latitude = math.radians(min_latitude_deg)
    gamma = coverage_half_angle(orbit_height_m, min_latitude, math.radians(min_elevation_deg))

    best = None
    for sats_per_plane in range(_first_sats_per_plane(gamma, plane_spacing), MAX_SATS_PER_PLANE + 1):
        gamma_street = street_half_width(gamma, sats_per_plane)
        if plane_spacing == "paper":
            spacing = paper_spacing(gamma, gamma_street, min_latitude, math.radians(inclination_deg))
        else:
            spacing = exact_spherical_spacing(gamma, gamma_street, min_latitude)
        if spacing.max_counter_rotating <= 0:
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
            coverage_half_angle_deg=math.degrees(gamma),
            street_half_width_deg=math.degrees(gamma_street),
            max_co_rotating_spacing_deg=math.degrees(spacing.max_co_rotating),
            max_counter_rotating_spacing_deg=math.degrees(spacing.max_counter_rotating),
            seam_ratio=spacing.seam_ratio,
        )
    return best


def _check_design_arguments(
    min_latitude_deg: float, inclination_deg: float, plane_spacing: PlaneSpacingRule
) -> None:
    if not 0 <= min_latitude_deg < 90:
        raise ValueError(f"min_latitude_deg must be from 0 to below 90, got {min_latitude_deg}")
    if plane_spacing not in ("paper", "exact_spherical"):
        raise ValueError(f"unknown plane_spacing {plane_spacing!r}")
    if plane_spacing == "exact_spherical" and inclination_deg != 90:
        raise ValueError("exact_spherical is derived for polar orbits only (inclination_deg = 90)")


def planes_needed(spacing: PlaneSpacing) -> int:
    """Return the number of planes, equation (7) of the paper.

    N_planes = ceil((C / 2 - counter-rotating spacing) / co-rotating spacing) + 1

    Half the circumference C / 2 is pi here, because the spacings are differences in ascending node.
    Near the pole one street can cover everything; one plane is then the least there can be.
    """
    gaps_between_co_rotating_planes = (math.pi - spacing.max_counter_rotating) / spacing.max_co_rotating
    return max(1, math.ceil(gaps_between_co_rotating_planes) + 1)


def _first_sats_per_plane(gamma: float, plane_spacing: PlaneSpacingRule) -> int:
    """Return the number of satellites per plane at which the search starts.

    Footprints along a plane overlap when pi / sats_per_plane < gamma. The MATLAB code, and so the
    paper's results, start one above the smallest number that meets this and can miss the best design: for
    the paper's case at 820 km they give 5 x 17 = 85, although equation (7) also allows 6 x 14 = 84. The
    paper rule keeps that start, to reproduce them. The exact rule tries every number.
    """
    if plane_spacing == "paper":
        return math.ceil(math.pi / gamma) + 1
    return math.floor(math.pi / gamma) + 1


def sweep_walker_star(
    orbit_heights_m: Sequence[float] | np.ndarray,
    min_latitude_deg: float,
    min_elevation_deg: float,
    inclination_deg: float = 90.0,
    plane_spacing: PlaneSpacingRule = "paper",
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
    parser.add_argument(
        "--heights-km", type=float, nargs="+", default=list(range(500, 1201, 50)), help="orbit heights"
    )
    parser.add_argument(
        "--min-latitude-deg", type=float, default=54 + 35 / 60, help="lowest latitude to cover"
    )
    parser.add_argument(
        "--min-elevation-deg", type=float, default=20.0, help="lowest elevation at which a satellite counts"
    )
    parser.add_argument("--inclination-deg", type=float, default=90.0, help="orbit inclination")
    parser.add_argument(
        "--plane-spacing",
        choices=("paper", "exact_spherical"),
        default="paper",
        help="rule for the spacing between planes",
    )
    options = parser.parse_args(arguments)

    sweep = sweep_walker_star(
        [height_km * 1000 for height_km in options.heights_km],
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
        f"Walker Star, minimum latitude {sweep.min_latitude_deg:.2f} deg, "
        f"minimum elevation {sweep.min_elevation_deg:g} deg, "
        f"inclination {sweep.inclination_deg:g} deg, plane spacing: {sweep.plane_spacing}",
        "Height (km)  Planes  Sats/plane  Total  Plane spacing (deg)  Seam (deg)",
    ]
    for height_m, design in zip(sweep.orbit_heights_m, sweep.designs, strict=True):
        if design is None:
            lines.append(f"{height_m / 1000:11g}  no design")
            continue
        lines.append(
            f"{height_m / 1000:11g}  {design.num_planes:6d}  {design.sats_per_plane:10d}  "
            f"{design.num_sats:5d}  {design.co_rotating_spacing_deg:19.2f}  "
            f"{design.counter_rotating_spacing_deg:10.2f}"
        )
    return "\n".join(lines)
