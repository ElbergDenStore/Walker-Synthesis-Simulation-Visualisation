"""Coverage by several satellites at once, by brute force: written for the tests, with nothing of the package.

Orbits from the definition of a Walker Delta, places on WGS84 from the textbook formulas, elevations from the
local vertical, and the lowest elevation of the k-th highest satellite from many points and a search around
the worst of them. Angles are in radians, longitudes in axes that do not turn with the Earth.
"""

from dataclasses import dataclass

import numpy as np

EQUATOR_m = 6378137.0
E2 = 0.0066943799901413165
"""Squared eccentricity of WGS84."""


@dataclass(frozen=True)
class Delta:
    """A Walker Delta."""

    orbit_height_m: float
    inclination_deg: float
    num_planes: int
    sats_per_plane: int
    phasing: int

    def elevations(self, points: np.ndarray) -> np.ndarray:
        """Return the elevation of every satellite, `[point, satellite]`, at `[point, (latitude, longitude,
        phase)]`."""
        latitude, longitude, phase = (axis[:, None] for axis in points.T)
        plane, slot = np.divmod(np.arange(self.num_planes * self.sats_per_plane), self.sats_per_plane)
        node = 2 * np.pi * plane / self.num_planes
        along = 2 * np.pi * (slot / self.sats_per_plane + self.phasing * plane / plane.size) + phase
        tilt, radius_m = np.radians(self.inclination_deg), EQUATOR_m + self.orbit_height_m
        satellite_m = radius_m * np.array(
            [
                np.cos(node) * np.cos(along) - np.sin(node) * np.sin(along) * np.cos(tilt),
                np.sin(node) * np.cos(along) + np.cos(node) * np.sin(along) * np.cos(tilt),
                np.sin(along) * np.sin(tilt),
            ]
        )
        normal_m = EQUATOR_m / np.sqrt(1 - E2 * np.sin(latitude) ** 2)
        up = np.array(
            [np.cos(latitude) * np.cos(longitude), np.cos(latitude) * np.sin(longitude), np.sin(latitude)]
        )
        sight_m = satellite_m - normal_m * up * np.array([1, 1, 1 - E2])[:, None, None]
        height_m = (sight_m * up).sum(axis=0)
        # The angle from two lengths keeps all its digits, also straight above.
        return np.arctan2(height_m, np.linalg.norm(sight_m - height_m * up, axis=0))

    def elevation_of_rank(self, points: np.ndarray, rank: int) -> np.ndarray:
        """Return the elevation of the satellite of a rank, 1 for the highest, `[point]`."""
        return np.sort(self.elevations(points), axis=1)[:, -rank]


def lowest_elevation(
    delta: Delta, band_deg: tuple[float, float], rank: int, num_points: int = 30_000, num_starts: int = 60
) -> tuple[float, np.ndarray]:
    """Return the lowest elevation of the satellite of a rank that a search meets in a band, in degrees, and
    its point. The true lowest one is at most as high."""
    random = np.random.default_rng(0)
    first = np.array([np.radians(band_deg[0]), 0.0, 0.0])
    last = np.array([np.radians(band_deg[1]), 2 * np.pi, 2 * np.pi / delta.sats_per_plane])
    points = random.uniform(first, last, (num_points, 3))
    points[: num_points // 5, 0], points[num_points // 5 : num_points // 3, 0] = first[0], last[0]
    elevation = np.concatenate(
        [delta.elevation_of_rank(part, rank) for part in np.array_split(points, num_points // 5_000)]
    )
    best = points[np.argsort(elevation)[:num_starts]]

    # Around each of the worst points: random steps, shorter and shorter, from the lowest point so far.
    lowest = delta.elevation_of_rank(best, rank)
    for step in 0.05 * 0.82 ** np.arange(60):
        moved = best[:, None] + step * random.normal(size=(num_starts, 12, 3))
        moved[..., 0] = np.clip(moved[..., 0], first[0], last[0])
        found = delta.elevation_of_rank(moved.reshape(-1, 3), rank).reshape(num_starts, -1)
        choice = found.argmin(axis=1)
        is_lower = found.min(axis=1) < lowest
        best[is_lower] = moved[np.arange(num_starts), choice][is_lower]
        lowest = np.minimum(lowest, found.min(axis=1))
    return float(np.degrees(lowest.min())), best[lowest.argmin()]
