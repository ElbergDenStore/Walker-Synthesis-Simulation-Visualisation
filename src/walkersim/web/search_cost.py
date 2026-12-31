"""How much work a search is, before it is run. The limits and the waiting times are based on it.

A search tries designs from the fewest satellites upwards and stops at the first number that covers. So it
takes long if a covering design needs many satellites: in a low orbit, for a wide band, or if satellites count
only high in the sky. Two estimates give the work: how many satellites are needed, by a closed formula, and
how many designs of the search have no more than that.

Designs that differ by their inclination only are decided together (D57). They are one layout here.

docs/server.md compares the estimate with measured searches.
"""

import math

import numpy as np

from walkersim.config import SynthesisConfig
from walkersim.geometry.satellite_view import earth_central_angle_deg

MEAN_NUM_IN_VIEW = 2.2
"""For one satellite to be in view always, about so many are in view on average. From twelve searches."""
SHARE_FOR_EACH_FURTHER = 0.8
"""Each further satellite that must be in view takes this share of the number for the first one again. From
nine searches for one to four."""
WIDENED_BY = 0.25
"""Footprints reach over the edges of the band. This share of their radius is added to it on either side."""
SATS_OF_ONE_LAYOUT = 3000
"""Looking at so many satellites, at all inclinations of a layout together, takes as long as the exact check
of one of them."""


def expected_num_sats(config: SynthesisConfig, orbit_height_km: float) -> float:
    """Return about how many satellites it takes to cover the band of a search from one orbit height.

    A footprint covers the share (1 - cos r) / 2 of the Earth, where r is its radius seen from the Earth's
    centre. The band from latitude a to b, with b the one nearer a pole, covers (sin b - sin a) / 2. The
    satellites that serve it have an inclination of about b, and are between a and b for the share
    acos(sin a / sin b) / pi of the time. So the number of satellites, times that share, times the area of a
    footprint, is the area of the band times the mean number in view. This mean grows with the number that must
    be in view always.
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


def expected_work(config: SynthesisConfig) -> float:
    """Return about how many layouts a search tries at all its orbit heights together.

    One with many satellites or many inclinations counts for several, as it takes as long. For an exact
    search, one is about 0.4 ms on one processor. A sampled one takes far longer, and how long is not known
    beforehand; its estimate is good for comparing it with other sampled searches.
    """
    first_planes, last_planes = config.num_planes_range
    num_planes = np.arange(first_planes, last_planes + 1)
    num_phasings = num_planes if config.kind == "delta" else np.ones_like(num_planes)
    fewest, most = config.sats_per_plane_range

    work = 0.0
    for orbit_height_km in config.orbit_height_values_km():
        largest_tried = np.minimum(expected_num_sats(config, orbit_height_km) // num_planes, most)
        num_sizes = np.maximum(largest_tried - fewest + 1, 0)
        mean_num_sats = num_planes * (fewest + largest_tried) / 2
        num_looked_at = mean_num_sats * config.inclination_deg.count
        work += float(np.sum(num_sizes * num_phasings * (1 + num_looked_at / SATS_OF_ONE_LAYOUT)))
    return max(work, 1.0)
