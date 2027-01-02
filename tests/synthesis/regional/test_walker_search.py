"""The three things that must hold of a search for regional designs: for all longitudes it gives the band's
proven minimum, it never gives more than that, and never less than the lower bound."""

import math
from itertools import pairwise

import numpy as np
import pytest

from walkersim.exact_coverage.exact_check import ZoneRequirement, check_exactly
from walkersim.exact_coverage.region_check import Area, Region, StackOfStrips
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.regional.band_minimum import BandSearch
from walkersim.synthesis.regional.designs import RegionalWalker
from walkersim.synthesis.regional.outlines import outline
from walkersim.synthesis.regional.settle import Inclinations, settle
from walkersim.synthesis.regional.share_bound import ShareBound
from walkersim.synthesis.regional.simulated_check import uncovered_samples
from walkersim.synthesis.regional.walker_search import BandOnTrack, search_walkers

PLACE_AT_35 = Region((35.0, 35.0), (10.0, 10.0), 20.0)


def smallest_by_settling(track: RepeatingTrack, region: Area, cells: list[Inclinations]) -> RegionalWalker:
    """The smallest Walker Delta, with no use of what is known of the band: every layout of every size."""
    bound = ShareBound(track, region)
    fewest = {cell: bound.between(cell.middle_deg - 1, cell.middle_deg + 1) for cell in cells}
    num_sats = math.ceil(min(fewest.values()))
    while True:
        for num_planes in (planes for planes in range(1, num_sats + 1) if num_sats % planes == 0):
            for phasing in range(num_planes):
                for cell in cells:
                    if fewest[cell] <= num_sats:
                        numbers = (num_planes, num_sats // num_planes, phasing)
                        settled = settle(track, region, numbers, cell)
                        if settled.design is not None:
                            return settled.design
        num_sats += 1


@pytest.mark.parametrize(
    ("track", "latitudes_deg"),
    [
        (RepeatingTrack(12), (54.6, 57.8)),
        (RepeatingTrack(13), (20.0, 24.0)),
        (RepeatingTrack(27, 2), (59.8, 83.6)),
    ],
)
def test_with_all_longitudes_the_answer_is_that_of_the_band(track, latitudes_deg):
    region = Region(latitudes_deg, (-180.0, 180.0), 20.0)
    cells = [Inclinations(float(middle_deg), 1.0) for middle_deg in range(1, 90, 2)]
    design = smallest_by_settling(track, region, cells)
    assert design.num_sats == BandSearch(region).at(design.orbit_height_m).num_sats
    zone = ZoneRequirement(latitudes_deg, 20.0)
    assert check_exactly(design.as_band_design(), zone).is_covered


@pytest.mark.parametrize(
    ("track", "region"),
    [
        (RepeatingTrack(13), PLACE_AT_35),
        (RepeatingTrack(12), Region((54.6, 57.8), (8.0, 15.2), 20.0)),
        (RepeatingTrack(14), Region((-52.6, -34.4), (165.9, 178.6), 20.0)),
        (RepeatingTrack(13), Region((59.8, 83.6), (-72.9, -11.3), 20.0)),
        (RepeatingTrack(13), outline("Greenland", 20.0)),
        (RepeatingTrack(13), outline("Denmark", 25.0)),
    ],
)
def test_no_answer_is_above_the_band_or_below_the_bound(track, region):
    bound = ShareBound(track, region)
    answer = search_walkers(track, region, bound, BandOnTrack(track, region, bound))
    assert not answer.undecided
    for gain in answer.gains:
        design = gain.design
        assert bound.up_to_height(design.orbit_height_m) <= design.num_sats < gain.band.num_sats
        assert gain.num_sats_saved <= answer.saves_at_most
        assert design.worst_point(region, tolerance_deg=1.0, stop_at_gap=True).lower_bound >= 0
        assert uncovered_samples(design.orbits, track, region) == 0


def test_a_place_at_35_degrees_can_be_served_by_27_where_its_band_needs_30():
    """The largest gain of the document. 27 is also the lower bound for orbits up to this height."""
    track = RepeatingTrack(13)
    design = RegionalWalker(track, 27, 1, 14, inclination_deg=39.55, first_node_deg=10.0)
    height_m = design.orbit_height_m
    assert BandSearch(PLACE_AT_35).at(height_m).num_sats == 30
    assert ShareBound(track, PLACE_AT_35).up_to_height(height_m) > 26
    somewhere_else = [
        RegionalWalker(track, 27, 1, 14, 39.55, float(node_deg)).worst_point(PLACE_AT_35).margin > 0
        for node_deg in np.arange(0, track.crossing_distance_deg, 0.25)
    ]
    assert 0 < sum(somewhere_else) < len(somewhere_else)


def test_layouts_on_many_tracks_need_not_be_searched():
    track = RepeatingTrack(12)
    region = Region((35.0, 35.0), (10.0, 14.0), 20.0)
    bound = ShareBound(track, region)
    band = BandOnTrack(track, region, bound)
    few = search_walkers(track, region, bound, band)
    every = search_walkers(track, region, bound, band, only_few_tracks=False)
    assert few.saves_at_most == every.saves_at_most
    sizes = [[gain.design.num_sats for gain in answer.gains] for answer in (few, every)]
    assert sizes[0] == sizes[1]


def test_what_is_ruled_out_has_a_gap_at_any_inclination_and_offset():
    random = np.random.default_rng(11)
    track, region = RepeatingTrack(13), Region((35.0, 37.0), (10.0, 13.0), 20.0)
    num_ruled_out = 0
    for _ in range(30):
        num_planes, sats_per_plane = (int(number) for number in random.integers([1, 1], [30, 4]))
        numbers = (num_planes, sats_per_plane, int(random.integers(num_planes)))
        cell = Inclinations(float(random.uniform(30, 50)), 1.0)
        if settle(track, region, numbers, cell).design is not None:
            continue
        num_ruled_out += 1
        for _ in range(20):
            inclination_deg = random.uniform(cell.middle_deg - 1, cell.middle_deg + 1)
            design = RegionalWalker(track, *numbers, float(inclination_deg), float(random.uniform(0, 360)))
            assert design.worst_point(region, stop_at_gap=True).margin < 0
    assert num_ruled_out > 10


def test_a_stack_of_equal_strips_has_the_answer_of_the_box():
    """The random places differ, so the designs may too, but not what is proven."""
    track, longitudes_deg = RepeatingTrack(13), (8.0, 15.2)
    strips = [
        Region(latitudes, longitudes_deg, 25.0) for latitudes in ((54.6, 55.5), (55.5, 57.0), (57.0, 57.8))
    ]
    box, stack = Region((54.6, 57.8), longitudes_deg, 25.0), StackOfStrips(tuple(strips))
    answers = []
    for region in (box, stack):
        bound = ShareBound(track, region)
        answers.append(search_walkers(track, region, bound, BandOnTrack(track, region, bound)))
    of_box, of_stack = answers
    assert of_box.best.num_sats_saved == of_stack.best.num_sats_saved == 2
    assert of_box.saves_at_most == of_stack.saves_at_most
    sizes = [{cell: design.num_sats for cell, design in answer.designs.items()} for answer in answers]
    assert sizes[0] == sizes[1]


def test_strips_of_all_longitudes_have_the_answer_of_the_band():
    track, everywhere = RepeatingTrack(12), (-180.0, 180.0)
    region = StackOfStrips((Region((54.6, 56.0), everywhere, 20.0), Region((56.0, 57.8), everywhere, 20.0)))
    cells = [Inclinations(float(middle_deg), 1.0) for middle_deg in range(1, 90, 2)]
    design = smallest_by_settling(track, region, cells)
    assert design.num_sats == BandSearch(region).at(design.orbit_height_m).num_sats
