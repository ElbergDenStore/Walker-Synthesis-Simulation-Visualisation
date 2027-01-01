"""The stages of a sampled grid search: ever longer simulations that a candidate must pass one after the
other.

The first stage is short and coarse because nearly every candidate that fails does so at once: near the
smallest size that covers the region, about 9 of 10 already have a gap at the first time step, among 200
users.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache, partial

import numpy as np

from walkersim.backhaul import create_backhaul
from walkersim.config.simulation import EarthFrameName
from walkersim.config.synthesis import SynthesisConfig
from walkersim.coverage import CoverageGap, find_first_gap, simulate_coverage, time_grid
from walkersim.propagation import create_propagator
from walkersim.synthesis.candidates import design_of, zone_of
from walkersim.users import DISTRIBUTIONS, Users


@dataclass(frozen=True, kw_only=True)
class Stage:
    """Everything that sets one stage apart from the others."""

    name: str
    num_ues: int
    duration_s: float
    min_coverage_pct: float
    """Share of the time that the worst-covered user must have a satellite, in percent. 100 means no gap."""
    earth_frame: EarthFrameName
    """The axes in which the inclinations are given, a name in `propagation.EARTH_FRAMES`."""
    closer_look: bool = False
    """Whether it begins with a closer look at the pattern of the candidate (`closer_look.py`)."""

    @property
    def allows_no_gap(self) -> bool:
        """Whether a single uncovered sample rejects a candidate."""
        return self.min_coverage_pct == 100

    @property
    def begins_with_closer_look(self) -> bool:
        """Whether the closer look comes first. It looks for gaps, so a stage that allows some has none."""
        return self.closer_look and self.allows_no_gap


@dataclass(frozen=True)
class StageCheck:
    """What one stage found out about one candidate from one start time."""

    passed: bool
    num_samples: int
    """Users times time steps that were looked at. A search for the first gap ends at the gap."""
    coverage_pct: float
    """Coverage of the worst-covered user; NaN if the check ended at the first gap."""
    gap: CoverageGap | None
    """The first gap, if the candidate failed."""
    users: Users
    times_s: np.ndarray
    """Who was looked at, and when, in seconds since the start time."""


def stages_of(config: SynthesisConfig) -> tuple[Stage, Stage, Stage]:
    """Return the three stages of a configuration, all in the Earth frame `config.earth_frame`.

    To search with other stages, change these and pass them to `gridsearch`. The published paper, for
    example, read the orbits in the axes of the year 2000, but not in its first stage:

        config = load_config("configs/delta_sweep_coverage_threshold.toml")
        first, second, third = stages_of(config)
        first = dataclasses.replace(first, earth_frame="equator_of_date")
        gridsearch(config, orbit_height_m, stages=(first, second, third))
    """
    ultrafast, fast, detailed = (
        Stage(
            name=name,
            num_ues=stage.num_ues,
            duration_s=stage.duration_s,
            min_coverage_pct=stage.min_coverage_pct,
            earth_frame=config.earth_frame,
            closer_look=config.closer_look and name == "detailed",
        )
        for name, stage in zip(("ultrafast", "fast", "detailed"), config.stages(), strict=True)
    )
    return ultrafast, fast, detailed


def draw_start_times(config: SynthesisConfig, candidate_index: int, count: int) -> list[datetime]:
    """Return `count` start times of one candidate, uniformly random within the configured window.

    They depend on the seed and the candidate's index in the full grid only, not on the order of evaluation.
    A larger `count` gives the same start times and then more.
    """
    random = np.random.default_rng([config.seed, candidate_index])
    offsets_s = (random.random(count) - 0.5) * config.start_time_window_s
    return [config.start_time_utc + timedelta(seconds=offset_s) for offset_s in offsets_s.tolist()]


def check_stage(
    config: SynthesisConfig,
    orbit_height_m: float,
    candidate: np.void,
    stage: Stage,
    start_time_utc: datetime,
    num_threads: int | None = 1,
) -> StageCheck:
    """Simulate one candidate (an element of `candidate_grid`) for one stage from one start time."""
    orbits = design_of(config, orbit_height_m, candidate).orbits(zone_of(config))
    propagator = create_propagator(config.propagator, orbits, start_time_utc, stage.earth_frame)
    backhaul = None
    if config.backhaul is not None:
        backhaul = create_backhaul(config.backhaul, config.kind, orbits, int(candidate["num_planes"]))
    users, times_s = stage_samples(config, stage, int(candidate["index"]), start_time_utc)
    problem = (propagator, users.latitude_deg, users.longitude_deg, times_s, config.min_elevation_deg)
    all_samples = len(users) * len(times_s)
    found = partial(StageCheck, users=users, times_s=times_s)

    if stage.allows_no_gap:
        gap = find_first_gap(*problem, num_threads, backhaul)
        if gap is None:
            return found(True, all_samples, 100.0, None)
        return found(False, (gap.time_step + 1) * len(users), np.nan, gap)

    coverage_pct = simulate_coverage(*problem, num_threads, backhaul).worst_coverage_pct
    if coverage_pct >= stage.min_coverage_pct:
        return found(True, all_samples, coverage_pct, None)
    return found(False, all_samples, coverage_pct, find_first_gap(*problem, num_threads, backhaul))


def stage_samples(
    config: SynthesisConfig, stage: Stage, candidate_index: int, start_time_utc: datetime
) -> tuple[Users, np.ndarray]:
    """Return the users of a stage, and the moments at which it looks in seconds since the start time.

    Every user lies in the region of the configuration, its edges included. A gap that any stage finds is
    therefore a gap in the region, also if the users of a later stage all miss it.

    Random moments follow from the seed, the candidate's index and the start time, so they can be drawn again
    to show a gap. There is one in each step of `config.sample_time_s`. So they fall all over the pattern of
    the satellites, however long it takes to repeat, and all over the days that the stage lasts.
    """
    users, steps_s = _samples(
        config.latitude_range_deg,
        config.longitude_range_deg,
        stage.num_ues,
        stage.duration_s,
        config.sample_time_s,
        config.user_layout,
    )
    if config.moment_layout == "even":
        return users, steps_s
    start_us = (start_time_utc - datetime.min.replace(tzinfo=UTC)) // timedelta(microseconds=1)
    random = np.random.default_rng([config.seed, candidate_index, start_us])
    return users, steps_s + config.sample_time_s * random.random(len(steps_s))


@lru_cache(maxsize=16)
def _samples(
    latitude_range_deg: tuple[float, float],
    longitude_range_deg: tuple[float, float],
    num_ues: int,
    duration_s: float,
    sample_time_s: float,
    user_layout: str,
) -> tuple[Users, np.ndarray]:
    """Return users and even time steps. They are kept, because all candidates of a search share them."""
    users = DISTRIBUTIONS[user_layout].place(latitude_range_deg, longitude_range_deg, num_ues=num_ues)
    return users, time_grid(duration_s, sample_time_s)
