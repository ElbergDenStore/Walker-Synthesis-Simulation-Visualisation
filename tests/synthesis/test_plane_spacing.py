"""The plane spacings, checked against footprints on a sphere and against the coverage kernel."""

import math
from datetime import UTC, datetime

import numpy as np
import pytest

from walkersim.constants import EARTH_GRAVITATIONAL_PARAMETER_m3_s2
from walkersim.coverage import simulate_coverage
from walkersim.propagation import CircularOrbit, kepler_propagator, walker_star_orbits_with_seam
from walkersim.synthesis.analytical import WalkerStarDesign, design_walker_star
from walkersim.synthesis.plane_spacing import (
    coverage_half_angle,
    designed_seam_ratio,
    footprint_circle,
    geocentric_latitude,
    latitude_nearest_equator_deg,
    linearised_spacing,
    spherical_spacing,
    street_half_width,
)

NORDIC_LATITUDE_deg = 54 + 35 / 60
POLAR = math.pi / 2

# gamma (degrees), satellites per plane, minimum latitude (degrees)
GEOMETRIES = [(17.895, 12, 54.583), (17.895, 13, 54.583), (10, 22, 30), (12, 17, 0), (25, 9, 60)]


def sat_directions(argument: np.ndarray, inclination: float, node: float) -> np.ndarray:
    """Return unit vectors `[xyz, ...]` of satellites at an argument of latitude."""
    east = np.sin(argument) * math.cos(inclination)
    return np.array(
        [
            np.cos(argument) * math.cos(node) - east * math.sin(node),
            np.cos(argument) * math.sin(node) + east * math.cos(node),
            np.sin(argument) * math.sin(inclination),
        ]
    )


def smallest_coverage_margin(gamma, sats_per_plane, latitude, node_difference, inclination=POLAR):
    """Return the smallest margin (radians) to the footprint edge between two co-rotating planes.

    Looks along the parallel at `latitude`, at all longitudes between the northbound tracks and at all times
    in one in-plane spacing. The planes are staggered by half a spacing. Negative means a gap. The search
    zooms in on the worst place and time, because the last gap to close is a single point.
    """
    drift = math.asin(math.tan(latitude) / math.tan(inclination))
    in_plane_spacing = 2 * math.pi / sats_per_plane
    time_centre, time_reach = in_plane_spacing / 2, in_plane_spacing / 2
    longitude_centre, longitude_reach = node_difference / 2, node_difference / 2
    for _ in range(6):
        times = np.linspace(time_centre - time_reach, time_centre + time_reach, 201)[:, None]
        longitudes = np.linspace(
            max(0, longitude_centre - longitude_reach),
            min(node_difference, longitude_centre + longitude_reach),
            201,
        )
        points = np.array(
            [
                math.cos(latitude) * np.cos(longitudes + drift),
                math.cos(latitude) * np.sin(longitudes + drift),
                np.full(201, math.sin(latitude)),
            ]
        )
        cos_distance = np.full((201, 201), -1.0)
        for plane in range(2):
            for sat in range(sats_per_plane):
                argument = times + (sat + plane / 2) * in_plane_spacing
                sats = sat_directions(argument[:, 0], inclination, plane * node_difference)
                cos_distance = np.maximum(cos_distance, sats.T @ points)
        margin = gamma - np.arccos(np.clip(cos_distance, -1, 1))
        time_index, longitude_index = np.unravel_index(margin.argmin(), margin.shape)
        time_centre, longitude_centre = times[time_index, 0], longitudes[longitude_index]
        time_reach, longitude_reach = time_reach / 20, longitude_reach / 20
    return margin.min()


@pytest.mark.parametrize("inclination_deg", [90, 86, 94])
@pytest.mark.parametrize(("gamma_deg", "sats_per_plane", "latitude_deg"), GEOMETRIES)
def test_co_rotating_spacing_just_closes_the_gap(gamma_deg, sats_per_plane, latitude_deg, inclination_deg):
    gamma, latitude, inclination = map(math.radians, (gamma_deg, latitude_deg, inclination_deg))
    spacing = spherical_spacing(gamma, street_half_width(gamma, sats_per_plane), latitude, inclination)

    def margin_at(node_difference, at_latitude=latitude):
        return smallest_coverage_margin(gamma, sats_per_plane, at_latitude, node_difference, inclination)

    step = math.radians(0.05)
    assert margin_at(spacing.max_co_rotating) == pytest.approx(0, abs=1e-6)
    assert margin_at(spacing.max_co_rotating - step) > 1e-5
    assert margin_at(spacing.max_co_rotating + step) < -1e-5
    for degrees_higher in (1, 5, 15):
        assert margin_at(spacing.max_co_rotating, latitude + math.radians(degrees_higher)) > 0


@pytest.mark.parametrize("inclination_deg", [90, 89, 86, 83, 95])
@pytest.mark.parametrize(("gamma_deg", "sats_per_plane", "latitude_deg"), GEOMETRIES)
def test_the_streets_meet_at_the_seam(gamma_deg, sats_per_plane, latitude_deg, inclination_deg):
    """The middle of the seam lies in the northbound street at every latitude, and once on its edge."""
    gamma, latitude, inclination = map(math.radians, (gamma_deg, latitude_deg, inclination_deg))
    gamma_street = street_half_width(gamma, sats_per_plane)
    seam = spherical_spacing(gamma, gamma_street, latitude, inclination).max_counter_rotating
    if abs(POLAR - inclination) >= gamma_street:
        assert seam == 0
        return

    # The wide side of the Earth: west of a northbound orbit that leans east, or its mirror image.
    leaning_east = min(inclination, math.pi - inclination)
    phi = np.linspace(latitude, POLAR, 20_001)
    middle = np.array([np.cos(phi) * math.cos(seam / 2), -np.cos(phi) * math.sin(seam / 2), np.sin(phi)])
    orbit_normal = np.array([0, -math.sin(leaning_east), math.cos(leaning_east)])
    angle_to_plane = np.arcsin(orbit_normal @ middle)
    assert angle_to_plane.max() == pytest.approx(gamma_street, abs=1e-6)


def test_the_streets_of_an_inclined_star_part_fastest_between_equator_and_pole():
    """At 86 degrees the narrowest place of the seam is north of 20 degrees, so nothing changes below it."""
    gamma = math.radians(12)
    gamma_street = street_half_width(gamma, 20)
    inclination = math.radians(86)
    worst_latitude_deg = math.degrees(math.asin(math.cos(inclination) / math.sin(gamma_street)))
    assert 20 < worst_latitude_deg < 60
    seams = [
        spherical_spacing(gamma, gamma_street, math.radians(latitude_deg), inclination).max_counter_rotating
        for latitude_deg in (0, 20, 60)
    ]
    assert seams[0] == seams[1] < seams[2]


def test_exact_spacing_equals_the_paper_at_the_equator():
    gamma = math.radians(17)
    gamma_street = street_half_width(gamma, 13)
    exact = spherical_spacing(gamma, gamma_street, 0.0, POLAR)
    paper = linearised_spacing(gamma, gamma_street, 0.0, POLAR)
    assert exact == pytest.approx(paper, abs=1e-12)


@pytest.mark.parametrize("orbit_height_m", [300e3, 1000e3, 8000e3])
@pytest.mark.parametrize("min_elevation_deg", [0, 20, 60])
def test_a_user_further_north_has_a_footprint_further_north_that_is_not_smaller(
    orbit_height_m, min_elevation_deg
):
    circles = [
        footprint_circle(orbit_height_m, latitude, math.radians(min_elevation_deg))
        for latitude in np.radians(np.linspace(0, 89.9, 300))
    ]
    assert np.all(np.diff([circle.latitude for circle in circles]) > 0)
    assert np.all(np.diff([circle.radius for circle in circles]) > 0)


@pytest.mark.parametrize("orbit_height_m", [500e3, 1200e3])
def test_the_footprint_lies_between_geocentric_and_geodetic_latitude(orbit_height_m):
    latitude, min_elevation = math.radians(NORDIC_LATITUDE_deg), math.radians(20)
    circle = footprint_circle(orbit_height_m, latitude, min_elevation)
    assert geocentric_latitude(latitude) < circle.latitude < latitude
    on_sphere = coverage_half_angle(orbit_height_m, latitude, min_elevation)
    assert circle.radius == pytest.approx(on_sphere, abs=math.radians(0.0003))


def test_the_worst_latitude_of_a_region():
    assert latitude_nearest_equator_deg((54.6, 83.7)) == 54.6
    assert latitude_nearest_equator_deg((-83.7, -54.6)) == 54.6
    assert latitude_nearest_equator_deg((-10, 60)) == 0


def num_gaps(
    orbits: list[CircularOrbit], sats_per_plane: int, latitudes_deg: np.ndarray, step_deg: float
) -> int:
    """Count the uncovered samples of the kernel on parallels all round the Earth, in steps of `step_deg`.

    The pattern repeats once a satellite has moved to the place of the next one, so that time is enough.
    """
    longitudes_deg = np.arange(-180, 180, step_deg)
    latitude_deg, longitude_deg = np.meshgrid(latitudes_deg, longitudes_deg, indexing="ij")
    mean_motion_deg_s = math.degrees(math.sqrt(EARTH_GRAVITATIONAL_PARAMETER_m3_s2 / orbits[0].radius_m ** 3))
    times_s = np.arange(0, 360 / sats_per_plane, step_deg) / mean_motion_deg_s
    propagator = kepler_propagator(orbits, datetime(2025, 6, 1, tzinfo=UTC), "sidereal_rotation")
    coverage = simulate_coverage(propagator, latitude_deg.ravel(), longitude_deg.ravel(), times_s, 20.0)
    return round(float((1 - coverage.coverage_probability_pct / 100).sum()) * len(times_s))


def gaps_to_the_pole(design: WalkerStarDesign, seam_ratio: float) -> int:
    """Count gaps of a design, placed with any seam ratio, from its lowest latitude northwards."""
    size = (design.orbit_height_m, design.inclination_deg, design.num_planes, design.sats_per_plane)
    orbits = walker_star_orbits_with_seam(*size, seam_ratio)
    latitudes_deg = np.append(np.arange(design.min_latitude_deg, 90, 1.0), 90)
    return num_gaps(orbits, design.sats_per_plane, latitudes_deg, step_deg=0.5)


@pytest.mark.parametrize("inclination_deg", [90, 88, 87, 86, 85, 94])
@pytest.mark.parametrize("orbit_height_km", [500, 1000, 1200])
def test_a_design_covers_as_it_is_placed(orbit_height_km, inclination_deg):
    design = design_walker_star(orbit_height_km * 1e3, NORDIC_LATITUDE_deg, 20, inclination_deg)
    ratio = designed_seam_ratio(
        orbit_height_km * 1e3, inclination_deg, design.sats_per_plane, NORDIC_LATITUDE_deg, 20
    )
    assert ratio == design.seam_ratio
    assert gaps_to_the_pole(design, ratio) == 0


@pytest.mark.parametrize("orbit_height_km", [500, 1000, 1200])
def test_a_seam_that_ignores_the_drift_leaves_gaps(orbit_height_km):
    design = design_walker_star(orbit_height_km * 1e3, NORDIC_LATITUDE_deg, 20, inclination_deg=87)
    gamma, gamma_street = design.coverage_half_angle_deg, design.street_half_width_deg
    assert gaps_to_the_pole(design, 2 * gamma_street / (gamma + gamma_street)) > 0


def test_48_satellites_cover_at_1200_km_and_the_next_smaller_designs_do_not():
    """The count of the paper's reviewer. The margin is 0.017 degrees, so the samples are 0.05 apart."""
    design = design_walker_star(1_200_000, NORDIC_LATITUDE_deg, 20)
    assert (design.num_planes, design.sats_per_plane) == (4, 12)
    lowest_deg = np.array([NORDIC_LATITUDE_deg])
    assert num_gaps(design.orbits(), 12, lowest_deg, step_deg=0.05) == 0
    for num_planes, sats_per_plane in ((4, 11), (3, 15), (3, 12)):
        ratio = designed_seam_ratio(1_200_000, 90, sats_per_plane, NORDIC_LATITUDE_deg, 20)
        smaller = walker_star_orbits_with_seam(1_200_000, 90, num_planes, sats_per_plane, ratio)
        assert num_gaps(smaller, sats_per_plane, lowest_deg, step_deg=0.5) > 0
