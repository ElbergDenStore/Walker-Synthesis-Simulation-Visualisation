"""A Walker Delta that is held on a repeating ground track at a chosen place over the Earth."""

import math
from dataclasses import dataclass

from walkersim._core import CircularOrbit
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.exact_check import Design
from walkersim.exact_coverage.region_check import Area, worst_point_of_region
from walkersim.exact_coverage.worst_point import WorstPoint
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.propagation import walker_delta_orbits

ROUNDING = 1e-9
"""By what part the width that is looked at is larger than needed. Far above the error of its calculation."""


@dataclass(frozen=True)
class RegionalWalker:
    """Walker's T/P/F with its inclination, its track and its place over the Earth."""

    track: RepeatingTrack
    num_planes: int
    sats_per_plane: int
    phasing: int
    inclination_deg: float
    """From 0 to 180. Above 90 the satellites fly westward. For a region these are constellations of their
    own: seen from the turning Earth, they are not the mirror images of those below 90."""
    first_node_deg: float
    """Longitude at which the first satellite of the first plane crosses the equator northward, at the moment
    from which the phase is counted."""

    @property
    def num_sats(self) -> int:
        """Satellites in the constellation."""
        return self.num_planes * self.sats_per_plane

    @property
    def orbit_height_m(self) -> float:
        """The height at which the track repeats."""
        return self.track.orbit_height_m(self.inclination_deg)

    @property
    def num_tracks(self) -> int:
        """On how many different ground tracks the satellites fly."""
        return self.track.num_distinct_tracks(self.num_planes, self.sats_per_plane, self.phasing)

    @property
    def walker_notation(self) -> str:
        """Satellites, planes and phasing, for example "56/4/2"."""
        return f"{self.num_sats}/{self.num_planes}/{self.phasing}"

    def as_band_design(self) -> Design:
        """Return the same constellation for the exact check of a band, which has no place over the Earth."""
        numbers = (self.inclination_deg, self.num_planes, self.sats_per_plane, self.phasing)
        return Design("delta", self.orbit_height_m, *numbers)

    @property
    def orbits(self) -> list[CircularOrbit]:
        """Return the orbit of every satellite, its node counted from Greenwich at phase 0."""
        return delta_over_earth(self, self.orbit_height_m)

    def worst_point(self, region: Area, tolerance_deg: float = 1e-3, stop_at_gap: bool = False) -> WorstPoint:
        """Return the place and phase of lowest margin in a region, by the exact check.

        The constellation is the same again after a turn by the distance between its tracks, at another
        moment. So as many degrees of each latitude show all that can happen there, and no more are looked
        at."""
        between_tracks_deg = self.track.crossing_distance_deg / self.num_tracks
        return worst_point_of_region(
            self.orbits,
            self.track,
            region.no_wider_than(between_tracks_deg * (1 + ROUNDING)),
            sats_per_track=self.num_sats // self.num_tracks,
            tolerance_deg=tolerance_deg,
            stop_at_gap=stop_at_gap,
        )


def delta_over_earth(walker: RegionalWalker, orbit_height_m: float) -> list[CircularOrbit]:
    """Return the orbits of a Walker Delta at some height, its nodes counted from Greenwich at phase 0."""
    first_node = math.radians(walker.first_node_deg)
    return [
        CircularOrbit(
            EARTH_RADIUS_EQUATOR_m + orbit_height_m,
            orbit.inclination_rad,
            orbit.ascending_node_rad + first_node,
            orbit.argument_of_latitude_rad,
        )
        for orbit in walker_delta_orbits(
            orbit_height_m,
            walker.inclination_deg,
            walker.num_planes,
            walker.sats_per_plane,
            walker.phasing,
        )
    ]
