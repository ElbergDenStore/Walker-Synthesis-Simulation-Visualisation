"""The smallest Stars whose angles are all open, checked again without the exact check.

Nothing here but the file reader comes from the package: the orbits, the ellipsoid and the elevation are
written out once more, and the worst place is looked for with random places and times that then sink to where
the highest satellite stands lowest. This cannot prove that a design covers, but it would find a real gap.
"""

from pathlib import Path

import numpy as np
import pytest

from walkersim.certification.exact_search import read_rows

LIMITS = Path(__file__).parents[2] / "data/reviewer_experiments/elevation_limits"
EQUATOR_m, POLE_m = 6378137.0, 6356752.314245
SOUTH, NORTH = np.radians([54 + 35 / 60, 83 + 40 / 60])
MIN_ELEVATION_deg = 20.0


def unit_vectors(longitude: np.ndarray, latitude: np.ndarray) -> np.ndarray:
    return np.stack(
        [np.cos(latitude) * np.cos(longitude), np.cos(latitude) * np.sin(longitude), np.sin(latitude)],
        axis=-1,
    )


def satellites_m(row: dict[str, str], phase: np.ndarray) -> np.ndarray:
    """Return positions `[phase, satellite, xyz]`, by the formula for a satellite's latitude and longitude."""
    planes, sats = int(row["best_num_planes"]), int(row["best_sats_per_plane"])
    spacing, inclination = np.radians(
        [float(row["best_plane_spacing_deg"]), float(row["best_inclination_deg"])]
    )
    plane, slot = np.divmod(np.arange(planes * sats), sats)
    along = phase[:, None] + 2 * np.pi / sats * (slot + plane * float(row["best_phasing"]) / planes)
    latitude = np.arcsin(np.sin(inclination) * np.sin(along))
    longitude = plane * spacing + np.arctan2(np.cos(inclination) * np.sin(along), np.cos(along))
    return (EQUATOR_m + float(row["orbit_height_km"]) * 1e3) * unit_vectors(longitude, latitude)


def highest_elevation_deg(row: dict[str, str], places: np.ndarray) -> np.ndarray:
    """Return the elevation of the highest satellite for `[place, (latitude, longitude, phase)]`."""
    latitude, longitude, phase = places.T
    # The place with the vertical u: (a^2 u_x, a^2 u_y, b^2 u_z) / |(a u_x, a u_y, b u_z)|.
    up = unit_vectors(longitude, latitude)
    axes_m = np.array([EQUATOR_m, EQUATOR_m, POLE_m])
    ground_m = axes_m**2 * up / np.linalg.norm(axes_m * up, axis=1, keepdims=True)
    to_satellite = satellites_m(row, phase) - ground_m[:, None]
    to_satellite /= np.linalg.norm(to_satellite, axis=2, keepdims=True)
    return np.degrees(np.arcsin(np.einsum("psx,px->ps", to_satellite, up))).max(axis=1)


def lowest_elevation_deg(row: dict[str, str], random: np.random.Generator) -> float:
    """Return the lowest elevation of the highest satellite that a search from many random starts meets."""
    first = np.array([SOUTH, 0, 0])
    last = np.array([NORTH, 2 * np.pi, 2 * np.pi / int(row["best_sats_per_plane"])])
    places = first + random.random((20_000, 3)) * (last - first)
    places[::4, 0], places[1::4, 0] = SOUTH, NORTH
    elevation_deg = np.concatenate([highest_elevation_deg(row, some) for some in np.split(places, 20)])
    lowest = elevation_deg.argsort()[:40]
    places, elevation_deg = places[lowest], elevation_deg[lowest]
    for step in np.radians(1.0) * 0.6 ** np.arange(18):
        tries = places[:, None] + step * random.normal(size=(len(places), 20, 3)) * [1, 3, 1]
        tries[..., 0] = np.clip(tries[..., 0], SOUTH, NORTH)
        tried_deg = highest_elevation_deg(row, tries.reshape(-1, 3)).reshape(len(places), 20)
        best = tried_deg.argmin(axis=1)
        is_lower = tried_deg.min(axis=1) < elevation_deg
        places = np.where(is_lower[:, None], tries[np.arange(len(places)), best], places)
        elevation_deg = np.minimum(elevation_deg, tried_deg.min(axis=1))
    return float(elevation_deg.min())


@pytest.mark.parametrize("family", ["near_polar", "polar"])
def test_the_smallest_stars_cover_by_another_program(family: str) -> None:
    random = np.random.default_rng(41)
    rows = read_rows(LIMITS / f"smallest_{family}_star_20deg.csv")
    assert len(rows) == 71
    for row in rows[::7]:
        assert lowest_elevation_deg(row, random) >= MIN_ELEVATION_deg, row["orbit_height_km"]


def test_the_other_program_finds_the_gap_of_a_star_that_is_too_low() -> None:
    """The 1060 km design covers with 0.09 degrees to spare, which 30 km less height uses up."""
    (row,) = (
        row for row in read_rows(LIMITS / "smallest_polar_star_20deg.csv") if row["orbit_height_km"] == "1060"
    )
    random = np.random.default_rng(41)
    assert lowest_elevation_deg({**row, "orbit_height_km": "1030"}, random) < MIN_ELEVATION_deg


@pytest.mark.parametrize("limit_deg", [20])
def test_each_freedom_can_only_make_the_star_smaller(limit_deg: int) -> None:
    half_stagger, polar, near_polar = (
        [
            int(row["smallest_num_sats"])
            for row in read_rows(LIMITS / f"smallest_{family}star_{limit_deg}deg.csv")
        ]
        for family in ("", "polar_", "near_polar_")
    )
    assert len(half_stagger) == 71
    assert all(a >= b >= c for a, b, c in zip(half_stagger, polar, near_polar, strict=True))
