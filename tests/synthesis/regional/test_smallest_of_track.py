"""The smallest Walker Delta of a track over all inclinations, against other ways to find it."""

import math

import pytest

from walkersim.exact_coverage.exact_check import ZoneRequirement, check_exactly
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.regional.cases import region_named
from walkersim.synthesis.regional.designs import RegionalWalker
from walkersim.synthesis.regional.settle import Inclinations, settle
from walkersim.synthesis.regional.share_bound import ShareBound
from walkersim.synthesis.regional.smallest_of_track import smallest_for_band, smallest_of_track


@pytest.mark.parametrize(
    ("track", "region"),
    [
        (RepeatingTrack(13), Region((20.0, 24.0), (-180.0, 180.0), 20.0)),
        (RepeatingTrack(12), Region((59.8, 83.6), (-72.9, -11.3), 20.0)),
    ],
)
def test_no_smaller_design_covers_the_band_at_any_inclination(track, region):
    """Every layout of one satellite fewer, settled without what is known of the band."""
    smallest = smallest_for_band(track, region)
    zone = ZoneRequirement(region.latitude_range_deg, region.min_elevation_deg)
    assert check_exactly(smallest.design.as_band_design(), zone).is_covered
    num_sats = smallest.design.num_sats - 1
    assert smallest.at_least == smallest.design.num_sats
    bound = ShareBound(track, region)
    for middle_deg in range(1, 180, 2):
        if bound.between(middle_deg - 1, middle_deg + 1) > num_sats:
            continue
        for num_planes in (planes for planes in range(1, num_sats + 1) if num_sats % planes == 0):
            for phasing in range(num_planes):
                numbers = (num_planes, num_sats // num_planes, phasing)
                assert settle(track, region, numbers, Inclinations(float(middle_deg), 1.0)).design is None


def test_the_same_track_has_smaller_designs_above_90_degrees():
    """Found by the cold reader of the first tables, which had 58 and 56."""
    for name, min_elevation_deg, turns, num_sats in (
        ("Greenland", 20.0, 14, 52),
        ("The paper's region", 25.0, 13, 53),
    ):
        design = smallest_for_band(RepeatingTrack(turns), region_named(name, min_elevation_deg)).design
        assert design.num_sats == num_sats
        assert design.inclination_deg > 90


def test_a_region_may_have_a_smaller_design_than_its_band():
    """26 satellites for the place at 35 degrees are not enough at any height of the track up to that of the
    design for 27, but may be higher up. Nothing is told to the search."""
    track, place = RepeatingTrack(13), Region((35.0, 35.0), (10.0, 10.0), 25.0)
    smallest = smallest_of_track(track, place, ShareBound(track, place), [], lambda first_deg: 0)
    assert smallest.at_least == smallest.design.num_sats <= smallest_for_band(track, place).design.num_sats
    assert math.ceil(ShareBound(track, place).up_to_height(math.inf)) <= smallest.design.num_sats
    assert isinstance(smallest.design, RegionalWalker)
    assert smallest.design.worst_point(place, tolerance_deg=1.0, stop_at_gap=True).lower_bound >= 0
