"""The worst point of `worst_point.py` against a dense grid of users, on random constellations and times.

The grid uses the readable twin of the simulation kernel (`walkersim.reference.visibility`), which shares no
code with the search: users 0.5 degrees apart over the whole zone, then ever closer around the lowest
places, down to 0.00005 degrees.
"""

from pathlib import Path

import numpy as np

from walkersim.certification.exact_search import design_columns, write_rows
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement, mean_motion_rad_s
from walkersim.exact_coverage.margin import MarginGeometry
from walkersim.exact_coverage.worst_point import Pattern, find_worst_point
from walkersim.propagation import kepler_propagator
from walkersim.reference.visibility import look_angles

COARSE_STEP_deg = 0.5
REFINED_WIDTHS_deg = (0.5, 0.05, 0.005, 0.0005)
"""Half the width of the 21 by 21 users around the lowest place so far, step after step."""
NUM_PLACES_REFINED = 20


def compare(num_cases: int, seed: int, path: Path) -> None:
    """Write one row per random case with the worst elevation from both methods."""
    random = np.random.default_rng(seed)
    rows = []
    for _ in range(num_cases):
        design = random_design(random)
        south_deg = random.uniform(-60, 60)
        latitude_range_deg = (south_deg, south_deg + random.uniform(5, 28))
        zone = ZoneRequirement(latitude_range_deg, random.uniform(10, 30))
        seconds = random.uniform(0, 5000)
        exact_deg = worst_elevation_deg(design, zone, seconds)
        brute_deg = worst_elevation_by_grid_deg(design, zone, seconds)
        rows.append(
            {
                **design_columns(design),
                "south_deg": f"{latitude_range_deg[0]:.3f}",
                "north_deg": f"{latitude_range_deg[1]:.3f}",
                "seconds_since_start": f"{seconds:.1f}",
                "worst_elevation_exact_deg": f"{exact_deg:.6f}",
                "worst_elevation_grid_deg": f"{brute_deg:.6f}",
                "grid_minus_exact_deg": f"{brute_deg - exact_deg:.6f}",
            }
        )
    write_rows(path, rows)


def random_design(random: np.random.Generator) -> Design:
    """Return a delta of 40 to 150 satellites."""
    num_planes = int(random.integers(4, 13))
    return Design(
        "delta",
        orbit_height_m=random.uniform(500e3, 1200e3),
        inclination_deg=random.uniform(50, 90),
        num_planes=num_planes,
        sats_per_plane=int(random.integers(40, 151)) // num_planes,
        phasing=int(random.integers(0, num_planes)),
    )


def worst_elevation_deg(design: Design, zone: ZoneRequirement, seconds: float) -> float:
    """Return the elevation of the highest satellite at the worst point of the zone at one time.

    Both functions return 0 if the worst point has no satellite above the horizon; the margin goes no lower.
    """
    pattern = Pattern(design.orbits(zone), zone.inertial_to_earth)
    geometry = MarginGeometry(pattern.orbit_radius_m, zone.min_elevation_deg, zone.latitude_range_deg)
    phase = seconds * mean_motion_rad_s(pattern.orbit_radius_m)
    south_deg, north_deg = zone.latitude_range_deg
    worst = find_worst_point(
        pattern,
        geometry,
        (np.radians(south_deg), np.radians(north_deg)),
        (0.0, 2 * np.pi),
        (phase, phase),
        tolerance=np.radians(1e-4),
    )
    sine = pattern.highest_satellite(np.array([[worst.latitude, worst.longitude, worst.phase]]))
    return max(float(np.degrees(np.arcsin(sine[0]))), 0.0)


def worst_elevation_by_grid_deg(design: Design, zone: ZoneRequirement, seconds: float) -> float:
    """Return the same from a dense grid of users, refined around the lowest places."""
    propagator = kepler_propagator(design.orbits(zone), zone.start_time_utc, zone.earth_frame)
    satellites_m = propagator.positions_ecef(np.array([seconds]))
    south_deg, north_deg = zone.latitude_range_deg

    num_latitudes = int(np.ceil((north_deg - south_deg) / COARSE_STEP_deg)) + 1
    latitude_deg, longitude_deg = _mesh(
        np.linspace(south_deg, north_deg, num_latitudes), np.arange(-180, 180, COARSE_STEP_deg)
    )
    elevation_deg = _highest_elevation_deg(satellites_m, latitude_deg, longitude_deg)
    lowest = float(elevation_deg.min())
    for place in np.argsort(elevation_deg)[:NUM_PLACES_REFINED]:
        lowest = min(lowest, _refine(satellites_m, zone, latitude_deg[place], longitude_deg[place]))
    return max(lowest, 0.0)


def _refine(
    satellites_m: np.ndarray, zone: ZoneRequirement, latitude_deg: float, longitude_deg: float
) -> float:
    """Follow the lowest elevation down from one place on ever finer grids."""
    for half_width_deg in REFINED_WIDTHS_deg:
        offsets_deg = np.linspace(-half_width_deg, half_width_deg, 21)
        users = _mesh(
            np.clip(latitude_deg + offsets_deg, *zone.latitude_range_deg), longitude_deg + offsets_deg
        )
        elevation_deg = _highest_elevation_deg(satellites_m, *users)
        best = elevation_deg.argmin()
        latitude_deg, longitude_deg = users[0][best], users[1][best]
    return float(elevation_deg[best])


def _mesh(latitudes_deg: np.ndarray, longitudes_deg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    grid = np.meshgrid(latitudes_deg, longitudes_deg, indexing="ij")
    return grid[0].ravel(), grid[1].ravel()


def _highest_elevation_deg(
    satellites_m: np.ndarray, latitude_deg: np.ndarray, longitude_deg: np.ndarray
) -> np.ndarray:
    elevation_deg, _, _ = look_angles(satellites_m, latitude_deg, longitude_deg)
    return elevation_deg[:, 0, :].max(axis=1)
