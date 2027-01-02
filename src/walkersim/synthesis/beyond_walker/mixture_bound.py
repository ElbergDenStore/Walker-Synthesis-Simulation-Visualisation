"""How few satellites could ever serve a band of latitudes if shells of several inclinations were mixed.

A satellite serves a latitude for a share of the time that depends on its inclination: most near the latitude
where it turns back. So one inclination serves some latitudes of a wide band more than they need. A mixture
can even that out. With x_i satellites at inclination i, each latitude j needs

    sum over i of x_i p_j(i) >= 1,

whatever the constellation is, if it turns against the Earth at all longitudes alike. The fewest satellites
with which that can be met are a lower bound. As in `share_bound.py`, weights of the latitudes prove it:

    sum of x_i >= 1 / max over i of (sum over j of w_j p_j(i))          for every choice of weights.

With one inclination the bound is the smallest over i of 1 / (smallest p_j(i)).

**What the two numbers say.** Their ratio is what a mixture could gain *if it overlapped no more than one
shell does*. Shells that slip past each other in planes and in satellites cannot overlap so: each latitude
needs one of them alone (`split_band.py`).

Inclinations are taken in cells, and the footprint is made larger by half a cell, so that both numbers hold
for all inclinations and not only for those of a grid.
"""

import math
from collections.abc import Sequence
from typing import NamedTuple

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.margin import ellipsoid_point
from walkersim.exact_coverage.region_check import Region
from walkersim.synthesis.regional.share_bound import best_weights, half_width_of_view

NUM_LATITUDES = 13
CELL_deg = 0.2
STEPS_PER_ORBIT = 7200


class MixtureBound(NamedTuple):
    """Lower bounds of the number of satellites for one band and height."""

    one_inclination: float
    mixed: float


def mixture_bound(region: Region, orbit_height_m: float) -> MixtureBound:
    """Return the bounds for circular orbits at one height, at all inclinations from 0 to 90 degrees. Above 90
    the shares are those of 180 degrees minus the inclination."""
    middles_deg = np.arange(CELL_deg / 2, 90, CELL_deg)
    shares = np.array(
        [mean_shares(region, orbit_height_m, middle_deg, CELL_deg) for middle_deg in middles_deg]
    ).T
    with np.errstate(divide="ignore"):
        one = float((1 / shares.min(axis=0)).min())
    return MixtureBound(one, float(1 / (best_weights(shares) @ shares).max()))


def cheapest_mixture(
    region: Region, heights_m: Sequence[float], inclinations_deg: Sequence[float], whole: Sequence[float]
) -> tuple[float, np.ndarray]:
    """Return the cost that no mixture of some given shells can go below, and the weights that prove it. The
    satellites of each shell count 1 / (its entry in `whole`)."""
    shares = np.array(
        [
            mean_shares(region, height_m, inclination_deg, 0.0) * num_sats
            for height_m, inclination_deg, num_sats in zip(heights_m, inclinations_deg, whole, strict=True)
        ]
    ).T
    if shares.max(axis=1).min() == 0:
        return math.inf, np.zeros(len(shares))  # some latitude sees no shell
    weights = best_weights(shares)
    return float(1 / (weights @ shares).max()), weights


def mean_shares(region: Region, orbit_height_m: float, inclination_deg: float, cell_deg: float) -> np.ndarray:
    """Return for some latitudes of a region the share of the time for which one satellite stands high enough
    there, on average over all longitudes, `[latitude]`. It holds for every inclination within half a cell."""
    latitudes = np.radians(np.unique(np.linspace(*region.latitude_range_deg, NUM_LATITUDES)))
    axis_distance_m, height_m, _ = ellipsoid_point(latitudes)
    step = 2 * np.pi / STEPS_PER_ORBIT
    along_orbit = np.arange(step / 2, 2 * np.pi, step)
    inclination = math.radians(inclination_deg)
    satellite_latitude = np.arcsin(math.sin(inclination) * np.sin(along_orbit))
    shares = []
    for latitude, x_m, z_m in zip(latitudes, axis_distance_m, height_m, strict=True):
        place = math.atan2(z_m, x_m)
        lowest = math.radians(region.min_elevation_deg) - abs(latitude - place)
        ratio = math.hypot(x_m, z_m) / (EARTH_RADIUS_EQUATOR_m + orbit_height_m)
        reach = math.acos(ratio * math.cos(lowest)) - lowest + math.radians(cell_deg) / 2 + step / 2
        shares.append(half_width_of_view(satellite_latitude, place, reach).mean() / np.pi)
    return np.array(shares)
