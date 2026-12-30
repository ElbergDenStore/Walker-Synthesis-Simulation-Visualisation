"""The exact spherical plane spacing, checked against footprints placed on a sphere."""

import math

import numpy as np
import pytest

from walkersim.synthesis.plane_spacing import exact_spherical_spacing, paper_spacing, street_half_width

# gamma (degrees), satellites per plane, minimum latitude (degrees)
GEOMETRIES = [(17.895, 12, 54.583), (17.895, 13, 54.583), (10, 22, 30), (12, 17, 0), (25, 9, 60)]


def smallest_coverage_margin(gamma, sats_per_plane, latitude, node_difference):
    """Return the smallest margin (radians) to the footprint edge between two co-rotating polar planes.

    Looks along the parallel at `latitude`, at all longitudes between the planes and at all times in one
    in-plane spacing. The planes are staggered by half a spacing. Negative means a gap. The search zooms
    in on the worst place and time, because the last gap to close is a single point.
    """
    in_plane_spacing = 2 * math.pi / sats_per_plane
    time_centre, time_reach = in_plane_spacing / 2, in_plane_spacing / 2
    longitude_centre, longitude_reach = node_difference / 2, node_difference / 2
    for _ in range(5):
        times = np.linspace(time_centre - time_reach, time_centre + time_reach, 201)[:, None]
        longitudes = np.linspace(
            max(0, longitude_centre - longitude_reach),
            min(node_difference, longitude_centre + longitude_reach),
            201,
        )
        cos_distance = np.full((201, 201), -1.0)
        for plane in range(2):
            for sat in range(sats_per_plane):
                argument = times + (sat + plane / 2) * in_plane_spacing
                cos_distance = np.maximum(
                    cos_distance,
                    math.sin(latitude) * np.sin(argument)
                    + math.cos(latitude) * np.cos(argument) * np.cos(longitudes - plane * node_difference),
                )
        margin = gamma - np.arccos(np.clip(cos_distance, -1, 1))
        time_index, longitude_index = np.unravel_index(margin.argmin(), margin.shape)
        time_centre, longitude_centre = times[time_index, 0], longitudes[longitude_index]
        time_reach, longitude_reach = time_reach / 20, longitude_reach / 20
    return margin.min()


@pytest.mark.parametrize(("gamma_deg", "sats_per_plane", "latitude_deg"), GEOMETRIES)
def test_exact_co_rotating_spacing_just_closes_the_gap(gamma_deg, sats_per_plane, latitude_deg):
    gamma, latitude = math.radians(gamma_deg), math.radians(latitude_deg)
    spacing = exact_spherical_spacing(gamma, street_half_width(gamma, sats_per_plane), latitude)

    def margin_at(node_difference, at_latitude=latitude):
        return smallest_coverage_margin(gamma, sats_per_plane, at_latitude, node_difference)

    step = math.radians(0.05)
    assert margin_at(spacing.max_co_rotating) == pytest.approx(0, abs=1e-6)
    assert margin_at(spacing.max_co_rotating - step) > 1e-5
    assert margin_at(spacing.max_co_rotating + step) < -1e-5
    for degrees_higher in (1, 5, 15):
        assert margin_at(spacing.max_co_rotating, latitude + math.radians(degrees_higher)) > 0


@pytest.mark.parametrize(("gamma_deg", "sats_per_plane", "latitude_deg"), GEOMETRIES)
def test_exact_seam_middle_is_on_the_edge_of_both_streets(gamma_deg, sats_per_plane, latitude_deg):
    gamma, latitude = math.radians(gamma_deg), math.radians(latitude_deg)
    gamma_street = street_half_width(gamma, sats_per_plane)
    spacing = exact_spherical_spacing(gamma, gamma_street, latitude)
    angle_to_plane = math.asin(math.cos(latitude) * math.sin(spacing.max_counter_rotating / 2))
    assert angle_to_plane == pytest.approx(gamma_street, abs=1e-12)


def test_exact_spacing_equals_the_paper_at_the_equator():
    gamma = math.radians(17)
    gamma_street = street_half_width(gamma, 13)
    exact = exact_spherical_spacing(gamma, gamma_street, 0.0)
    paper = paper_spacing(gamma, gamma_street, 0.0, math.pi / 2)
    assert exact == pytest.approx(paper, abs=1e-12)
