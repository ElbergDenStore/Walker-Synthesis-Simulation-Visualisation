"""The coverage margin of a point on the ground, and how fast it can change.

**The margin.** A satellite at elevation e stands at the central angle

    psi(e) = arccos((R / r) cos e) - e                         (R Earth radius, r orbit radius)

from the point that sees it (SMAD, the paper's figure of the Earth-satellite geometry). The margin of a
point is

    margin = psi(min_elevation) - psi(elevation of the highest satellite)

in radians. If a place needs k satellites at once, it is the elevation of the k-th highest that counts. The
margin is positive where the point is covered. Where it is negative, its size is the angular radius of
the cap around the point that no footprint touches. Because psi only falls with e, the sign of the margin is
the elevation rule itself, on the WGS84 ellipsoid too; R is only a scale and is set to the mean of the zone.
All this holds below the horizon as well: there psi goes on to 180 degrees, for a satellite straight below on
the other side of the Earth.

**The bound.** On a sphere the margin changes by at most the angle by which the point moves plus the angle by
which the satellites move. On the ellipsoid it is slightly more. The derivation holds for every elevation e
from -90 to 90 degrees. Let u be the vertical at the point x, s the satellite, d = |s - x| the slant range and
l = (s - x) / d the line of sight, so that sin e = u . l.

*The point moves.* Its vertical turns by a small vector du of length w. The point itself moves by dx, which
has the components K du along the two principal directions of the ellipsoid: K = M along the meridian, K = N
along the parallel, with the radii of curvature M <= N. Both du and dx lie in the horizontal plane. The line
of sight turns by dl = -(dx - (dx . l) l) / d, and because u . dx = 0,

    d(sin e) = du . l + u . dl
             = du . l + (dx . l) sin e / d
             = l_1 du_1 (1 + M sin e / d) + l_2 du_2 (1 + N sin e / d).

The horizontal part of l has the length cos e, and d(sin e) = cos e de, so

    |de| <= max over K of |1 + K sin e / d| w.

Below the horizon the second term is negative. The expression is linear in K / d, so its largest absolute
value is at an end: at the largest K over the smallest d, or at the smallest K over the largest d.

*The satellite moves* by ds, of length r t and at a right angle to s. Then dl = (ds - (ds . l) l) / d, and

    d(sin e) = u . dl = cos e (p . ds) / d,        p = (u - sin e l) / cos e,

where p is the unit vector across the line of sight in the plane of u and l. Only the part of p at a right
angle to s counts:

    |de| <= (r / d) sqrt(1 - (p . s / r)^2) t.

Because p is at a right angle to l, p . s = p . x. The angle between p and u is |e|, for p . u = cos e. The
angle between u and x, the direction from the Earth's centre, is at most v, the largest deflection of the
vertical in the zone (0.19 degrees at most). So p . x >= |x| cos(|e| + v) as long as |e| + v is below 90
degrees, and 0 is used beyond.

*The slant range.* Let a be the elevation counted from x instead of u, so |a - e| <= v. From s = x + d l
follows

    d = sqrt(r^2 - |x|^2 cos^2 a) - |x| sin a.

This falls with a. As a function of |x| it is concave, so its smallest value is at the smallest or the largest
|x| of the zone, with a = e + v. An upper limit takes the smallest |x| in the root, and in the last term the
|x| that makes the whole largest, with a = e - v.

*From elevation to margin.* The margin changes by |d psi / d e| = 1 - (R / r) sin e / sqrt(1 - (R / r)^2 cos^2
e) per radian of elevation. This is above 1 below the horizon, and positive everywhere, as R < r. The two
rates below are the products with the two bounds, at the worst d, |x| and K of the zone for each elevation,
and then the maximum over all elevations. On a sphere both products are exactly 1 at every elevation; on the
ellipsoid the rates are 1.01 to 1.02 for the zone and the heights of the paper.

At e = +-90 degrees cos e is 0 and the division above fails, but the margin is continuous there, so the bound
on its change along a path holds across such a point.

*From one satellite to the k-th highest.* The bound holds for each satellite by itself, wherever it stands. If
no satellite's margin changes by more than L between two points, neither does the k-th largest of them: at
least k satellites had that margin or more at the first point, and at the second these k have at least that
margin less L. It does not matter which satellite is the k-th, or that it may be another one at the second
point. So the bound also holds for the lowest margin within any set of points. docs/certificate.md, "At least
k satellites at once", has the whole argument.
"""

from functools import lru_cache

import numpy as np

from walkersim.constants import EARTH_FLATTENING, EARTH_RADIUS_EQUATOR_m

ECCENTRICITY_SQUARED = EARTH_FLATTENING * (2 - EARTH_FLATTENING)

# The maximum over elevation is taken on a grid of 0.01 degrees; this covers what lies between grid points. A
# grid a hundred times finer raises the rates by 2e-8 at most (heights from 5 to 1200 km).
RATE_ALLOWANCE = 1.001

ROUNDING = 1e-12
"""Radians by which two conversions of one latitude from degrees may differ."""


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
        self.latitude_range = (float(latitude[0]), float(latitude[-1]))
        """The zone in radians. The rates hold for every point in it."""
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

    def require_match(self, orbit_radius_m: float, latitude_range: tuple[float, float]) -> None:
        """Raise ValueError unless this geometry is for the orbit radius and the latitudes (radians) of a
        search. It may be for more latitudes: the rates are then larger than needed, which proves no less.

        A radius of the search, or a number of this geometry, that is not finite raises ArithmeticError."""
        require_finite("an orbit radius", np.array([orbit_radius_m, self.orbit_radius_m]))
        require_finite("a latitude of the geometry", np.array(self.latitude_range))
        if orbit_radius_m != self.orbit_radius_m:
            raise ValueError(
                f"the pattern has an orbit radius of {orbit_radius_m:.15g} m, but the geometry is for "
                f"{self.orbit_radius_m:.15g} m"
            )
        south, north = self.latitude_range
        if latitude_range[0] < south - ROUNDING or latitude_range[1] > north + ROUNDING:
            raise ValueError(
                f"the latitudes searched, {_in_degrees(latitude_range)} degrees, are not all among "
                f"those of the geometry, {_in_degrees(self.latitude_range)} degrees"
            )

    def margin(self, sin_elevation: np.ndarray) -> np.ndarray:
        """Return the margin in radians for the sine of the elevation of the highest satellite, or of the
        k-th highest if k are needed."""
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

        # The smallest and the largest slant range, see "The slant range" above.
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


def require_finite(name: str, numbers: np.ndarray | float) -> None:
    """Raise ArithmeticError if one of the numbers is infinite or NaN."""
    if not np.isfinite(numbers).all():
        raise ArithmeticError(f"{name} is not a finite number, so nothing is proven about coverage")


def _in_degrees(angles_rad: tuple[float, float]) -> list[float]:
    """Return angles for a message, without the rounding of a conversion to radians and back."""
    return np.degrees(angles_rad).round(10).tolist()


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
