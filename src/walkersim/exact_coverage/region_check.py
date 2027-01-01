"""Is a region of limited longitudes covered at all times by satellites on a repeating ground track? Decided
with the proof of `worst_point.py`.

    region = Region((-52.6, -34.4), (165.9, 178.5), min_elevation_deg=20)
    worst = worst_point_of_region(orbits, RepeatingTrack(13), region)
    worst.lower_bound >= 0          # covered at every place of the region, for ever

**The same function on another domain.** `worst_point.py` bounds the margin as a function of latitude,
longitude and phase. Its longitude is counted among the orbits, where the Earth turns. For a band of latitudes
that does not matter, because the band looks the same however far the Earth has turned. A region has
longitudes of its own. While the satellites move on by the phase q, the Earth turns under the planes by (D /
R) q, and with it the place at the longitude L:

    longitude among the orbits = L + (D / R) q.

After R turns of the satellites everything is as it was. So the region is covered at all times exactly if the
margin is positive at every latitude and longitude of the region and every phase from 0 to 360 R degrees. If
the satellites on each track follow each other at equal distances, n of them on a track, the picture over the
Earth repeats n times as often, and phases up to 360 R / n are enough.

**The bound.** A change of the phase by q now moves the satellites by q and the place by (D / R) q
cos(latitude) along its parallel. The margin changes by at most the sum of the rates of `margin.py` times
these two. So the proof carries over with a larger rate for the phase, and nothing else changes.

**What it holds for.** Circular orbits of one height and one inclination, turning steadily about the Earth's
axis as the flattened Earth makes them (the height already contains that), and a track that is held.
"""

import copy
import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from walkersim._core import CircularOrbit
from walkersim.config.checks import check, check_latitudes
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.margin import MarginGeometry, margin_geometry
from walkersim.exact_coverage.worst_point import Pattern, WorstPoint, find_worst_point
from walkersim.geometry.repeating_track import RepeatingTrack

HEIGHT_TOLERANCE_m = 1.0


@dataclass(frozen=True)
class Region:
    """Every place between two latitudes and between two longitudes, and how high a satellite must stand."""

    latitude_range_deg: tuple[float, float]
    longitude_range_deg: tuple[float, float]
    """From west to east. A region across the 180th meridian goes beyond 180, for example (166, 184)."""
    min_elevation_deg: float

    def __post_init__(self) -> None:
        check_latitudes(self)
        west_deg, east_deg = self.longitude_range_deg
        check(
            self, "longitude_range_deg", west_deg <= east_deg <= west_deg + 360, "west to east, 360 at most"
        )
        check(self, "min_elevation_deg", -90 < self.min_elevation_deg < 90, "an angle from -90 to 90")

    @property
    def width_deg(self) -> float:
        """Degrees of longitude from west to east."""
        return self.longitude_range_deg[1] - self.longitude_range_deg[0]


class PatternOverEarth(Pattern):
    """A pattern of satellites seen from places that turn with the Earth.

    The longitudes of its points are counted over the Earth. At phase 0 they are equal to those among the
    orbits."""

    def __init__(self, orbits: Sequence[CircularOrbit], track: RepeatingTrack) -> None:
        super().__init__(orbits, inertial_to_earth=np.eye(3))
        self._track = track

    def highest_satellite(self, points: np.ndarray, rank: int = 1) -> np.ndarray:
        """Return the sine of the elevation of the highest satellite, `[point]`, for points
        `[point, (latitude, longitude over the Earth, phase)]` in radians."""
        latitude, longitude, phase = points.T
        among_orbits = np.stack([latitude, longitude + self._track.days_per_turn * phase, phase], axis=1)
        return super().highest_satellite(among_orbits, rank)


def geometry_over_earth(orbit_radius_m: float, region: Region, track: RepeatingTrack) -> MarginGeometry:
    """Return margin and rates for the region, with what the Earth's turning adds to the rate of the phase."""
    band = margin_geometry(orbit_radius_m, region.min_elevation_deg, region.latitude_range_deg)
    south_deg, north_deg = region.latitude_range_deg
    nearest_equator_deg = 0 if south_deg <= 0 <= north_deg else min(abs(south_deg), abs(north_deg))
    place_per_phase = track.days_per_turn * math.cos(math.radians(nearest_equator_deg))
    geometry = copy.copy(band)
    geometry.rate_per_orbit_angle += band.rate_per_ground_angle * place_per_phase
    return geometry


def worst_point_of_region(
    orbits: Sequence[CircularOrbit],
    track: RepeatingTrack,
    region: Region,
    *,
    sats_per_track: int = 1,
    tolerance_deg: float = 1e-3,
    stop_at_gap: bool = False,
) -> WorstPoint:
    """Return the place and phase of lowest margin in the region over one whole repetition of the track.

    The orbits must be at the height at which the track repeats (`RepeatingTrack.orbit_height_m`), with their
    ascending nodes counted from the meridian of Greenwich at phase 0. Another height is a ValueError, because
    the answer would be for orbits that do not exist.

    `sats_per_track` may be above 1 only if on each track so many satellites follow each other at equal
    distances. Other arguments and the result are those of `find_worst_point`; its longitude is that of the
    place on the Earth.
    """
    pattern = PatternOverEarth(orbits, track)
    _check_heights(orbits, track)
    return find_worst_point(
        pattern,
        geometry_over_earth(pattern.orbit_radius_m, region, track),
        latitude_range=tuple(np.radians(region.latitude_range_deg).tolist()),
        longitude_range=tuple(np.radians(region.longitude_range_deg).tolist()),
        phase_range=(0.0, 2 * math.pi * track.turns / sats_per_track),
        tolerance=math.radians(tolerance_deg),
        stop_at_gap=stop_at_gap,
    )


def _check_heights(orbits: Sequence[CircularOrbit], track: RepeatingTrack) -> None:
    """Raise ValueError unless every orbit is at the height at which it repeats the track."""
    for inclination_rad in {orbit.inclination_rad for orbit in orbits}:
        height_m = track.orbit_height_m(math.degrees(inclination_rad))
        orbit_radius_m = EARTH_RADIUS_EQUATOR_m + height_m
        if any(
            abs(orbit.radius_m - orbit_radius_m) > HEIGHT_TOLERANCE_m
            for orbit in orbits
            if orbit.inclination_rad == inclination_rad
        ):
            raise ValueError(f"an orbit is not at {height_m / 1e3:.3f} km, where its track repeats")
