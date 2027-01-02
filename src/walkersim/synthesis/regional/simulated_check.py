"""A second opinion on a regional design: the simulation of `walkersim simulate`, at random places and
moments.

It shares no formula of visibility with the exact check. The positions come from the two-body propagator, and
the satellites in view are counted by the kernel of the simulation (`coverage.py`). Only the turning of the
Earth is not that of a configuration: it is set so that the Earth turns D times under the planes during R
turns of the satellites, which the flattening does on real orbits. The moments are drawn at random over one
whole repetition, so that they cannot keep time with the constellation.
"""

import math
from collections.abc import Sequence

import numpy as np

from walkersim._core import CircularOrbit, KeplerCpu, UniformRotation
from walkersim.coverage import simulate_coverage
from walkersim.exact_coverage.exact_check import mean_motion_rad_s
from walkersim.exact_coverage.region_check import Area
from walkersim.geometry.repeating_track import RepeatingTrack

NUM_PLACES, NUM_MOMENTS = 200, 10_000


def uncovered_samples(
    orbits: Sequence[CircularOrbit], track: RepeatingTrack, region: Area, seed: int = 1
) -> int:
    """Return how many of `NUM_PLACES` x `NUM_MOMENTS` samples see no satellite. Half of the places lie on
    the northern or southern edge of a strip of the region."""
    mean_motion = mean_motion_rad_s(orbits[0].radius_m)
    propagator = KeplerCpu(list(orbits), UniformRotation(0.0, track.days_per_turn * mean_motion))
    random = np.random.default_rng(seed)
    strips = [region.strips[number % len(region.strips)] for number in random.permutation(NUM_PLACES)]
    south_deg, north_deg = np.array([strip.latitude_range_deg for strip in strips]).T
    west_deg, east_deg = np.array([strip.longitude_range_deg for strip in strips]).T
    latitude_deg = random.uniform(south_deg, north_deg)
    latitude_deg[0::4], latitude_deg[1::4] = south_deg[0::4], north_deg[1::4]
    longitude_deg = random.uniform(west_deg, east_deg)
    moments_s = np.sort(random.uniform(0, 2 * math.pi * track.turns / mean_motion, NUM_MOMENTS))
    coverage = simulate_coverage(
        propagator,
        latitude_deg,
        (longitude_deg + 180) % 360 - 180,
        moments_s,
        region.min_elevation_deg,
        num_threads=1,
    )
    return int(coverage.num_uncovered_steps.sum())
