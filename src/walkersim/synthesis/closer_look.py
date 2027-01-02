"""Where a constellation comes closest to a gap: a look at one repeat of its pattern, closer and closer.

    lowest = look_closer(config, orbit_height_m, candidate)
    lowest.elevation_deg        # of the highest satellite, at the worst place and moment found

**Why the stages are not enough.** A stage looks from thousands of places at thousands of moments. A shallow
gap is so small and short that all of them can miss it, however they are spread.

**What this does instead.** When the satellites of a plane have moved up by one, after a few minutes, a
Walker constellation has the same pattern again, only turned about the Earth's axis. So one repeat shows
everything there is. The look spreads places over the latitudes and longitudes of the region and moments over
that repeat, `STEP_deg` apart. It takes this in parts, strips of `STRIP_deg` of latitude and `PARTS` of each.
In each part it goes to the place and the moment at which the highest satellite stood lowest, and looks
around it in ever finer steps. It ends after the round in which it meets a gap.

**If the region has not all longitudes**, each repeat of the pattern comes over another part of the Earth,
and the region sees all of it within a day. If the region is narrower than what shows the whole pattern at
once, the look goes on for so many repeats, and takes up to three times as long. For a Delta that is the
distance between two planes and the Earth's turn in one repeat, otherwise all longitudes (`needed_deg` in
`_what_shows_the_whole_pattern`). A region that is narrower than the Earth turns in one repeat, which is 2
to 4 degrees with 14 to 7 satellites in a plane, does not see everything in a day, and part of the pattern
stays unseen.

**How good that is.** On perfect circles the exact check knows the answer.

- Of 121 Deltas with a shallow gap that had passed the short stages, this missed 1. The long stage alone
  missed 41 from 3 start times and 14 from 20 (`tools/known_gaps.py`).
- In 1925 random Deltas, good and bad, the lowest elevation that it found was too high by more than 0.001
  degrees in 125, by more than 0.01 in 27, and by 0.043 at worst. Mostly it had then followed another low
  point of the same part, or had stopped in the narrow valley that leads to the lowest one.

So it is evidence too.

**What changes the pattern.** With the Sun and the Moon, which SGP4 has from 5900 km up, it changes over
months, and the look holds for its beginning. Orbits given in the axes of the year 2000 (`earth_frame =
"iau_2006"`) are not quite alike about the Earth's own axis. Then the look takes all longitudes also of a
Delta. On circles one repeat still shows everything, but for the motion of the axis during the years. With
SGP4, planes that are tilted a little differently slowly drift apart, and the look again holds for the
beginning. A satellite counts here with or without a connection to the ground.
"""

import math
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import product

import numpy as np

from walkersim._core import Propagator
from walkersim.config.synthesis import SynthesisConfig
from walkersim.constants import EARTH_ROTATION_RATE_rad_s
from walkersim.coverage import find_first_gap
from walkersim.exact_coverage.exact_check import EARTH_AXIS_FRAME, mean_motion_rad_s
from walkersim.propagation import create_propagator
from walkersim.synthesis.candidates import design_of, zone_of
from walkersim.synthesis.evaluation import SEEN_CLOSER, Rejection

STEP_deg = 0.2
"""Between two places on the ground, and the way of a satellite along its orbit between two moments."""
STRIP_deg = 0.5
"""Height of a strip of latitude. Each low point of a design returns at a latitude of its own."""
PARTS = 4
"""Each strip is looked at in this many parts of its longitudes, times as many of the moments. In each part,
the lowest point is followed. So two low points of a strip are mostly both followed."""
MOST_BETWEEN_STEPS_deg = 1.0
"""How much lower than at the nearest place and moment the highest satellite can stand between two steps. A
part is passed over if nothing in it could then be lower than what was found elsewhere."""
NUM_TIMES_CLOSER, CLOSER_BY = 20, 0.7
"""The reach of each next look around the lowest point, as a share of the one before. The first reaches
`STEP_deg` to every side, the last 20 m on the ground."""
STEPS_TO_EACH_SIDE = 3
"""Of the places and moments around it. So the next look can still go nearly as far to either side."""
LONGER_BY = 1.01
"""Real orbits take up to a few thousandths more or less for a turn than a circle of the same height."""
EARTH_TURN_deg_per_s = math.degrees(EARTH_ROTATION_RATE_rad_s)
DRIFT_OF_PLANES = 0.03
"""Real orbital planes turn about the Earth's axis too, by up to 10 degrees a day to either side. That is this
share of the Earth's own turn."""
ZENITH_deg, AROUND_THE_EARTH_deg = 90.0, 360.0

Axes = list[np.ndarray]
"""Latitudes, longitudes and moments to look at, every one of them with every other."""
Point = tuple[float, float, float, float]
"""The elevation of the highest satellite, then the latitude, longitude and time at which it stands there."""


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
    """Return the lowest point of a candidate, an element of `candidate_grid`, as described above.

    If it meets a gap, the look ends with the round in which it did, at the lowest point of that round.
    """
    design = design_of(config, orbit_height_m, candidate)
    propagator = create_propagator(
        config.propagator, design.orbits(zone_of(config)), config.start_time_utc, config.earth_frame
    )
    seconds_per_degree = math.radians(1) / mean_motion_rad_s(design.orbit_radius_m)
    repeat_deg = 360 / design.sats_per_plane
    longitudes_deg, num_repeats = _what_shows_the_whole_pattern(
        config, design.num_planes, earth_turn_deg=EARTH_TURN_deg_per_s * repeat_deg * seconds_per_degree
    )
    moments_s = np.arange(0, num_repeats * repeat_deg * LONGER_BY + STEP_deg, STEP_deg) * seconds_per_degree

    south_deg, north_deg = config.latitude_range_deg
    edges_deg = np.linspace(south_deg, north_deg, max(math.ceil((north_deg - south_deg) / STRIP_deg), 1) + 1)
    lowest, num_samples = None, 0
    for strip_deg in zip(edges_deg[:-1], edges_deg[1:], strict=True):
        step_deg = _longitude_step_deg(strip_deg)
        reach = np.array([STEP_deg, step_deg, STEP_deg * seconds_per_degree])
        for some_longitudes_deg, some_moments_s in _parts(
            _with_both_ends(*longitudes_deg, step_deg), moments_s, num_repeats
        ):
            axes = [_with_both_ends(*strip_deg, STEP_deg), some_longitudes_deg, some_moments_s]
            limit_deg = ZENITH_deg if lowest is None else lowest[0] + MOST_BETWEEN_STEPS_deg
            point, num_looked_at = _follow(propagator, axes, reach, limit_deg, config)
            num_samples += num_looked_at
            if point is not None and (lowest is None or point[0] < lowest[0]):
                lowest = point
                if lowest[0] < config.min_elevation_deg:
                    return LowestPoint(*lowest, num_samples)
    return LowestPoint(*lowest, num_samples)


def gap_at(lowest: LowestPoint, config: SynthesisConfig, *, stage: int, num_samples: int) -> Rejection:
    """Return the gap that a look has met in the form in which the search records gaps, as one of a stage.
    `num_samples` counts also what was looked at before."""
    return Rejection(
        stage=stage,
        start_time=SEEN_CLOSER,
        num_samples=num_samples,
        start_time_utc=config.start_time_utc,
        seconds_since_start=lowest.seconds_since_start,
        latitude_deg=lowest.latitude_deg,
        longitude_deg=(lowest.longitude_deg + 180) % 360 - 180,
        best_elevation_deg=lowest.elevation_deg,
        num_in_view=0,
    )


def _what_shows_the_whole_pattern(
    config: SynthesisConfig, num_planes: int, earth_turn_deg: float
) -> tuple[tuple[float, float], int]:
    """Return the longitudes to look at, first and last, and for how many repeats of the pattern.
    `earth_turn_deg` is how far the Earth turns in one.

    *How many longitudes one repeat takes.* All 360 degrees always do. A Delta about the Earth's own axis
    takes less. It looks the same from one plane to the next, but at another moment of its repeat. The place
    that stands for another one is therefore one or more plane distances away and also earlier or later, and
    until then the Earth has turned on, by no more than `earth_turn_deg`. So that much is added to the
    distance between two planes.

    *If the region has fewer.* With each repeat the same pattern comes back further west, by the Earth's turn.
    So a piece of the region as wide as that turn sees in the next repeat what was beside it in this one,
    and after a day at most it has seen everything. A region that is narrower than one such turn leaves out
    the rest of each.
    """
    west_deg, east_deg = config.longitude_range_deg
    needed_deg = AROUND_THE_EARTH_deg
    if config.kind == "delta" and config.earth_frame == EARTH_AXIS_FRAME:
        between_planes_deg = AROUND_THE_EARTH_deg / num_planes
        needed_deg = min(between_planes_deg + earth_turn_deg * (1 + DRIFT_OF_PLANES), needed_deg)
    if east_deg - west_deg >= needed_deg:
        return (west_deg, west_deg + needed_deg), 1
    piece_deg = min(earth_turn_deg * (1 + DRIFT_OF_PLANES), east_deg - west_deg)
    num_more = math.ceil((needed_deg - piece_deg) / (earth_turn_deg * (1 - DRIFT_OF_PLANES)))
    return (west_deg, west_deg + piece_deg), 1 + num_more


def _longitude_step_deg(strip_deg: tuple[float, float]) -> float:
    """Return how many degrees of longitude are `STEP_deg` on the ground, in the widest row of a strip."""
    nearest_to_equator_deg = min(map(abs, strip_deg))
    return STEP_deg / max(math.cos(math.radians(nearest_to_equator_deg)), STEP_deg / 90)


def _with_both_ends(first: float, last: float, step: float) -> np.ndarray:
    return np.linspace(first, last, math.ceil(round((last - first) / step, 9)) + 1)


def _parts(
    longitudes_deg: np.ndarray, moments_s: np.ndarray, num_repeats: int
) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Return `PARTS` parts of the longitudes, each with as many of the moments. Over many repeats the
    longitudes are few and the moments many. Then there are as many parts in all, but of the moments only."""
    num_parts = (PARTS, PARTS) if num_repeats == 1 else (1, PARTS**2)
    of_longitudes, of_moments = (
        [part for part in np.array_split(values, number) if len(part)]
        for values, number in zip((longitudes_deg, moments_s), num_parts, strict=True)
    )
    return product(of_longitudes, of_moments)


def _follow(
    propagator: Propagator, axes: Axes, reach: np.ndarray, limit_deg: float, config: SynthesisConfig
) -> tuple[Point | None, int]:
    """Return the lowest point of a part after looking around it closer and closer, and how many samples that
    took. None if nothing in the part is below `limit_deg`. At a gap it goes no closer."""
    lowest, num_samples = None, 0
    for _ in range(NUM_TIMES_CLOSER + 1):
        num_samples += math.prod(map(len, axes))
        # Until something is lower, it goes on around the point that it has.
        lowest = _lowest_of(propagator, axes, limit_deg) or lowest
        if lowest is None or lowest[0] < config.min_elevation_deg:
            break
        limit_deg = lowest[0]
        axes = _around(lowest[1:], reach, config)
        reach = reach * CLOSER_BY
    return lowest, num_samples


def _around(center: tuple[float, float, float], reach: np.ndarray, config: SynthesisConfig) -> Axes:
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


def _lowest_of(propagator: Propagator, axes: Axes, limit_deg: float) -> Point | None:
    """Return the lowest point of all these places and moments, or None if none is below `limit_deg`.

    The simulation finds the first moment at which some place has nothing above a limit, and says how high the
    highest satellite stood there. That is the next limit, until nothing is lower.
    """
    latitudes_deg, longitudes_deg, moments_s = axes
    latitude_deg, longitude_deg = (
        axis.ravel() for axis in np.meshgrid(latitudes_deg, longitudes_deg, indexing="ij")
    )
    lowest, first = None, 0
    while first < len(moments_s):
        gap = find_first_gap(propagator, latitude_deg, longitude_deg, moments_s[first:], limit_deg, 1)
        if gap is None:
            break
        first += gap.time_step
        place = float(latitude_deg[gap.ue]), float(longitude_deg[gap.ue])
        limit_deg = gap.best_elevation_deg
        lowest = limit_deg, *place, float(moments_s[first])
        first += 1
    return lowest
