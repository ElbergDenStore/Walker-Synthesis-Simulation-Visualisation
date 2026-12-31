"""The coverage margin of a point on the ground, and how fast it can change.

**The margin.** A satellite at elevation e stands at the central angle

    psi(e) = arccos((R / r) cos e) - e                         (R Earth radius, r orbit radius)

from the point that sees it (SMAD, the paper's figure of the Earth-satellite geometry). The margin of a
point is

    margin = psi(min_elevation) - psi(elevation of the highest satellite)

in radians. It is positive where the point is covered. Where it is negative, its size is the angular radius of
the cap around the point that no footprint touches. Because psi only falls with e, the sign of the margin is
the elevation rule itself, on the WGS84 ellipsoid too; R is only a scale and is set to the mean of the zone.
All this holds below the horizon as well: there psi goes on to 180 degrees, for a satellite straight below on
the other side of the Earth.

**The bound.** On a sphere the margin changes by at most the angle by which the point moves plus the angle by
which the satellites move. On the ellipsoid it is slightly more. With d the slant range, u the vertical at the
point x, s the satellite, and p the unit vector across the line of sight towards the zenith, the elevation
sin e = u . (s - x) / d changes as follows.

- The point moves and its vertical turns by w. Along a meridian it moves M w, along a parallel N w, with the
  radii of curvature M <= N. Moving towards the satellite changes the elevation by
  |de| <= |1 + K sin e / d| w,   with K between M and N.
- The satellite moves r t along its circle, at a right angle to s. Only the part along p counts:
  |de| <= (r / d) sqrt(1 - (p . s / r)^2) t,   and   p . s = p . x >= |x| cos(|e| + v),
  where v is the largest angle between the vertical and the direction from the Earth's centre (0.19 degrees).

Multiplied by |d psi / d e| = 1 - (R / r) sin e / sqrt(1 - (R / r)^2 cos^2 e), and with the worst d, |x| and K
of the zone, these give the two rates below as the maximum over all elevations from -90 to 90 degrees. They
are
1.01 to 1.02 instead of 1. The bound holds for each satellite, so it also holds for the highest one, and for
the lowest margin within any set of points.
"""

from functools import lru_cache

import numpy as np

from walkersim.constants import EARTH_FLATTENING, EARTH_RADIUS_EQUATOR_m

ECCENTRICITY_SQUARED = EARTH_FLATTENING * (2 - EARTH_FLATTENING)

# The maximum over elevation is taken on a grid of 0.01 degrees; this covers what lies between grid points.
RATE_ALLOWANCE = 1.001


class MarginGeometry:
    """Margin and rates for one orbit radius, one minimum elevation and one zone of latitudes."""

    def __init__(
        self, orbit_radius_m: float, min_elevation_deg: float, latitude_range_deg: tuple[float, float]
    ) -> None:
        latitude = np.radians(np.linspace(*latitude_range_deg, 2001))
        axis_distance_m, height_m, normal_radius_m = ellipsoid_point(latitude)
        meridian_radius_m = normal_radius_m**3 * (1 - ECCENTRICITY_SQUARED) / EARTH_RADIUS_EQUATOR_m**2  # M
        earth_radius_m = np.hypot(axis_distance_m, height_m)
        geocentric_latitude = np.arctan2(height_m, axis_distance_m)

        self.orbit_radius_m = orbit_radius_m
        self._radius_ratio = earth_radius_m.mean() / orbit_radius_m
        self._limit_angle = self._central_angle(np.sin(np.radians(min_elevation_deg)))
        self.lowest_margin = float(self.margin(np.array(-1.0)))
        """The margin where all satellites stand straight below; there is no lower one."""
        self.rate_per_ground_angle, self.rate_per_orbit_angle = self._largest_rates(
            smallest_earth_radius_m=earth_radius_m.min(),
            largest_earth_radius_m=earth_radius_m.max(),
            smallest_curvature_radius_m=meridian_radius_m.min(),
            largest_curvature_radius_m=normal_radius_m.max(),
            deflection=np.abs(latitude - geocentric_latitude).max(),
        )

    def margin(self, sin_elevation: np.ndarray) -> np.ndarray:
        """Return the margin in radians for the sine of the elevation of the highest satellite."""
        return self._limit_angle - self._central_angle(sin_elevation)

    def _central_angle(self, sin_elevation: np.ndarray) -> np.ndarray:
        elevation = np.arcsin(np.clip(sin_elevation, -1, 1))
        return np.arccos(self._radius_ratio * np.cos(elevation)) - elevation

    def _largest_rates(
        self,
        smallest_earth_radius_m: float,
        largest_earth_radius_m: float,
        smallest_curvature_radius_m: float,
        largest_curvature_radius_m: float,
        deflection: float,
    ) -> tuple[float, float]:
        """Return the largest change of the margin per radian of ground motion and of orbital motion."""
        orbit_m = self.orbit_radius_m
        elevation = np.radians(np.linspace(-90, 90, 18001))

        # Let a be the elevation counted from the direction of the Earth's centre instead of the vertical. It
        # differs from e by up to v. The slant range is sqrt(r^2 - (|x| cos a)^2) - |x| sin a. It falls with
        # a, and it is a concave function of |x|, so it is smallest at one end of the range of |x|.
        smallest_m, largest_m = smallest_earth_radius_m, largest_earth_radius_m
        highest, lowest = (
            np.minimum(elevation + deflection, np.pi / 2),
            np.maximum(elevation - deflection, -np.pi / 2),
        )
        nearest_m = np.minimum(
            np.sqrt(orbit_m**2 - (smallest_m * np.cos(highest)) ** 2) - smallest_m * np.sin(highest),
            np.sqrt(orbit_m**2 - (largest_m * np.cos(highest)) ** 2) - largest_m * np.sin(highest),
        )
        farthest_m = np.sqrt(orbit_m**2 - (smallest_m * np.cos(lowest)) ** 2) - np.minimum(
            smallest_m * np.sin(lowest), largest_m * np.sin(lowest)
        )
        ground_rate = np.maximum(
            np.abs(1 + largest_curvature_radius_m * np.sin(elevation) / nearest_m),
            np.abs(1 + smallest_curvature_radius_m * np.sin(elevation) / farthest_m),
        )

        radial_part = smallest_m * np.cos(np.minimum(np.abs(elevation) + deflection, np.pi / 2)) / orbit_m
        orbit_rate = orbit_m / nearest_m * np.sqrt(1 - radial_part**2)

        ratio = self._radius_ratio
        angle_per_elevation = 1 - ratio * np.sin(elevation) / np.sqrt(1 - (ratio * np.cos(elevation)) ** 2)
        return (
            RATE_ALLOWANCE * float((angle_per_elevation * ground_rate).max()),
            RATE_ALLOWANCE * float((angle_per_elevation * orbit_rate).max()),
        )


@lru_cache(maxsize=16)
def margin_geometry(
    orbit_radius_m: float, min_elevation_deg: float, latitude_range_deg: tuple[float, float]
) -> MarginGeometry:
    """Return a `MarginGeometry`, kept for all designs at the same orbit height."""
    return MarginGeometry(orbit_radius_m, min_elevation_deg, latitude_range_deg)


def ellipsoid_point(latitude_rad: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return distance from the axis, height above the equator, and normal radius of curvature N, in metres.

    WGS84 at height 0, for geodetic latitude: N = a / sqrt(1 - e^2 sin^2), point (N cos, N (1 - e^2) sin).
    """
    sine = np.sin(latitude_rad)
    normal_radius_m = EARTH_RADIUS_EQUATOR_m / np.sqrt(1 - ECCENTRICITY_SQUARED * sine**2)
    return (
        normal_radius_m * np.cos(latitude_rad),
        normal_radius_m * (1 - ECCENTRICITY_SQUARED) * sine,
        normal_radius_m,
    )
