"""How far apart the planes of a Walker Star may be: the street-of-coverage geometry.

All angles in this module are in radians, at the Earth's centre unless said otherwise. Symbols, as in section
II-A of the paper:

- gamma: from the centre of a footprint to its edge
- gamma_street: half-width of the strip that one orbital plane covers without interruption
- phi: the lowest latitude that must be covered (lambda in the paper)
- co-rotating planes: neighbours whose satellites move the same way (both northward, for example)
- seam: the one place on each side of the Earth where neighbouring planes move in opposite directions

A user at latitude phi is covered if a satellite is within gamma, so a user and a footprint can change places:
"the footprint of a user" is the part of the orbital sphere from which that user can be served. The rules
differ only in the footprint they take (`PlaneSpacingRule`) and in the geometry on the sphere:

- `ellipsoidal`: a circle that just fits inside the user's footprint on the WGS84 ellipsoid
  (`footprint_circle`), then exact spherical geometry. No user is promised more than there is, so a design
  that keeps to these spacings covers everything from phi to the pole.
- `spherical`: exact geometry on a sphere that has the Earth's radius at phi, with the geodetic latitude taken
  for the latitude on that sphere. This puts the user about 0.1 degrees too far north.
- `spherical_geocentric`: the same with the geocentric latitude. This puts the user about 0.1 degrees too far
  south, because it leaves out that the ellipsoid's vertical leans to the north.
- `linearised`: the published paper, equations (3) to (7). Widths on the ground are turned into differences in
  ascending node as if the parallel at phi were straight.
"""

import math
from typing import Literal, NamedTuple, get_args

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m, EARTH_RADIUS_POLE_m

PlaneSpacingRule = Literal["ellipsoidal", "spherical", "spherical_geocentric", "linearised"]
PLANE_SPACING_RULES: tuple[PlaneSpacingRule, ...] = get_args(PlaneSpacingRule)


class PlaneSpacing(NamedTuple):
    """The largest differences in ascending node that leave no gap. Both are 0 if there are none."""

    max_co_rotating: float
    max_counter_rotating: float
    """At the seam. Negative if inclined tracks drift so far apart that nothing closes the seam."""

    @property
    def seam_ratio(self) -> float:
        """The seam divided by the spacing between the other planes: the ratio to place planes with.

        It shares spare angle in proportion, so that a design with enough planes keeps to both limits.
        """
        if self.max_counter_rotating <= 0:
            return 0.0
        return self.max_counter_rotating / self.max_co_rotating


class FootprintCircle(NamedTuple):
    """A circle on the sphere: the latitude of its centre, and its radius gamma."""

    latitude: float
    radius: float


def designed_seam_ratio(
    orbit_height_m: float,
    inclination_deg: float,
    sats_per_plane: int,
    min_latitude_deg: float,
    min_elevation_deg: float,
) -> float:
    """Return the seam divided by the spacing of the other planes, by the rule `ellipsoidal`.

    `design_walker_star` designs with the same ratio. If the satellites of a plane are too far apart for an
    unbroken street, or the inclination leaves the seam open, there is no design, and the seam gets no width.
    """
    phi = math.radians(abs(min_latitude_deg))
    circle = footprint_circle(orbit_height_m, phi, math.radians(min_elevation_deg))
    gamma_street = street_half_width(circle.radius, sats_per_plane)
    spacing = spherical_spacing(circle.radius, gamma_street, circle.latitude, math.radians(inclination_deg))
    return spacing.seam_ratio


def latitude_nearest_equator_deg(latitude_range_deg: tuple[float, float]) -> float:
    """Return the latitude of a region where a Walker Star is hardest to close: 0 if it spans the equator.

    The planes are furthest apart at the equator, and the constellation is the same north and south of it.
    """
    south_deg, north_deg = latitude_range_deg
    return 0.0 if south_deg <= 0 <= north_deg else min(abs(south_deg), abs(north_deg))


def footprint_of(
    rule: PlaneSpacingRule, orbit_height_m: float, latitude: float, min_elevation: float
) -> FootprintCircle:
    """Return the circle that a rule takes for the footprint of a user at a geodetic latitude."""
    if rule == "ellipsoidal":
        return footprint_circle(orbit_height_m, latitude, min_elevation)
    gamma = coverage_half_angle(orbit_height_m, latitude, min_elevation)
    return FootprintCircle(
        geocentric_latitude(latitude) if rule == "spherical_geocentric" else latitude, gamma
    )


def footprint_circle(orbit_height_m: float, latitude: float, min_elevation: float) -> FootprintCircle:
    """Return a circle that just fits inside the footprint of a user on the WGS84 ellipsoid.

    Elevation counts from the ellipsoid's horizon, whose vertical points to the geodetic latitude, while
    satellites move about the Earth's centre. So the user sees further towards the pole than towards the
    equator, and the footprint is, to within 0.0001 degrees, a circle around a point between the user's
    geocentric and geodetic latitude. The centre is taken half-way between its northern and southern end,
    and the radius is the distance to the nearest point of its edge.

    A user further north has a footprint further north that is not smaller. Whatever covers the circles of
    this latitude on a sphere therefore covers everything north of it too.
    """
    orbit_radius_m = EARTH_RADIUS_EQUATOR_m + orbit_height_m
    earth_radius_m = earth_radius_at_latitude_m(latitude)
    geocentric = geocentric_latitude(latitude)
    # Axes: towards the Earth's axis of rotation (equatorial plane, meridian), east, and north pole.
    user_m = earth_radius_m * np.array([math.cos(geocentric), 0.0, math.sin(geocentric)])
    up = np.array([math.cos(latitude), 0.0, math.sin(latitude)])
    north = np.array([-math.sin(latitude), 0.0, math.cos(latitude)])
    east = np.array([0.0, 1.0, 0.0])

    # Lines of sight at the elevation limit, from north over east to south, up to the orbital sphere.
    azimuth = np.linspace(0, math.pi, 181)[:, np.newaxis]
    horizontal = np.cos(azimuth) * north + np.sin(azimuth) * east
    direction = math.cos(min_elevation) * horizontal + math.sin(min_elevation) * up
    along_m = direction @ user_m
    slant_range_m = np.sqrt(along_m**2 + orbit_radius_m**2 - earth_radius_m**2) - along_m
    edge = (user_m + slant_range_m[:, np.newaxis] * direction) / orbit_radius_m

    northern_end = math.atan2(edge[0, 2], edge[0, 0])
    southern_end = math.atan2(edge[-1, 2], edge[-1, 0])
    centre = (northern_end + southern_end) / 2
    towards_centre = np.array([math.cos(centre), 0.0, math.sin(centre)])
    return FootprintCircle(centre, math.acos(float((edge @ towards_centre).max())))


def coverage_half_angle(orbit_height_m: float, latitude: float, min_elevation: float) -> float:
    """Return gamma on a sphere that has the Earth's radius at `latitude`, equation (1) of the paper.

    eta = arcsin(R_E cos(epsilon) / (a + h))        nadir angle at the satellite
    gamma = 90 degrees - epsilon - eta

    The orbit height h counts from the equatorial radius a.
    """
    orbit_radius_m = EARTH_RADIUS_EQUATOR_m + orbit_height_m
    sin_nadir = earth_radius_at_latitude_m(latitude) / orbit_radius_m * math.cos(min_elevation)
    return math.pi / 2 - min_elevation - math.asin(sin_nadir)


def earth_radius_at_latitude_m(latitude: float) -> float:
    """Return the radius of the WGS84 ellipsoid at a geodetic latitude, equation (5) of the paper.

    R_E(phi) = sqrt((a^4 cos^2 phi + b^4 sin^2 phi) / (a^2 cos^2 phi + b^2 sin^2 phi))
    """
    a, b = EARTH_RADIUS_EQUATOR_m, EARTH_RADIUS_POLE_m
    cos_squared = math.cos(latitude) ** 2
    sin_squared = math.sin(latitude) ** 2
    return math.sqrt((a**4 * cos_squared + b**4 * sin_squared) / (a**2 * cos_squared + b**2 * sin_squared))


def geocentric_latitude(latitude: float) -> float:
    """Return the latitude seen from the Earth's centre: tan(geocentric) = (b / a)^2 tan(geodetic)."""
    squared_axis_ratio = (EARTH_RADIUS_POLE_m / EARTH_RADIUS_EQUATOR_m) ** 2
    return math.atan2(squared_axis_ratio * math.sin(latitude), math.cos(latitude))


def street_half_width(gamma: float, sats_per_plane: int) -> float:
    """Return gamma_street, equation (2) of the paper, or 0 if the footprints of a plane do not overlap.

    cos(gamma_street) = cos(gamma) / cos(delta_theta / 2), with delta_theta = 2 pi / sats_per_plane
    """
    if math.pi / sats_per_plane >= gamma:
        return 0.0
    return math.acos(math.cos(gamma) / math.cos(math.pi / sats_per_plane))


def spherical_spacing(
    gamma: float, gamma_street: float, min_latitude: float, inclination: float
) -> PlaneSpacing:
    """Return the largest spacings on a sphere, exactly, for every latitude from `min_latitude` to the pole.

    **Seam.** The satellites of the two planes pass each other, so only the streets can be relied on. A plane
    with ascending node 0 reaches west, on its ascending half, to the longitude x where a point at latitude
    phi is gamma_street away from the orbit:

        sin(x) = -(sin(gamma_street) - cos(i) sin(phi)) / (sin(i) cos(phi))

    The southbound neighbour is its mirror image, so the seam may be -2x wide. For a polar orbit that is
    2 arcsin(sin(gamma_street) / cos(phi)). Below 90 degrees the two tracks bow apart on one side of the
    Earth, by arcsin(tan(phi) / tan(i)) each, and towards each other on the other side; both sides share one
    pair of nodes, so the wide side decides. There, -2x is smallest where sin(phi) = cos(i) /
    sin(gamma_street). If that latitude lies north of phi, the seam must be measured there.

    **Co-rotating planes.** The critical point P is where two successive footprints of one plane meet on the
    edge of the street, at latitude phi. The neighbouring plane is staggered by half the satellite spacing, so
    it has a satellite at the same argument of latitude u as the foot of the perpendicular from P. The
    spacing is the one at which this satellite is gamma away from P. P can lie on the eastern edge of the
    western plane or on the western edge of the eastern one; for a polar orbit both give the same.
    """
    # An orbit at 98 degrees is the mirror image of one at 82 degrees.
    inclination = min(inclination, math.pi - inclination)
    if math.pi / 2 - inclination >= gamma_street:  # the streets do not reach the pole
        return PlaneSpacing(0.0, 0.0)

    sin_street, sin_i, cos_i = math.sin(gamma_street), math.sin(inclination), math.cos(inclination)
    seam_latitude = max(min_latitude, math.asin(cos_i / sin_street))
    sine = (sin_street - cos_i * math.sin(seam_latitude)) / (sin_i * math.cos(seam_latitude))
    return PlaneSpacing(
        max_co_rotating=min(
            _co_rotating_spacing(gamma, gamma_street, min_latitude, inclination, side) for side in (1, -1)
        ),
        max_counter_rotating=2 * math.asin(min(1.0, sine)),
    )


def _co_rotating_spacing(
    gamma: float, gamma_street: float, latitude: float, inclination: float, side: int
) -> float:
    """Return the spacing at which P (see `spherical_spacing`) is just covered by the neighbouring plane.

    `side` is 1 for P east of its own plane, whose node is at 0, and -1 for P west of it.
    """
    sin_i, cos_i = math.sin(inclination), math.cos(inclination)
    # P is gamma_street beside the orbit at the argument of latitude u.
    sin_u = (math.sin(latitude) + side * math.sin(gamma_street) * cos_i) / (math.cos(gamma_street) * sin_i)
    if sin_u >= 1:
        return math.pi  # the street covers this latitude all the way round
    cos_u = math.sqrt(1 - sin_u**2)
    on_track = np.array([cos_u, sin_u * cos_i, sin_u * sin_i])
    right_of_track = np.array([0.0, sin_i, -cos_i])
    point = math.cos(gamma_street) * on_track + side * math.sin(gamma_street) * right_of_track

    from_track_to_point = math.atan2(point[1], point[0]) - math.atan2(on_track[1], on_track[0])
    # Spherical law of cosines, for the neighbour's satellite: same latitude as `on_track`, gamma from P.
    cos_beyond_point = (math.cos(gamma) - point[2] * on_track[2]) / (
        math.hypot(point[0], point[1]) * math.hypot(on_track[0], on_track[1])
    )
    return side * from_track_to_point + math.acos(max(-1.0, cos_beyond_point))


def linearised_spacing(
    gamma: float, gamma_street: float, min_latitude: float, inclination: float
) -> PlaneSpacing:
    """Return the plane spacing of equations (3), (4) and (6) of the paper.

    Widths on the ground:   co-rotating = gamma + gamma_street,   counter-rotating = 2 gamma_street
    Half the circumference: C / 2 = pi (a / R_E) cos(phi)

    The paper divides C / 2 by the widths. Here the widths are converted to differences in ascending node
    instead, by the factor R_E / (a cos(phi)), and pi is divided by those.

    Not in the paper: for an inclined orbit the seam loses twice the drift arcsin(tan(phi) / tan(i)) of a
    track in longitude between the equator and phi.
    """
    node_per_ground_angle = earth_radius_at_latitude_m(min_latitude) / (
        EARTH_RADIUS_EQUATOR_m * math.cos(min_latitude)
    )
    drift = math.asin(math.tan(min_latitude) / abs(math.tan(inclination)))
    return PlaneSpacing(
        max_co_rotating=(gamma + gamma_street) * node_per_ground_angle,
        max_counter_rotating=2 * gamma_street * node_per_ground_angle - 2 * drift,
    )
