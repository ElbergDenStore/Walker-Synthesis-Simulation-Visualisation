import numpy as np
import pytest

from walkersim.exact_coverage.region_check import Region
from walkersim.synthesis.regional.band_minimum import BandSearch
from walkersim.synthesis.regional.mixture_bound import cheapest_mixture, mean_shares, mixture_bound
from walkersim.synthesis.regional.split_band import BandParts, cheapest_pair

DENMARK = Region((54.6, 57.8), (0.0, 360.0), 25.0)
WIDE = Region((54.6, 80.0), (0.0, 360.0), 25.0)
HEIGHT_m = 1800e3


def test_sharing_out_a_band_costs_more_than_one_shell():
    parts = BandParts(WIDE.latitude_range_deg, 25.0)
    pair = cheapest_pair(parts, HEIGHT_m, HEIGHT_m)
    alone = BandSearch(WIDE).at(HEIGHT_m).num_sats
    assert pair.cost * alone == pytest.approx(pair.first.num_sats + pair.second.num_sats)
    assert 1 < pair.at_least <= pair.cost
    # No border that was not looked at does better than the proven limit.
    for border_deg in (56.3, 61.7, 66.1, 72.9, 77.7):
        sats = (
            parts.minimum(54.6, border_deg, HEIGHT_m).num_sats
            + parts.minimum(border_deg, 80.0, HEIGHT_m).num_sats
        )
        assert sats / alone >= pair.at_least


def test_a_mixture_needs_at_most_what_one_inclination_needs_and_both_bounds_hold():
    for band in (DENMARK, WIDE):
        bound = mixture_bound(band, HEIGHT_m)
        assert bound.mixed <= bound.one_inclination <= BandSearch(band).at(HEIGHT_m).num_sats


def test_a_mixture_helps_a_wide_band_low_down_and_no_single_latitude():
    wide = mixture_bound(Region((34.4, 52.6), (0.0, 360.0), 25.0), 500e3)
    assert wide.mixed < 0.9 * wide.one_inclination
    one_latitude = mixture_bound(Region((55.0, 55.0), (0.0, 360.0), 25.0), 500e3)
    assert one_latitude.mixed == pytest.approx(one_latitude.one_inclination)


def test_the_mean_share_is_that_of_random_moments():
    """The share of random places in view, counted on a sphere, which is near enough at the equator."""
    band = Region((0.0, 0.0), (0.0, 360.0), 20.0)
    share = mean_shares(band, 1000e3, 40.0, 0.0)[0]
    random = np.random.default_rng(0)
    node, along = random.uniform(0, 2 * np.pi, (2, 400_000))
    cosine = np.cos(node) * np.cos(along) - np.sin(node) * np.sin(along) * np.cos(np.radians(40))
    reach = np.arccos(6378.137 / 7378.137 * np.cos(np.radians(20))) - np.radians(20)
    assert share == pytest.approx((cosine > np.cos(reach)).mean(), rel=0.02)


def test_two_equal_shells_cost_as_much_as_one():
    one, _ = cheapest_mixture(DENMARK, [HEIGHT_m], [63.0], [20.0])
    two, _ = cheapest_mixture(DENMARK, [HEIGHT_m, HEIGHT_m], [63.0, 63.0], [20.0, 20.0])
    assert two == pytest.approx(one)
