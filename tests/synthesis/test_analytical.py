"""The street-of-coverage synthesis: search, options and printed table."""

import numpy as np
import pytest

from walkersim.synthesis.analytical import design_walker_star, main, sweep_walker_star

NORDIC_LATITUDE_deg = 54 + 35 / 60


def test_paper_case_at_1200_km():
    design = design_walker_star(1_200_000, NORDIC_LATITUDE_deg, 20)
    assert (design.num_planes, design.sats_per_plane, design.total_sats) == (4, 13, 52)
    assert design.phasing == 2


def test_exact_spacing_admits_48_satellites_at_1200_km():
    """The count that the paper's reviewer reports for the exact spacing."""
    design = design_walker_star(1_200_000, NORDIC_LATITUDE_deg, 20, plane_spacing="exact_spherical")
    assert (design.num_planes, design.sats_per_plane, design.total_sats) == (4, 12, 48)


@pytest.mark.parametrize("plane_spacing", ["paper", "exact_spherical"])
def test_polar_planes_are_placed_within_the_largest_spacings(plane_spacing):
    heights_m = np.arange(500, 1201, 10) * 1000
    sweep = sweep_walker_star(heights_m, NORDIC_LATITUDE_deg, 20, plane_spacing=plane_spacing)
    for design in sweep.designs:
        assert design.co_rotating_spacing_deg <= design.max_co_rotating_spacing_deg + 1e-9
        assert design.counter_rotating_spacing_deg <= design.max_counter_rotating_spacing_deg + 1e-9


def test_exact_spacing_never_needs_more_satellites_than_the_paper():
    heights_m = np.arange(500, 1201, 10) * 1000
    paper = sweep_walker_star(heights_m, NORDIC_LATITUDE_deg, 20)
    exact = sweep_walker_star(heights_m, NORDIC_LATITUDE_deg, 20, plane_spacing="exact_spherical")
    assert np.all(exact.total_sats <= paper.total_sats)


def test_no_design_when_the_orbit_stays_below_the_minimum_latitude():
    assert design_walker_star(1_000_000, 60, 20, inclination_deg=55) is None
    assert design_walker_star(1_000_000, 60, 20, inclination_deg=125) is None
    assert np.isnan(sweep_walker_star([1_000_000], 60, 20, inclination_deg=55).total_sats[0])


def test_retrograde_inclination_is_the_mirror_image():
    prograde = design_walker_star(1_200_000, NORDIC_LATITUDE_deg, 20, inclination_deg=82)
    retrograde = design_walker_star(1_200_000, NORDIC_LATITUDE_deg, 20, inclination_deg=98)
    assert retrograde.total_sats == prograde.total_sats


@pytest.mark.parametrize("plane_spacing", ["paper", "exact_spherical"])
def test_one_plane_is_the_minimum_near_the_pole(plane_spacing):
    assert design_walker_star(1_200_000, 89, 20, plane_spacing=plane_spacing).num_planes == 1


@pytest.mark.parametrize(
    "arguments",
    [
        {"min_latitude_deg": -10},
        {"min_latitude_deg": 90},
        {"min_latitude_deg": 50, "plane_spacing": "exact"},
        {"min_latitude_deg": 50, "plane_spacing": "exact_spherical", "inclination_deg": 87},
    ],
)
def test_unsupported_input_is_an_error(arguments):
    with pytest.raises(ValueError):
        design_walker_star(1_000_000, min_elevation_deg=20, **arguments)


def test_main_prints_one_line_per_height(capsys):
    assert main(["--heights-km", "1000", "1200"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[-2].split()[:4] == ["1000", "5", "13", "65"]
    assert lines[-1].split()[:4] == ["1200", "4", "13", "52"]


def test_main_says_when_there_is_no_design(capsys):
    main(["--heights-km", "1000", "--inclination-deg", "50"])
    assert "no design" in capsys.readouterr().out
