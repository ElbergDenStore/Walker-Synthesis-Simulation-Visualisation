"""How long a search takes, before it is run. The limits and the waiting times are based on it.

A search for the smallest constellation settles sizes from the fewest satellites upwards until a number is
enough. So it takes long if many satellites are needed: from a low orbit, for a wide band, for several in
view, or if satellites count only high in the sky. A closed formula gives about how many are needed
(`expected_num_sats`), and from that follows how many layouts are smaller. A layout is a number of planes, of
satellites in each and a phasing; all its inclinations are settled together. A search for the highest
elevation is told the number of satellites, so nothing has to be guessed (`_seconds_for_best_elevation`).

**A limit of planes** shortens the search for Deltas, whose layouts grow with the number of planes. For Stars
the estimate leaves it out. A Star has a single layout for each number of planes, and those with more than 25
take little time: with up to 25 planes and without a limit, the best elevation of 300 satellites over the
whole Earth took 325 and 326 seconds, and the fewest satellites from 30 degrees upwards 47 and 58. Only for a
limit of a few planes is the estimate clearly too long.

The numbers were fitted to measured searches; docs/server.md compares the two. The unit is a second of one
processor of the machine on which they were measured.
"""

import math

import numpy as np

from walkersim.config import BestElevationConfig, SmallestSearchConfig, SynthesisConfig
from walkersim.geometry.northern_image import northern_image_deg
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

SECONDS_PER_SAT, SATS_THAT_DOUBLE_PROOFS = 0.08, 250
SECONDS_PER_BEST_DELTA = 0.0008
SECONDS_PER_BEST_STAR, STAR_IN_WIDE_BAND = 0.00045, 6
"""Of the search for the highest elevation of so many satellites (`_seconds_for_best_elevation`)."""
NEAR_EQUATOR_deg, LONGER_NEAR_EQUATOR = 30.0, 2.5
"""It takes so many times as long for a band that ends before this latitude. There many designs are about
equally good, and each takes a proof."""
SHARE_FOR_EXACTLY_SO_MANY = 0.15
"""If fewer satellites do better than all, it also looks for the best that uses all."""

SECONDS_PER_SAT_WITH_SGP4, SECONDS_PER_SAT_OF_DELTAS = 0.10, 0.08
SATS_THAT_DOUBLE_TESTS = 67
"""Of the test with SGP4 after a search (`_seconds_with_sgp4`): the thorough test of the design that is shown,
and the grid of the Deltas, whose tests take longer with more satellites. The grid of the Stars takes hardly
any."""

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
    return seconds + (_seconds_with_sgp4(config) if config.test_with_sgp4 else 0)


def _seconds_with_sgp4(config: SmallestSearchConfig) -> float:
    """Return about how long the test with SGP4 takes that follows a search, at the orbit height that needs
    the fewest satellites (`synthesis/smallest/sgp4_grid.py`)."""
    num_sats = expected_num_sats(config, max(config.orbit_height_values_km()))
    seconds = SECONDS_PER_SAT_WITH_SGP4 * num_sats
    if "delta" in config.kinds:
        seconds += SECONDS_PER_SAT_OF_DELTAS * num_sats * (1 + num_sats / SATS_THAT_DOUBLE_TESTS)
    return seconds


def _seconds_for_best_elevation(config: BestElevationConfig) -> float:
    """Return about how long the search for the highest elevation of so many satellites takes.

    It goes through every number of planes with nearly all satellites, whatever the orbit height is. A Delta
    has as many phasings as planes, so its layouts grow with the number of satellites times that of planes. To
    these comes the proof of each better design, which grows with its satellites. A Star has one phasing, but
    the best distance between its planes takes long to prove for a wide band, with few planes above all. So a
    limit of planes does not count for Stars (see above).
    """
    num_sats, num_planes = config.num_sats, min(config.num_sats, config.max_num_planes or config.num_sats)
    near_deg, far_deg = northern_image_deg(config.latitude_range_deg)
    share_of_earth = math.sin(math.radians(far_deg)) - math.sin(math.radians(near_deg))
    seconds = 0.0
    if "delta" in config.kinds:
        per_layout = SECONDS_PER_BEST_DELTA * (1 + num_sats / SATS_THAT_DOUBLE_IT)
        seconds += per_layout * num_sats * num_planes
        proofs = SECONDS_PER_SAT * num_sats * (1 + (num_sats / SATS_THAT_DOUBLE_PROOFS) ** 2)
        seconds += proofs * (1 + share_of_earth)
    if "star" in config.kinds:
        seconds += SECONDS_PER_BEST_STAR * (1 + STAR_IN_WIDE_BAND * share_of_earth) * num_sats**2
    if far_deg <= NEAR_EQUATOR_deg:
        seconds *= LONGER_NEAR_EQUATOR
    num_heights = len(set(config.orbit_height_values_km()))
    return num_heights * (SECONDS_PER_HEIGHT + (1 + SHARE_FOR_EXACTLY_SO_MANY) * seconds)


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
    divisors of a size, on average about its logarithm. A limit of planes saves little (see above) and is left
    out."""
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
        last_size = min(expected_num_sats(config, orbit_height_km), config.max_num_sats or math.inf)
        largest_tried = np.minimum(last_size // num_planes, most)
        num_sizes = np.maximum(largest_tried - fewest + 1, 0)
        mean_num_sats = num_planes * (fewest + largest_tried) / 2
        num_looked_at = mean_num_sats * config.inclination_deg.count
        num_layouts += float(np.sum(num_sizes * num_phasings * (1 + num_looked_at / SATS_OF_ONE_GRID_LAYOUT)))
    return max(num_layouts, 1.0)


def num_designs_per_height(config: SynthesisConfig) -> int:
    """Return how many rows `candidate_grid` makes. A Delta with P planes has P phasings, a Star one, but
    there may be several distances between its planes."""
    first, last = config.num_planes_range
    num_planes = np.arange(first, last + 1)
    fewest, most = config.sats_per_plane_range
    largest = np.full_like(num_planes, most)
    if config.max_num_sats is not None:
        largest = np.minimum(largest, config.max_num_sats // num_planes)
    per_size = num_planes if config.kind == "delta" else np.ones_like(num_planes)
    if config.seam_ratio is not None:
        per_size = np.where(num_planes > 1, config.seam_ratio.count, 1)
    return int(np.sum(per_size * np.maximum(largest - fewest + 1, 0))) * config.inclination_deg.count
