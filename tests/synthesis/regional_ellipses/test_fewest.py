import pytest

from walkersim.exact_coverage.ellipse_check import lowest_elevation
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.orbit_drift import CRITICAL_INCLINATION_deg, geostationary_elevation_deg
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.regional.cases import answer_case
from walkersim.synthesis.regional_ellipses.best_design import trial_design
from walkersim.synthesis.regional_ellipses.fewest import fewest_satellites, never_enough
from walkersim.synthesis.regional_ellipses.gentlest import STEP, gentlest_design
from walkersim.synthesis.regional_ellipses.geostationary import (
    elevation_deg,
    fewest_geostationary,
    half_width_deg,
)
from walkersim.synthesis.regional_ellipses.irregular import best_arrangement
from walkersim.synthesis.regional_ellipses.orbit_kinds import OrbitKind

GREENLAND = Region((59.8, 83.6), (-72.9, -11.3), 20.0)


@pytest.mark.parametrize("turns", [2, 4])
def test_circles_need_as_many_as_the_search_for_low_orbits_says(turns) -> None:
    """`synthesis/regional/` settles the same question for circles by another proof: gaps that last over
    ranges of inclination, and the margin of `region_check.py`."""
    track = RepeatingTrack(turns)
    kind = OrbitKind(track, "circle")
    found = fewest_satellites(kind, GREENLAND, never_enough(kind, GREENLAND), 16)
    assert found.undecided == ()
    assert found.design.layout.num_sats == answer_case(track, GREENLAND, False).smallest.num_sats


def test_the_design_serves_as_printed_and_the_number_is_the_smallest() -> None:
    found = fewest_satellites(OrbitKind(RepeatingTrack(3, 2), "still apogee"), GREENLAND, 1, 8)
    assert found.design.layout.num_sats == found.searched_to == 2
    assert found.undecided == ()
    again = lowest_elevation(found.design.constellation, GREENLAND)
    assert again.proven_deg == found.design.lowest.proven_deg >= 20


def test_without_an_answer_the_search_says_how_far_it_went() -> None:
    high = Region(GREENLAND.latitude_range_deg, GREENLAND.longitude_range_deg, 60.0)
    found = fewest_satellites(OrbitKind(RepeatingTrack(3, 2), "still apogee"), high, 1, 2)
    assert found.design is None and found.searched_to == 2


def test_the_gentlest_ellipse_is_rounder_and_serves() -> None:
    kind = OrbitKind(RepeatingTrack(1), "still apogee")
    gentlest = gentlest_design(kind, GREENLAND, 2, 0.8)
    assert gentlest.lowest.proven_deg >= 20
    assert gentlest.ellipse.eccentricity < 0.5
    _, limits = kind.limits(gentlest.layout)
    limits[0, 1] = gentlest.ellipse.eccentricity - 2 * STEP
    assert trial_design(kind, gentlest.layout, GREENLAND, limits).lowest.proven_deg < 20


def test_geostationary_satellites_in_closed_form() -> None:
    assert elevation_deg(55.0, 0.0) == pytest.approx(float(geostationary_elevation_deg(55.0)), abs=0.01)
    assert half_width_deg(75.0, 20.0) is None
    half_width = half_width_deg(50.0, 20.0)
    assert elevation_deg(50.0, half_width) == pytest.approx(20.0)
    for widths, num_sats in ((0.0, 1), (1.99, 1), (2.01, 2), (5.99, 3)):
        region = Region((-20.0, 50.0), (10.0, 10.0 + widths * half_width), 20.0)
        constellation = fewest_geostationary(region)
        assert constellation.num_sats == num_sats
        assert lowest_elevation(constellation, region).seen_deg >= 20
    assert fewest_geostationary(GREENLAND) is None


def test_irregular_places_are_at_least_as_good_as_regular_ones() -> None:
    """Two satellites on 24-hour ellipses. The trial should come near the best regular constellation, which
    is one of its arrangements, and what it says is proven."""
    region = Region((60.0, 70.0), (0.0, 30.0), 20.0)
    constellation, lowest = best_arrangement(RepeatingTrack(1), CRITICAL_INCLINATION_deg, 2, region)
    regular = fewest_satellites(OrbitKind(RepeatingTrack(1), "still apogee"), region, 2, 2).design
    assert lowest.proven_deg > regular.lowest.proven_deg - 1
    assert lowest_elevation(constellation, region).proven_deg == lowest.proven_deg
