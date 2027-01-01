"""Walker constellations with some of their angles left open.

Every Walker constellation of P planes with S satellites each is given by three angles, all in degrees:

- the *spacing*: from one plane to the next, the ascending node is this much further east;
- the *shift*: from one plane to the next, the satellites are this much further along their orbit;
- the *inclination*, the same for all planes.

A Walker Delta spreads its nodes over the full circle. The circle must close, so its spacing is 360 / P and
its shift F 360 / (P S), with a whole number F, the phasing. Only its inclination is open. A Walker Star
spreads its nodes over less than a half circle. Between its last plane and the first is a seam, where the
satellites of the two move in opposite directions. Nothing has to close there, so its spacing and its shift
are open too.

A layout is the whole numbers, with a range for each angle; an angle that is not open has a range of width 0.
T satellites can be split into P planes only if P divides T, and the phasing goes from 0 to P - 1, so all
layouts of one size can be listed. `search.py` goes through them, and `best_angles.py` settles each.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from walkersim._core import CircularOrbit
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement
from walkersim.synthesis.analytical import WalkerStarDesign

Range = tuple[float, float]
"""The least and the greatest value, both included."""
ANY_NUMBER: Range = (1, math.inf)


@dataclass(frozen=True)
class FreeStar(Design):
    """A Walker Star with any spacing and any shift. Its phasing is Walker's F, here not a whole number."""

    plane_spacing_deg: float

    @property
    def shift(self) -> float:
        """The shift as a share of the distance between two satellites of a plane: 0.5 is half-stagger."""
        return round(self.phasing / self.num_planes, 12)  # without the rounding error of the division

    def orbits(self, zone: ZoneRequirement) -> list[CircularOrbit]:
        """Return the orbit of every satellite."""
        spacing, inclination = np.radians([self.plane_spacing_deg, self.inclination_deg]).tolist()
        between_sats = 2 * np.pi / self.sats_per_plane
        return [
            CircularOrbit(
                self.orbit_radius_m, inclination, plane * spacing, (slot + plane * self.shift) * between_sats
            )
            for plane in range(self.num_planes)
            for slot in range(self.sats_per_plane)
        ]


def star_to_check(star: WalkerStarDesign) -> FreeStar:
    """Return a Star of the street-of-coverage formula, with its plane spacing, for the exact check."""
    return FreeStar(
        "star",
        star.orbit_height_m,
        star.inclination_deg,
        star.num_planes,
        star.sats_per_plane,
        star.phasing,
        star.co_rotating_spacing_deg,
    )


@dataclass(frozen=True)
class Layout:
    """Whole numbers of planes and satellites per plane, and the ranges of the three angles."""

    num_planes: int
    sats_per_plane: int
    spacing_range_deg: Range
    shift_range_deg: Range
    inclination_range_deg: Range

    @property
    def angle_ranges_deg(self) -> np.ndarray:
        """First and last value of each angle, `[angle, 2]`: spacing, shift, inclination."""
        return np.array([self.spacing_range_deg, self.shift_range_deg, self.inclination_range_deg])

    def has_separate_planes(self, angles_deg: Sequence[float]) -> bool:
        """Return whether the planes are as many as the layout says, and not on top of each other."""
        return self.num_planes == 1 or float(angles_deg[0]) > 0


@dataclass(frozen=True)
class DeltaLayout(Layout):
    """A Walker Delta without its inclination. Make it with `delta_layout`."""

    phasing: int

    open_columns = ()
    """What a table must say of a design besides the columns that all designs have."""
    margin_tolerance_deg = 1e-3
    """How far the margin that a search reports may be below the largest one of the layout."""

    def __str__(self) -> str:
        numbers = f"{self.num_planes} x {self.sats_per_plane}"
        return f"a Walker Delta of {numbers} satellites with phasing {self.phasing}"

    def at(self, orbit_height_m: float, angles_deg: Sequence[float]) -> Design:
        """Return the constellation with these three angles, of which two are fixed."""
        inclination_deg = float(angles_deg[2])
        return Design(
            "delta", orbit_height_m, inclination_deg, self.num_planes, self.sats_per_plane, self.phasing
        )

    def rounded(self, angles_deg: Sequence[float], num_decimals: int) -> list[float]:
        """Return the angles with a rounded inclination. The other two are exact fractions of the circle."""
        spacing_deg, shift_deg, inclination_deg = angles_deg
        return [spacing_deg, shift_deg, round(float(inclination_deg), num_decimals)]


@dataclass(frozen=True)
class StarLayout(Layout):
    """A Walker Star without its angles. Make it with `StarFamily.layout`."""

    open_columns = ("plane_spacing_deg", "shift")
    margin_tolerance_deg = 3e-2
    """Coarser than for a Delta. The worst places of a polar Star lie along whole curves, so that its margin
    takes a hundred times as many points; and near the best Star, spacing and shift can make up for each
    other, so that many Stars are almost as good."""

    def __str__(self) -> str:
        return f"a Walker Star of {self.num_planes} x {self.sats_per_plane} satellites"

    def at(self, orbit_height_m: float, angles_deg: Sequence[float]) -> FreeStar:
        """Return the constellation with these three angles."""
        spacing_deg, shift_deg, inclination_deg = map(float, angles_deg)
        shift = shift_deg * self.sats_per_plane / 360
        phasing = round(
            shift * self.num_planes, 12
        )  # so that 4 x 0.3417 is 1.3668 and not 1.3668000000000002
        return FreeStar(
            "star",
            orbit_height_m,
            inclination_deg,
            self.num_planes,
            self.sats_per_plane,
            phasing,
            spacing_deg,
        )

    def rounded(self, angles_deg: Sequence[float], num_decimals: int) -> list[float]:
        """Return rounded angles, the shift as a share of the distance between two satellites of a plane. A
        spacing stays as it is if rounding would take it out of its range, or to planes on top of each
        other."""
        between_sats_deg = 360 / self.sats_per_plane
        spacing_deg, shift_deg, inclination_deg = map(float, angles_deg)
        shift = round(shift_deg / between_sats_deg, num_decimals + 1)  # a share says about a tenth as much
        rounded_deg = round(spacing_deg, num_decimals)
        return [
            rounded_deg if 0 < rounded_deg <= self.spacing_range_deg[1] else spacing_deg,
            shift * between_sats_deg,
            round(inclination_deg, num_decimals),
        ]


def delta_layout(
    num_planes: int, sats_per_plane: int, phasing: int, inclination_range_deg: Range = (0.0, 90.0)
) -> DeltaLayout:
    """Return a Walker Delta with an open inclination.

    Inclinations from 0 to 90 degrees are enough. The mirror image of a Delta at the inclination i is a Delta
    at 180 - i, with the phasing P - F, and a band of latitudes is its own mirror image.
    """
    spacing_deg = 360 / num_planes
    shift_deg = phasing * 360 / (num_planes * sats_per_plane)
    return DeltaLayout(
        num_planes, sats_per_plane, (spacing_deg,) * 2, (shift_deg,) * 2, inclination_range_deg, phasing
    )


@dataclass(frozen=True)
class DeltaFamily:
    """The Walker Deltas that are searched: every phasing, and every inclination in the range."""

    inclination_range_deg: Range = (0.0, 90.0)
    num_planes_range: Range = ANY_NUMBER
    sats_per_plane_range: Range = ANY_NUMBER

    def layouts(self, num_planes: int, sats_per_plane: int) -> list[Layout]:
        """Return a layout for each phasing."""
        return [
            delta_layout(num_planes, sats_per_plane, phasing, self.inclination_range_deg)
            for phasing in range(num_planes)
        ]


@dataclass(frozen=True)
class StarFamily:
    """The Walker Stars that are searched. The spacing is always open: from planes on top of each other to
    nodes over a full half circle, which closes the seam.

    With a spacing of exactly 0, the P planes are one plane. At half-stagger, 2 planes of S are then the
    single plane of 2 S satellites, a layout of its own, and with more planes satellites collide. So 0 belongs
    to what is ruled out, but a design with it is never given (`has_separate_planes`)."""

    inclination_range_deg: Range
    shift_range: Range
    """As shares of the distance between two satellites of a plane."""
    num_planes_range: Range = ANY_NUMBER
    sats_per_plane_range: Range = ANY_NUMBER

    def layout(self, num_planes: int, sats_per_plane: int) -> StarLayout:
        """Return a Star of this family with its angles open."""
        if num_planes == 1:
            return StarLayout(1, sats_per_plane, (0.0, 0.0), (0.0, 0.0), self.inclination_range_deg)
        first, last = (share * 360 / sats_per_plane for share in self.shift_range)
        widest_deg = 180 / (num_planes - 1)
        return StarLayout(
            num_planes, sats_per_plane, (0.0, widest_deg), (first, last), self.inclination_range_deg
        )

    def layouts(self, num_planes: int, sats_per_plane: int) -> list[Layout]:
        """Return the only layout: a Star has its shift among the open angles, not a phasing."""
        return [self.layout(num_planes, sats_per_plane)]


Family = DeltaFamily | StarFamily
"""What a minimum is the minimum of (decision D54)."""

STAR_FAMILIES = {
    "half-stagger": StarFamily((90.0, 90.0), (0.5, 0.5)),
    "polar": StarFamily((90.0, 90.0), (0.0, 0.5)),
    "near-polar": StarFamily((80.0, 90.0), (0.0, 1.0)),
}
"""From one open angle to three; each family contains the one above it.

The mirror image of a Star has the inclination 180 - i and the shift -s, which is the same as 1 - s. So
inclinations from 80 to 90 degrees with every shift stand for 80 to 100, and for a polar Star shifts up to a
half are enough. Why 80 degrees: docs/baseline.md, "What a Walker Star may choose".
"""


def layouts_of_size(num_sats: int, family: Family, most_planes: float = math.inf) -> list[Layout]:
    """Return every layout of a family with `num_sats` satellites in at most `most_planes` planes, those with
    the fewest planes first."""
    fewest, most = family.num_planes_range
    layouts: list[Layout] = []
    for num_planes in range(int(fewest), int(min(most, most_planes, num_sats)) + 1):
        sats_per_plane, left_over = divmod(num_sats, num_planes)
        if left_over == 0 and _is_in(family.sats_per_plane_range, sats_per_plane):
            layouts += family.layouts(num_planes, sats_per_plane)
    return layouts


def _is_in(limits: Range, number: int) -> bool:
    return limits[0] <= number <= limits[1]
