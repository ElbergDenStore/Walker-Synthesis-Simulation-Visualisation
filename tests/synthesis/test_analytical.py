"""The street-of-coverage synthesis: search, options and printed table."""

import numpy as np
import pytest

from walkersim.synthesis.analytical import design_walker_star, main, sweep_walker_star

NORDIC_LATITUDE_deg = 54 + 35 / 60


RULES = ["ellipsoidal", "spherical", "spherical_geocentric", "linearised"]
HEIGHTS_m = np.arange(500, 1201, 10) * 1000


def test_paper_case_at_1200_km():
    design = design_walker_star(1_200_000, NORDIC_LATITUDE_deg, 20, plane_spacing="linearised")
    assert (design.num_planes, design.sats_per_plane, design.num_sats) == (4, 13, 52)
    assert design.phasing == 2


def test_exact_spacing_admits_48_satellites_at_1200_km():
    """The count that the paper's reviewer reports for the exact spacing."""
    design = design_walker_star(1_200_000, NORDIC_LATITUDE_deg, 20)
    assert (design.num_planes, design.sats_per_plane, design.num_sats) == (4, 12, 48)


def test_every_number_of_satellites_per_plane_is_tried():
    """At 820 km a search that starts one too high misses 6 x 14 and returns 5 x 17."""
    arguments = (820_000, NORDIC_LATITUDE_deg, 20, 90, "linearised")
    assert design_walker_star(*arguments).num_sats == 84
    assert design_walker_star(*arguments, min_sats_per_plane=15).num_sats == 85


@pytest.mark.parametrize("plane_spacing", RULES)
@pytest.mark.parametrize("inclination_deg", [90, 87, 85])
def test_planes_are_placed_within_the_largest_spacings(plane_spacing, inclination_deg):
    sweep = sweep_walker_star(HEIGHTS_m, NORDIC_LATITUDE_deg, 20, inclination_deg, plane_spacing)
    for design in sweep.designs:
        assert design.co_rotating_spacing_deg <= design.max_co_rotating_spacing_deg + 1e-9
        assert design.counter_rotating_spacing_deg <= design.max_counter_rotating_spacing_deg + 1e-9


def test_how_often_each_rule_differs_from_the_ellipsoid():
    """docs/baseline.md: the published paper asks for more at 14 heights, the plain sphere for less at 7."""
    needed = {
        rule: sweep_walker_star(HEIGHTS_m, NORDIC_LATITUDE_deg, 20, plane_spacing=rule).num_sats
        for rule in RULES
    }
    difference = {rule: needed[rule] - needed["ellipsoidal"] for rule in RULES}
    assert (difference["linearised"] >= 0).all()
    assert (difference["spherical_geocentric"] >= 0).all()
    assert (difference["spherical"] <= 0).all()
    num_different = {rule: np.count_nonzero(difference[rule]) for rule in RULES}
    assert num_different == {"ellipsoidal": 0, "spherical": 7, "spherical_geocentric": 3, "linearised": 14}


def test_no_design_when_the_orbit_stays_below_the_minimum_latitude():
    assert design_walker_star(1_000_000, 60, 20, inclination_deg=55) is None
    assert design_walker_star(1_000_000, 60, 20, inclination_deg=125) is None
    assert np.isnan(sweep_walker_star([1_000_000], 60, 20, inclination_deg=55).num_sats[0])


def test_retrograde_inclination_is_the_mirror_image():
    prograde = design_walker_star(1_200_000, NORDIC_LATITUDE_deg, 20, inclination_deg=82)
    retrograde = design_walker_star(1_200_000, NORDIC_LATITUDE_deg, 20, inclination_deg=98)
    assert retrograde.num_sats == prograde.num_sats


@pytest.mark.parametrize("plane_spacing", RULES)
def test_one_plane_is_the_minimum_near_the_pole(plane_spacing):
    assert design_walker_star(1_200_000, 89, 20, plane_spacing=plane_spacing).num_planes == 1


@pytest.mark.parametrize(
    "arguments",
    [
        {"min_latitude_deg": -10},
        {"min_latitude_deg": 90},
        {"min_latitude_deg": 50, "plane_spacing": "exact"},
    ],
)
def test_unsupported_input_is_an_error(arguments):
    with pytest.raises(ValueError):
        design_walker_star(1_000_000, min_elevation_deg=20, **arguments)


def test_main_prints_one_line_per_height(capsys):
    assert main(["--orbit-height-km", "1000", "1200"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[-2].split()[:4] == ["1000", "4", "16", "64"]
    assert lines[-1].split()[:4] == ["1200", "4", "12", "48"]


def test_main_says_when_there_is_no_design(capsys):
    main(["--orbit-height-km", "1000", "--inclination-deg", "50"])
    assert "no design" in capsys.readouterr().out
