"""How long a search takes, before it is run. The limits and the waiting times are based on it.

A search settles constellations from the fewest satellites upwards until a number is enough. So it takes long
if many satellites are needed: from a low orbit, for a wide band, for several in view, or if satellites count
only high in the sky. A closed formula gives about how many are needed (`expected_num_sats`), and from that
follows how many layouts are smaller. A layout is a number of planes, of satellites in each and a phasing; all
its inclinations are settled together.

The numbers were fitted to measured searches; docs/server.md compares the two. The unit is a second of one
processor of the machine on which they were measured.
"""

import math

import numpy as np

from walkersim.config import BestElevationConfig, SmallestSearchConfig, SynthesisConfig
from walkersim.geometry.satellite_view import earth_central_angle_deg

MEAN_NUM_IN_VIEW = 2.2
"""For one satellite to be in view always, about so many are in view on average. From twelve searches."""
SHARE_FOR_EACH_FURTHER = 0.8
"""Each further satellite that must be in view takes this share of the number for the first one again. From
nine searches for one to four."""
WIDENED_BY = 0.25
"""Footprints reach over the edges of the band. This share of their radius is added to it on either side."""

SHARE_BELOW_BOUND = 0.6
"""Sizes below this share of the smallest one are ruled out by a formula at once (`size_bound.py`)."""
SECONDS_PER_DELTA, SECONDS_PER_STAR = 0.0018, 0.010
"""For one layout of a small constellation."""
SATS_THAT_DOUBLE_IT = 300
"""A layout with so many satellites takes twice as long as a small one."""
SECONDS_PER_HEIGHT = 0.8
SATS_THAT_ADD_A_SECOND = 75
"""For each kind of constellation at each height: the proofs of the designs that cover or nearly do, and the
search for larger margins. This grows with the square of the number of satellites."""

SECONDS_PER_GRID_LAYOUT = 0.0004
SATS_OF_ONE_GRID_LAYOUT = 3000
"""Of a grid search: looking at so many satellites, at all inclinations of a layout together, takes as long as
the exact check of one of them."""


def expected_num_sats(config: SynthesisConfig | SmallestSearchConfig, orbit_height_km: float) -> float:
    """Return about how many satellites it takes to cover the band of a search from one orbit height.

    A footprint covers the share (1 - cos r) / 2 of the Earth, where r is its radius seen from the Earth's
    centre. The band from latitude a to b, with b the one nearer a pole, covers (sin b - sin a) / 2. The
    satellites that serve it have an inclination of about b, and are between a and b for the share
    acos(sin a / sin b) / pi of the time. So the number of satellites, times that share, times the area of a
    footprint, is the area of the band times the mean number in view. This mean grows with the number that
    must be in view always.
    """
    radius_deg = float(earth_central_angle_deg(orbit_height_km * 1e3, config.min_elevation_deg))
    south_deg, north_deg = config.latitude_range_deg
    near_deg, far_deg = sorted((abs(south_deg), abs(north_deg)))
    if south_deg <= 0 <= north_deg:
        near_deg = -far_deg  # orbits are the same in the north and the south, so 0 to b is also -b to b
    sin_near = math.sin(math.radians(max(near_deg - WIDENED_BY * radius_deg, -90)))
    sin_far = math.sin(math.radians(min(far_deg + WIDENED_BY * radius_deg, 90)))
    share_of_time = math.acos(max(sin_near / sin_far, -1)) / math.pi
    footprint = 1 - math.cos(math.radians(radius_deg))
    if footprint == 0:  # nothing in view, however many there are
        return math.inf
    mean_num_in_view = MEAN_NUM_IN_VIEW * (1 + SHARE_FOR_EACH_FURTHER * (config.min_satellites_in_view - 1))
    return mean_num_in_view * (sin_far - sin_near) / share_of_time / footprint


def expected_seconds(config: SmallestSearchConfig | BestElevationConfig | SynthesisConfig) -> float:
    """Return about how long a search takes on one processor, at all its orbit heights together.

    A sampled grid search takes far longer than this says, and how long is not known beforehand; its estimate
    is good for comparing it with other sampled searches.
    """
    if isinstance(config, SynthesisConfig):
        return SECONDS_PER_GRID_LAYOUT * _num_grid_layouts(config)
    if isinstance(config, BestElevationConfig):
        return _seconds_for_best_elevation(config)
    seconds, settled_above = 0.0, 0.0
    for orbit_height_km in sorted(set(config.orbit_height_values_km()), reverse=True):
        num_sats = expected_num_sats(config, orbit_height_km)
        first_size = max(SHARE_BELOW_BOUND * num_sats, settled_above)
        settled_above = num_sats  # sizes that fail at one height are not tried again at a lower one
        per_layout = 1 + num_sats / SATS_THAT_DOUBLE_IT
        sizes = first_size, num_sats
        if "delta" in config.kinds:
            seconds += SECONDS_PER_DELTA * per_layout * _num_deltas(*sizes, config.max_num_planes)
        if "star" in config.kinds:
            seconds += SECONDS_PER_STAR * per_layout * _num_stars(*sizes)
        proofs = SECONDS_PER_HEIGHT + (num_sats / SATS_THAT_ADD_A_SECOND) ** 2
        seconds += len(config.kinds) * proofs
    return seconds


def _seconds_for_best_elevation(config: BestElevationConfig) -> float:
    n = config.num_sats
    planes = min(n, config.max_num_planes or n)
    seconds = 1.0
    if "delta" in config.kinds:
        seconds += 0.0018 * n * planes * (1 + n / 300) + 0.3 * n
    if "star" in config.kinds:
        seconds += 0.002 * n**2
    return seconds * len(set(config.orbit_height_values_km()))


def _num_deltas(first_size: float, last_size: float, most_planes: int | None) -> float:
    """Return how many layouts of Walker Deltas have a size between these two, on average.

    A size of T satellites can have every number of planes P that divides it, each with P phasings. So the
    layouts of one size are as many as the sum of its divisors, on average pi^2 / 6 T. If fewer than T planes
    are allowed, that number of planes takes the place of the sum.
    """
    all_planes_up_to = last_size if most_planes is None else min(max(most_planes, first_size), last_size)
    without_limit = np.pi**2 / 12 * (all_planes_up_to**2 - first_size**2)
    return without_limit + (last_size - all_planes_up_to) * (most_planes or 0)


def _num_stars(first_size: float, last_size: float) -> float:
    """Return the same for Walker Stars, which have one layout for each number of planes: the number of
    divisors of a size, on average about its logarithm."""
    return (last_size - first_size) * math.log(last_size + 1)


def _num_grid_layouts(config: SynthesisConfig) -> float:
    """Return about how many layouts a grid search tries at all its orbit heights together. One with many
    satellites or many inclinations counts for several, as it takes as long."""
    first_planes, last_planes = config.num_planes_range
    num_planes = np.arange(first_planes, last_planes + 1)
    num_phasings = num_planes if config.kind == "delta" else np.ones_like(num_planes)
    fewest, most = config.sats_per_plane_range

    num_layouts = 0.0
    for orbit_height_km in config.orbit_height_values_km():
        largest_tried = np.minimum(expected_num_sats(config, orbit_height_km) // num_planes, most)
        num_sizes = np.maximum(largest_tried - fewest + 1, 0)
        mean_num_sats = num_planes * (fewest + largest_tried) / 2
        num_looked_at = mean_num_sats * config.inclination_deg.count
        num_layouts += float(np.sum(num_sizes * num_phasings * (1 + num_looked_at / SATS_OF_ONE_GRID_LAYOUT)))
    return max(num_layouts, 1.0)


def num_designs_per_height(config: SynthesisConfig) -> int:
    """Return how many rows `candidate_grid` makes. A Delta with P planes has P phasings, a Star one."""
    first, last = config.num_planes_range
    num_layouts = last - first + 1
    if config.kind == "delta":
        num_layouts = (first + last) * num_layouts // 2
    fewest, most = config.sats_per_plane_range
    return num_layouts * (most - fewest + 1) * config.inclination_deg.count
