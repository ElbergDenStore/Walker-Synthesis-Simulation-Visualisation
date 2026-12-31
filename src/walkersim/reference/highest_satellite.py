"""How high the highest satellite stands above a point, or the k-th highest: the readable twin of
physics/highest_satellite.cpp."""

import numpy as np

from walkersim.reference.geodesy import geodetic_to_ecef


def highest_satellite(
    orbit_radius_m: float, now: np.ndarray, later: np.ndarray, points: np.ndarray, rank: int = 1
) -> np.ndarray:
    """Return the sine of the elevation of the highest satellite, `[point]`.

    `points` are `[point, (latitude, longitude, phase)]` in radians. The satellites move on circles, and the
    phase t says how far: satellite s is in the direction

        now[s] cos t + later[s] sin t

    from the Earth's centre, where `now` and `later` are unit vectors `[xyz, satellite]` a quarter of an orbit
    apart. With the point x on the WGS84 ellipsoid, its vertical u and the line of sight l from x to the
    satellite, sin(elevation) = u . l / |l|.

    `rank` k asks for the k-th highest satellite instead of the highest. Satellites at the same elevation each
    count. If there are fewer than k, the missing ones count as standing straight below.
    """
    latitude, longitude, phase = points.T
    up = np.stack(
        [np.cos(latitude) * np.cos(longitude), np.cos(latitude) * np.sin(longitude), np.sin(latitude)], axis=1
    )
    point_m = geodetic_to_ecef(np.degrees(latitude), np.degrees(longitude), 0.0)

    direction = np.cos(phase)[:, None, None] * now + np.sin(phase)[:, None, None] * later
    sight_m = orbit_radius_m * direction - point_m[:, :, None]  # [point, xyz, satellite]
    sin_elevation = np.sum(up[:, :, None] * sight_m, axis=1) / np.linalg.norm(sight_m, axis=1)
    missing = np.full((len(points), max(rank - now.shape[1], 0)), -1.0)
    from_the_highest = -np.sort(-np.concatenate([sin_elevation, missing], axis=1), axis=1)
    return from_the_highest[:, rank - 1]
