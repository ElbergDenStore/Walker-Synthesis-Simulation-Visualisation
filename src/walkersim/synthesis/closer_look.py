"""Where a constellation comes closest to a gap: a look at one repeat of its pattern, closer and closer.

    lowest = look_closer(config, orbit_height_m, candidate)
    lowest.elevation_deg        # of the highest satellite, at the worst place and moment that was found

**Why the stages are not enough.** When the satellites of a plane have moved up by one, after a few minutes, a
Walker constellation has the same pattern again, only turned about the Earth's axis. The stages look every 660
seconds, and every simulation begins with the same pattern: another start time turns the Earth and not the
satellites. So 20 start times show no more of the pattern than one, and that is little if 660 seconds are
nearly a simple fraction of its repeat. A Delta of 110 satellites in 10 planes from 800 km repeats it after
550 seconds. In 92 million samples its gaps did not show, though in them the highest satellite stands 0.56
degrees too low.

**What this does instead.** It spreads places over all latitudes and longitudes of the region and moments over
one whole repeat, `STEP_deg` apart. In each strip of `STRIP_deg` of latitude it then goes to the place and the
moment at which the highest satellite stood lowest, and looks around it in ever finer steps.

**How good that is.** On perfect circles the exact check knows the answer. Of 107 Deltas with a shallow gap
that had passed the short stages, this missed 1, and the last stage from 20 start times missed 21. For 175
designs, good and bad, it found the lowest elevation to 0.001 degrees mostly, and to 0.03 at worst. So it is
evidence too: another low point of the same strip can go unseen.

With the Sun and the Moon, which SGP4 has from 5900 km up, the pattern changes over months, and the look holds
for its beginning. A satellite counts here with or without a connection to the ground.
"""

import math
from dataclasses import dataclass

import numpy as np

from walkersim._core import Propagator
from walkersim.config.synthesis import SynthesisConfig
from walkersim.coverage import find_first_gap
from walkersim.exact_coverage.exact_check import mean_motion_rad_s
from walkersim.propagation import create_propagator
from walkersim.synthesis.candidates import design_of, zone_of
from walkersim.synthesis.evaluation import SEEN_CLOSER, Rejection

STEP_deg = 0.2
"""Between two places on the ground, and the way of a satellite along its orbit between two moments."""
STRIP_deg = 0.5
"""Each low point of a design returns at a latitude of its own, mostly alone in such a strip."""
NUM_TIMES_FINER = 12
"""Each time it looks half as far around the lowest point, from `STEP_deg` down to 10 m on the ground."""
STEPS_TO_EACH_SIDE = 3
"""Of the places and moments around it. So the next look can still go half as far to either side."""
LONGER_BY = 1.01
"""Real orbits take up to a few thousandths more or less for a turn than a circle of the same height."""
HIGHEST_deg, AROUND_THE_EARTH_deg = 90.0, 360.0


@dataclass(frozen=True)
class LowestPoint:
    """The place and moment at which the highest satellite was found to stand lowest."""

    elevation_deg: float
    latitude_deg: float
    longitude_deg: float
    seconds_since_start: float
    """Since `start_time_utc` of the configuration."""
    num_samples: int
    """Places times moments that were looked at in all."""


def look_closer(config: SynthesisConfig, orbit_height_m: float, candidate: np.void) -> LowestPoint:
    """Return the lowest point of a candidate, an element of `candidate_grid`, as described above. The look
    ends at the first gap that it meets."""
    design = design_of(config, orbit_height_m, candidate)
    propagator = create_propagator(
        config.propagator, design.orbits(zone_of(config)), config.start_time_utc, config.earth_frame
    )
    between_sats_deg = 360 / design.sats_per_plane
    seconds_per_degree = math.radians(1) / mean_motion_rad_s(design.orbit_radius_m)
    moments_s = np.arange(0, between_sats_deg * LONGER_BY + STEP_deg, STEP_deg) * seconds_per_degree

    south_deg, north_deg = config.latitude_range_deg
    edges_deg = np.linspace(south_deg, north_deg, max(math.ceil((north_deg - south_deg) / STRIP_deg), 1) + 1)
    lowest, num_samples = None, 0
    for strip_deg in zip(edges_deg[:-1], edges_deg[1:], strict=True):
        reach = np.array([STEP_deg, _longitude_step_deg(strip_deg), STEP_deg * seconds_per_degree])
        axes = [
            _with_both_ends(*strip_deg, STEP_deg),
            _with_both_ends(*_longitudes_deg(config, design.num_planes), reach[1]),
            moments_s,
        ]
        for _ in range(NUM_TIMES_FINER + 1):
            point = _lowest_of(propagator, *axes)
            num_samples += math.prod(map(len, axes))
            if lowest is None or point[0] < lowest[0]:
                lowest = point
            if lowest[0] < config.min_elevation_deg:
                return LowestPoint(*lowest, num_samples)
            axes = _around(point[1:], reach, config)
            reach = reach / 2
    return LowestPoint(*lowest, num_samples)


def gap_at(
    lowest: LowestPoint, config: SynthesisConfig, *, stage: int, num_samples_before: int = 0
) -> Rejection:
    """Return the gap that a look has met in the form in which the search records gaps, as one of a stage."""
    return Rejection(
        stage=stage,
        start_time=SEEN_CLOSER,
        num_samples=num_samples_before + lowest.num_samples,
        start_time_utc=config.start_time_utc,
        seconds_since_start=lowest.seconds_since_start,
        latitude_deg=lowest.latitude_deg,
        longitude_deg=(lowest.longitude_deg + 180) % 360 - 180,
        best_elevation_deg=lowest.elevation_deg,
        num_in_view=0,
    )


def _longitudes_deg(config: SynthesisConfig, num_planes: int) -> tuple[float, float]:
    """Return the longitudes to look at. Around the whole Earth, a Walker Delta looks the same from one plane
    to the next, but for the stage of its repeat."""
    west_deg, east_deg = config.longitude_range_deg
    if config.kind == "delta" and east_deg - west_deg == AROUND_THE_EARTH_deg:
        return west_deg, west_deg + AROUND_THE_EARTH_deg / num_planes
    return west_deg, east_deg


def _longitude_step_deg(strip_deg: tuple[float, float]) -> float:
    """Return how many degrees of longitude are `STEP_deg` on the ground, in the widest row of a strip."""
    nearest_to_equator_deg = min(map(abs, strip_deg))
    return STEP_deg / max(math.cos(math.radians(nearest_to_equator_deg)), STEP_deg / 90)


def _with_both_ends(first: float, last: float, step: float) -> np.ndarray:
    return np.linspace(first, last, math.ceil(round((last - first) / step, 9)) + 1)


def _around(
    center: tuple[float, float, float], reach: np.ndarray, config: SynthesisConfig
) -> list[np.ndarray]:
    """Return the values of latitude, longitude and time up to `reach` from a point. None leaves the
    region."""
    steps = np.linspace(-1, 1, 2 * STEPS_TO_EACH_SIDE + 1)
    latitudes_deg, longitudes_deg, moments_s = (
        middle + steps * distance for middle, distance in zip(center, reach, strict=True)
    )
    west_deg, east_deg = config.longitude_range_deg
    if east_deg - west_deg < AROUND_THE_EARTH_deg:
        longitudes_deg = longitudes_deg.clip(west_deg, east_deg)
    limits = (latitudes_deg.clip(*config.latitude_range_deg), longitudes_deg, moments_s.clip(0))
    return [np.unique(values) for values in limits]


def _lowest_of(
    propagator: Propagator, latitudes_deg: np.ndarray, longitudes_deg: np.ndarray, moments_s: np.ndarray
) -> tuple[float, float, float, float]:
    """Return the lowest elevation of the highest satellite over all these places and moments, then its
    latitude, longitude and time.

    The simulation finds the first place at which nothing stands above a limit, and says how high the highest
    satellite was. That is the next limit, until nothing is lower.
    """
    latitude_deg, longitude_deg = (
        axis.ravel() for axis in np.meshgrid(latitudes_deg, longitudes_deg, indexing="ij")
    )
    lowest, first = None, 0
    while first < len(moments_s):
        limit_deg = HIGHEST_deg if lowest is None else lowest[0]
        gap = find_first_gap(propagator, latitude_deg, longitude_deg, moments_s[first:], limit_deg, 1)
        if gap is None:
            break
        first += gap.time_step
        place = float(latitude_deg[gap.ue]), float(longitude_deg[gap.ue])
        lowest = gap.best_elevation_deg, *place, float(moments_s[first])
        first += 1
    return lowest
