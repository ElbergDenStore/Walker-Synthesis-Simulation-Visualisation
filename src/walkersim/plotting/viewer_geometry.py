"""The shapes that the 3D viewer draws: orbital planes, footprints and circles on the Earth.

Everything here is NumPy only, in metres, in Earth-fixed axes at one instant: the globe stands still and a
position is `[x, y, z]` as in `walkersim.geodesy`. viewer_scene.py draws the shapes.
"""

import math

import numpy as np

from walkersim import _core
from walkersim.config import SimulationConfig
from walkersim.constants import (
    EARTH_FLATTENING,
    EARTH_GRAVITATIONAL_PARAMETER_m3_s2,
    EARTH_RADIUS_EQUATOR_m,
)
from walkersim.geodesy import geodetic_to_ecef
from walkersim.propagation import (
    kepler_propagator,
    sgp4_propagator,
    utc_epoch,
    walker_delta_orbits,
    walker_star_orbits,
)

POINTS_PER_ORBIT = 241
POINTS_PER_FOOTPRINT = 721  # still smooth in a close view of a coverage gap
POINTS_PER_LATITUDE_CIRCLE = 361


class ConstellationMotion:
    """Where the satellites of a configuration are, and the orbits they move on. Times are in seconds."""

    def __init__(self, config: SimulationConfig) -> None:
        """Set up the propagator that the configuration asks for."""
        constellation = config.constellation
        orbits = _orbits(config)
        if config.propagator == "sgp4":
            self.propagator = sgp4_propagator(orbits, config.start_time_utc)
        else:
            self.propagator = kepler_propagator(orbits, config.start_time_utc, config.frame)
        self.orbit_radius_m = EARTH_RADIUS_EQUATOR_m + constellation.orbit_height_m
        self.period_s = 2 * math.pi * math.sqrt(self.orbit_radius_m**3 / EARTH_GRAVITATIONAL_PARAMETER_m3_s2)
        self._sats_per_plane = constellation.sats_per_plane
        self._earth_frame = _core.EarthFrame(
            _core.EarthFrameModel[config.frame], utc_epoch(config.start_time_utc)
        )

    def satellites(self, time_s: float) -> np.ndarray:
        """Return the satellite positions `[satellite, xyz]`."""
        return self.propagator.positions_ecef(np.array([time_s]))[0]

    def orbit_rings(self, time_s: float) -> np.ndarray:
        """Return one closed line per orbital plane, `[plane, point, xyz]`, through its satellites.

        An orbit is a circle only in axes that do not turn with the Earth. Its track over the turning Earth
        does not close. The ring is therefore the inertial circle, placed over the Earth as it is turned at
        `time_s`.
        """
        times_s = time_s + np.linspace(0, self.period_s, POINTS_PER_ORBIT)
        first_sat_of_each_plane = slice(None, None, self._sats_per_plane)
        return self._paths_over_still_earth(time_s, times_s)[first_sat_of_each_plane]

    def flight_directions(self, time_s: float) -> np.ndarray:
        """Return the unit vector in which each satellite moves along its ring, `[satellite, xyz]`."""
        paths_m = self._paths_over_still_earth(time_s, np.array([time_s, time_s + 1.0]))
        steps_m = paths_m[:, 1] - paths_m[:, 0]
        return steps_m / np.linalg.norm(steps_m, axis=-1, keepdims=True)

    def inertial_to_ecef(self, time_s: float) -> np.ndarray:
        """Return the 3 x 3 matrix from inertial to Earth-fixed axes."""
        return np.asarray(_core.inertial_to_ecef(self._earth_frame, time_s))

    def _paths_over_still_earth(self, still_time_s: float, times_s: np.ndarray) -> np.ndarray:
        """Return the satellite paths `[satellite, time, xyz]` over an Earth that stops at `still_time_s`."""
        positions_m = self.propagator.positions_ecef(times_s)
        inertial_to_still_earth = self.inertial_to_ecef(still_time_s)
        paths_m = np.empty_like(positions_m)
        for step, time_s in enumerate(times_s):
            ecef_to_still_earth = inertial_to_still_earth @ self.inertial_to_ecef(time_s).T
            paths_m[step] = positions_m[step] @ ecef_to_still_earth.T
        return paths_m.swapaxes(0, 1)


def footprint_outlines(
    satellite_positions_m: np.ndarray, min_elevation_deg: float, flattening: float = EARTH_FLATTENING
) -> np.ndarray:
    """Return the closed line around each satellite's footprint, `[satellite, point, xyz]`.

    From a point on the line the satellite is seen at exactly `min_elevation_deg` above the WGS84 horizon,
    the rule that the coverage simulation uses. So a user is inside the line exactly when it is covered. The
    line follows from the Earth central angle between satellite and ground point, which is found by
    bisection for each direction. On a sphere (`flattening=0`) that angle is
    `walkersim.link.geometry.earth_central_angle_deg`.
    """
    orbit_radii_m = np.linalg.norm(satellite_positions_m, axis=-1, keepdims=True)
    down_track, cross_track = _perpendicular_axes(satellite_positions_m / orbit_radii_m)
    bearing = np.linspace(0, 2 * np.pi, POINTS_PER_FOOTPRINT)[:, np.newaxis]
    # [satellite, point, xyz]: from below the satellite, the horizontal direction of each outline point
    outward = np.cos(bearing) * down_track[:, np.newaxis] + np.sin(bearing) * cross_track[:, np.newaxis]
    satellites_m = satellite_positions_m[:, np.newaxis]
    below_satellite = satellites_m / orbit_radii_m[:, np.newaxis]

    def ground_points(central_angle_rad: np.ndarray) -> np.ndarray:
        directions = np.cos(central_angle_rad) * below_satellite + np.sin(central_angle_rad) * outward
        return directions * _surface_radius_m(directions, flattening)

    # The elevation falls from 90 degrees below the satellite to 0 at the horizon. One more degree makes
    # sure that the horizon of the flattened Earth is included.
    horizon_rad = np.arccos(EARTH_RADIUS_EQUATOR_m * (1 - flattening) / orbit_radii_m) + np.radians(1)
    covered = np.zeros((*outward.shape[:2], 1))
    not_covered = np.broadcast_to(horizon_rad[:, np.newaxis], covered.shape)
    for _ in range(50):
        middle = (covered + not_covered) / 2
        elevation_deg = _elevation_deg(ground_points(middle), satellites_m, flattening)
        is_covered = elevation_deg >= min_elevation_deg
        covered = np.where(is_covered, middle, covered)
        not_covered = np.where(is_covered, not_covered, middle)
    return ground_points(covered)


def latitude_circle(latitude_deg: float) -> np.ndarray:
    """Return the circle of one latitude on the ground, `[point, xyz]`."""
    return geodetic_to_ecef(latitude_deg, np.linspace(-180, 180, POINTS_PER_LATITUDE_CIRCLE))


def _orbits(config: SimulationConfig) -> list[_core.CircularOrbit]:
    constellation = config.constellation
    shape = (
        constellation.orbit_height_m,
        constellation.inclination_deg,
        constellation.num_planes,
        constellation.sats_per_plane,
    )
    if constellation.kind == "delta":
        return walker_delta_orbits(*shape, phasing=int(constellation.phasing))
    return walker_star_orbits(*shape, config.min_elevation_deg, min(config.latitude_range_deg))


def _perpendicular_axes(directions: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return two unit vectors `[satellite, xyz]` at right angles to each direction and to each other."""
    is_near_pole = np.abs(directions[:, 2:]) > 0.9
    not_parallel = np.where(is_near_pole, [1.0, 0.0, 0.0], [0.0, 0.0, 1.0])
    first = np.cross(not_parallel, directions)
    first /= np.linalg.norm(first, axis=-1, keepdims=True)
    return first, np.cross(directions, first)


def _surface_radius_m(directions: np.ndarray, flattening: float) -> np.ndarray:
    """Return the distance `[..., 1]` from the Earth's centre to its surface along unit vectors."""
    stretched = directions / np.array([1, 1, 1 - flattening])
    return EARTH_RADIUS_EQUATOR_m / np.linalg.norm(stretched, axis=-1, keepdims=True)


def _elevation_deg(ground_m: np.ndarray, satellites_m: np.ndarray, flattening: float) -> np.ndarray:
    """Return the angle `[..., 1]` of the satellites above the horizon plane at each ground point."""
    up = ground_m / np.array([1, 1, (1 - flattening) ** 2])
    up /= np.linalg.norm(up, axis=-1, keepdims=True)
    line_of_sight = satellites_m - ground_m
    line_of_sight /= np.linalg.norm(line_of_sight, axis=-1, keepdims=True)
    return np.degrees(np.arcsin(np.sum(up * line_of_sight, axis=-1, keepdims=True)))
