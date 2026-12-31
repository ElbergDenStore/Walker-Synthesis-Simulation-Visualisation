"""Is a gap of known size found as often as the paper's confidence formula says?

The formula (equation (9) of the paper) gives N independent samples the probability 1 - (1 - f_A f_T)^N to
meet a gap that takes the share f_A of the area for the share f_T of the time. The stages do not take
independent samples: every time step looks at the same regular grid of users. Two experiments compare them.

**Masks** (`detection_of_mask`). No satellites: a round cap with the share f_A of the zone is uncovered for
the share f_T of the time, and the grid of a stage meets it or not. Both shares are chosen freely.

- `fixed`: the cap stays at one place, and its time is one interval. This is the worst case for the formula.
- `moving`: at each time step the cap is present with probability f_T, at a new longitude. This is how gaps
  of a constellation behave: they come back at certain phases, and the Earth has turned meanwhile.

**Raised limit** (`detection_in_stages`). A design that is proven to cover gets a slightly higher minimum
elevation, so that gaps of a chosen size open at its weakest points. The stages of the grid search then
simulate it from many random start times.
"""

import math
from dataclasses import dataclass, replace
from datetime import timedelta

import numpy as np

from walkersim.certification.gap_size import GapSize, measure_gaps
from walkersim.coverage import find_first_gap, time_grid
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement, check_exactly
from walkersim.propagation import kepler_propagator
from walkersim.synthesis.stages import Stage
from walkersim.users import equal_area_users

START_TIME_WINDOW_s = 172_800.0


@dataclass(frozen=True)
class Detection:
    """How often a gap was met, and how often the formula says it is."""

    num_trials: int
    num_detected: int
    predicted_probability: float

    @property
    def measured_probability(self) -> float:
        return self.num_detected / self.num_trials


def predicted_detection(area_time_share: float, num_ues: int, num_steps: int) -> float:
    """Return 1 - (1 - f_A f_T)^N with N = users times time steps (equation (9) of the paper)."""
    return -math.expm1(num_ues * num_steps * math.log1p(-area_time_share))


def detection_of_mask(
    latitude_range_deg: tuple[float, float],
    num_ues: int,
    num_steps: int,
    area_share: float,
    time_share: float,
    is_moving: bool,
    num_trials: int,
    seed: int,
) -> Detection:
    """Plant a cap `num_trials` times at random and count how often the grid of a stage meets it."""
    random = np.random.default_rng(seed)
    users = _directions(*_grid(latitude_range_deg, num_ues))
    south, north = np.sin(np.radians(latitude_range_deg))
    # A cap of angular radius c has the area 2 pi (1 - cos c), the zone 2 pi (sin north - sin south).
    cos_radius = 1 - area_share * (north - south)

    num_detected = 0
    for _ in range(num_trials):
        latitude_deg = _random_cap_latitude(random, latitude_range_deg, math.acos(cos_radius))
        if is_moving:
            num_steps_with_gap = random.binomial(num_steps, time_share)
            num_places = num_steps_with_gap
        else:
            # Steps at 0, 1, 2, ... meet an interval of length L that starts at random within the duration.
            interval_start = random.uniform(0, num_steps * (1 - time_share))
            interval_end = interval_start + num_steps * time_share
            num_steps_with_gap = math.floor(interval_end) - math.ceil(interval_start) + 1
            num_places = 1
        longitude_deg = random.uniform(-180, 180, num_places)
        caps = _directions(np.full(num_places, latitude_deg), longitude_deg)
        is_met = num_steps_with_gap > 0 and _any_user_in_a_cap(users, caps, cos_radius)
        num_detected += is_met
    return Detection(
        num_trials, num_detected, predicted_detection(area_share * time_share, num_ues, num_steps)
    )


def elevation_that_opens_gaps(
    design: Design, zone: ZoneRequirement, area_time_share: float
) -> tuple[ZoneRequirement, GapSize]:
    """Return the zone with the minimum elevation at which the gaps take the given share, and their size.

    Found by bisection between the elevation at which the design just covers and two degrees more, until the
    share is within 3 % of the wanted one.
    """
    if not check_exactly(design, zone).is_covered:
        raise ValueError("gaps can only be planted in a design that covers")
    lower_deg, upper_deg = zone.min_elevation_deg, zone.min_elevation_deg + 2
    while True:
        middle = replace(zone, min_elevation_deg=(lower_deg + upper_deg) / 2)
        gaps = measure_gaps(design, middle)
        if abs(gaps.area_time_share / area_time_share - 1) < 0.03:
            return middle, gaps
        if gaps.area_time_share < area_time_share:
            lower_deg = middle.min_elevation_deg
        else:
            upper_deg = middle.min_elevation_deg


def detection_in_stages(
    design: Design,
    zone: ZoneRequirement,
    stages: tuple[Stage, ...],
    sample_time_s: float,
    area_time_share: float,
    num_trials: int,
    seed: int,
) -> list[Detection]:
    """Simulate a design with known gaps in each stage from random start times; one entry per stage.

    One uncovered sample counts as a detection. In the paper's stages it lowers the coverage of its user below
    each of the three thresholds, because a stage has at most 2147 time steps.
    """
    start_offsets_s = (np.random.default_rng(seed).random(num_trials) - 0.5) * START_TIME_WINDOW_s
    orbits = design.orbits(zone)
    detections = []
    for stage in stages:
        latitude_deg, longitude_deg = _grid(zone.latitude_range_deg, stage.num_ues)
        times_s = time_grid(stage.duration_s, sample_time_s, stage.include_stop_time)
        num_detected = 0
        for offset_s in start_offsets_s:
            propagator = kepler_propagator(
                orbits, zone.start_time_utc + timedelta(seconds=offset_s), zone.earth_frame
            )
            gap = find_first_gap(
                propagator, latitude_deg, longitude_deg, times_s, zone.min_elevation_deg, num_threads=1
            )
            num_detected += gap is not None
        predicted = predicted_detection(area_time_share, stage.num_ues, len(times_s))
        detections.append(Detection(num_trials, num_detected, predicted))
    return detections


def _grid(latitude_range_deg: tuple[float, float], num_ues: int) -> tuple[np.ndarray, np.ndarray]:
    users = equal_area_users(latitude_range_deg, (-180.0, 180.0), num_ues)
    return users.latitude_deg, users.longitude_deg


def _directions(latitude_deg: np.ndarray, longitude_deg: np.ndarray) -> np.ndarray:
    """Return unit vectors `[place, xyz]`."""
    latitude, longitude = np.radians(latitude_deg), np.radians(longitude_deg)
    return np.stack(
        [np.cos(latitude) * np.cos(longitude), np.cos(latitude) * np.sin(longitude), np.sin(latitude)], axis=1
    )


def _random_cap_latitude(
    random: np.random.Generator, latitude_range_deg: tuple[float, float], radius_rad: float
) -> float:
    """Return a latitude, evenly random by area, at which the whole cap lies within the zone."""
    south, north = np.radians(latitude_range_deg)
    return math.degrees(math.asin(random.uniform(math.sin(south + radius_rad), math.sin(north - radius_rad))))


def _any_user_in_a_cap(users: np.ndarray, caps: np.ndarray, cos_radius: float) -> bool:
    """Return whether any user is within the radius of any cap centre; a thousand caps at a time."""
    return any(
        bool((users @ caps[first : first + 1000].T >= cos_radius).any())
        for first in range(0, len(caps), 1000)
    )
