"""How far apart the planes of a Walker Star may be: the street-of-coverage geometry.

Symbols, as in section II-A of the paper. All angles in this module are in radians. The method is that of
MATLAB's calculate_walker_star.m, and of SMAD (Larson and Wertz, Space Mission Analysis and Design).

- gamma: central angle from a satellite's ground point to the edge of its footprint
- gamma_street: half-width of the strip that one orbital plane covers without interruption
- phi: the lowest latitude that must be covered (lambda in the paper)
- co-rotating planes: neighbours whose satellites move the same way (both northward, for example)
- seam: the one place on each side of the Earth where neighbouring planes move in opposite directions
"""

import math
from typing import NamedTuple

from walkersim.constants import EARTH_RADIUS_EQUATOR_m, EARTH_RADIUS_POLE_m


class PlaneSpacing(NamedTuple):
    """The largest differences in ascending node that leave no gap, and the ratio to place planes with.

    `seam_ratio` is the counter-rotating spacing divided by the co-rotating one.
    """

    max_co_rotating: float
    max_counter_rotating: float
    seam_ratio: float


def earth_radius_at_latitude_m(latitude: float) -> float:
    """Return the radius of the WGS84 ellipsoid at a geodetic latitude, equation (5) of the paper.

    R_E(phi) = sqrt((a^4 cos^2 phi + b^4 sin^2 phi) / (a^2 cos^2 phi + b^2 sin^2 phi))
    """
    a, b = EARTH_RADIUS_EQUATOR_m, EARTH_RADIUS_POLE_m
    cos_squared = math.cos(latitude) ** 2
    sin_squared = math.sin(latitude) ** 2
    return math.sqrt((a**4 * cos_squared + b**4 * sin_squared) / (a**2 * cos_squared + b**2 * sin_squared))


def coverage_half_angle(orbit_height_m: float, min_latitude: float, min_elevation: float) -> float:
    """Return gamma, equation (1) of the paper.

    eta = arcsin(R_E cos(epsilon) / (a + h))        nadir angle at the satellite
    gamma = 90 degrees - epsilon - eta

    R_E is the Earth radius at the minimum latitude. The orbit height h counts from the equatorial radius a.
    """
    orbit_radius_m = EARTH_RADIUS_EQUATOR_m + orbit_height_m
    sin_nadir = earth_radius_at_latitude_m(min_latitude) / orbit_radius_m * math.cos(min_elevation)
    return math.pi / 2 - min_elevation - math.asin(sin_nadir)


def street_half_width(gamma: float, sats_per_plane: int) -> float:
    """Return gamma_street, equation (2) of the paper.

    cos(gamma_street) = cos(gamma) / cos(delta_theta / 2), with delta_theta = 2 pi / sats_per_plane
    """
    return math.acos(math.cos(gamma) / math.cos(math.pi / sats_per_plane))


def paper_spacing(gamma: float, gamma_street: float, min_latitude: float, inclination: float) -> PlaneSpacing:
    """Return the plane spacing of equations (3), (4) and (6) of the paper.

    Widths on the ground:   co-rotating = gamma + gamma_street,   counter-rotating = 2 gamma_street
    Half the circumference: C / 2 = pi (a / R_E) cos(phi)

    The paper divides C / 2 by the widths. Here, as in the MATLAB code, the widths are converted to
    differences in ascending node instead, by the factor R_E / (a cos(phi)), and pi is divided by those.

    An inclined track moves arcsin(tan(phi) / tan(i)) in longitude away from its node before it reaches phi.
    On one side of the Earth the two planes at the seam move apart by that, so the seam loses twice this
    amount (not in the paper).
    The seam ratio leaves this loss out, because the MATLAB code that places the planes does.
    """
    node_per_ground_angle = earth_radius_at_latitude_m(min_latitude) / (
        EARTH_RADIUS_EQUATOR_m * math.cos(min_latitude)
    )
    co_rotating_width = gamma + gamma_street
    counter_rotating_width = 2 * gamma_street
    # An orbit at 98 degrees is the mirror image of one at 82 degrees and drifts as much.
    drift = math.asin(math.tan(min_latitude) / abs(math.tan(inclination)))
    return PlaneSpacing(
        max_co_rotating=co_rotating_width * node_per_ground_angle,
        max_counter_rotating=counter_rotating_width * node_per_ground_angle - 2 * drift,
        seam_ratio=counter_rotating_width / co_rotating_width,
    )


def exact_spherical_spacing(gamma: float, gamma_street: float, min_latitude: float) -> PlaneSpacing:
    """Return the plane spacing for polar orbits on a sphere, without the small-angle steps of the paper.

    Take a polar plane at longitude 0. The points at latitude phi and longitude x lie at an angle d from
    it, with sin(d) = cos(phi) sin(x). Its street therefore reaches, at latitude phi, the longitude

        x_street = arcsin(sin(gamma_street) / cos(phi))

    Seam: the satellites of the two planes pass each other, so only the streets can be relied on:

        counter-rotating spacing = 2 x_street

    Co-rotating planes: the critical point P is where two successive footprints of the first plane meet
    on the edge of the street, at latitude phi and longitude x_street. Halfway between these two
    satellites, the first plane is at the argument of latitude u, the foot of the perpendicular from P:

        tan(u) = tan(phi) / cos(x_street)

    The neighbouring plane is staggered by half the in-plane spacing, so it has a satellite at u, which
    is at latitude u because the orbit is polar. P is covered if that satellite is at most gamma away.
    With y the longitude from P to the neighbouring plane, the spherical law of cosines gives

        cos(gamma) = sin(phi) sin(u) + cos(phi) cos(u) cos(y)
        co-rotating spacing = x_street + y

    The mirrored cases (descending halves, footprints of the second plane) give the same condition.
    At the equator u = 0 and both results equal the paper's.

    The minimum latitude is used as the latitude on the sphere, although it is geodetic (measured from the
    ellipsoid's normal). The direction from the Earth's centre is up to 0.19 degrees closer to the equator,
    which can change the count where a design only just closes. If streets or footprints reach over the
    pole, the arcsine and arccosine arguments pass 1 or -1 and are held there.
    """
    x_street = math.asin(min(1.0, math.sin(gamma_street) / math.cos(min_latitude)))
    u = math.atan2(math.sin(min_latitude), math.cos(min_latitude) * math.cos(x_street))
    cos_y = (math.cos(gamma) - math.sin(min_latitude) * math.sin(u)) / (math.cos(min_latitude) * math.cos(u))
    max_co_rotating = x_street + math.acos(max(-1.0, cos_y))
    max_counter_rotating = 2 * x_street
    return PlaneSpacing(max_co_rotating, max_counter_rotating, max_counter_rotating / max_co_rotating)
