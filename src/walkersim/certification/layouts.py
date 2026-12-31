"""A Walker constellation with one angle left open: the inclination of a Delta, the plane spacing of a Star.

What is fixed is a layout: whole numbers of planes, satellites per plane and phasing. T satellites can be
split into P planes only if P divides T, and the phasing goes from 0 to P - 1, so all layouts of one size can
be listed. `every_layout.py` searches them over the open angle.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from walkersim._core import CircularOrbit
from walkersim.config.synthesis import SynthesisConfig
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement
from walkersim.propagation import walker_star_orbits_with_seam


@dataclass(frozen=True)
class PolarStar(Design):
    """A Walker Star whose neighbouring planes are `plane_spacing_deg` apart. The seam gets what is left."""

    plane_spacing_deg: float

    def orbits(self, zone: ZoneRequirement) -> list[CircularOrbit]:
        """Return the orbit of every satellite."""
        seam_deg = 180 - (self.num_planes - 1) * self.plane_spacing_deg
        return walker_star_orbits_with_seam(
            self.orbit_height_m,
            self.inclination_deg,
            self.num_planes,
            self.sats_per_plane,
            seam_deg / self.plane_spacing_deg,
        )


@dataclass(frozen=True)
class DeltaLayout:
    """A Walker Delta without its inclination.

    Inclinations from 0 to 90 degrees are enough. The mirror image of a Delta at the inclination i is a Delta
    at 180 - i, with the phasing P - F, and a band of latitudes is its own mirror image.
    """

    num_planes: int
    sats_per_plane: int
    phasing: int

    open_angle = "inclination_deg"
    open_range_deg = (0.0, 90.0)
    largest_move = 1.0
    """Degrees that a satellite moves at most per degree of the open angle. Here an orbit tilts about its
    nodes."""
    margin_tolerance_deg = 1e-3
    """How far the margin that a search reports may be below the largest one of the layout, about. If that is
    more than a third of the margin, the search is more exact."""

    def at(self, orbit_height_m: float, angle_deg: float) -> Design:
        """Return the constellation with the open angle set."""
        return Design("delta", orbit_height_m, angle_deg, self.num_planes, self.sats_per_plane, self.phasing)


@dataclass(frozen=True)
class StarLayout:
    """A half-stagger Star: a polar Walker Star without its plane spacing.

    Neighbouring planes are staggered by half a satellite spacing, as in every Star of this program. Another
    stagger can need fewer satellites (docs/baseline.md).
    """

    num_planes: int
    sats_per_plane: int

    open_angle = "plane_spacing_deg"
    margin_tolerance_deg = 3e-2
    """Coarser than for a Delta. The worst places of a polar Star lie along whole curves, so that its margin
    takes a hundred times as many points."""

    @property
    def open_range_deg(self) -> tuple[float, float]:
        """From planes that are almost on top of each other to a closed seam."""
        return 0.01, 180 / max(self.num_planes - 1, 1)

    @property
    def largest_move(self) -> float:
        """Seen from the middle of the planes, the outer ones move by half the number of spacings.

        A turn of the whole constellation changes nothing for a band of latitudes.
        """
        return max((self.num_planes - 1) / 2, 1.0)

    def at(self, orbit_height_m: float, angle_deg: float) -> PolarStar:
        """Return the constellation with the open angle set."""
        phasing = self.num_planes / 2
        return PolarStar(
            "star", orbit_height_m, 90.0, self.num_planes, self.sats_per_plane, phasing, angle_deg
        )


Layout = DeltaLayout | StarLayout


def layouts_of_size(kind: str, num_sats: int, within: SynthesisConfig | None = None) -> list[Layout]:
    """Return every layout of a `delta` or a `star` with `num_sats` satellites.

    `within` leaves out those outside the ranges of planes and satellites per plane of a configuration.
    """
    layouts: list[Layout] = []
    for num_planes in range(1, num_sats + 1):
        sats_per_plane, left_over = divmod(num_sats, num_planes)
        if left_over or not (within is None or _is_in_ranges(within, num_planes, sats_per_plane)):
            continue
        if kind == "star":
            layouts.append(StarLayout(num_planes, sats_per_plane))
        else:
            layouts += [DeltaLayout(num_planes, sats_per_plane, phasing) for phasing in range(num_planes)]
    return layouts


def _is_in_ranges(config: SynthesisConfig, num_planes: int, sats_per_plane: int) -> bool:
    ranges: Sequence[tuple[int, int]] = (config.num_planes_range, config.sats_per_plane_range)
    numbers = (num_planes, sats_per_plane)
    return all(least <= number <= most for number, (least, most) in zip(numbers, ranges, strict=True))
