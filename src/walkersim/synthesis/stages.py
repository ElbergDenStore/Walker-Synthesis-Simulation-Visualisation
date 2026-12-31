"""The stages of a sampled grid search: ever longer simulations that a candidate must pass one after the
other.

The first stage is short and coarse because nearly every candidate that fails does so at once: near the
smallest size that covers the region, more than 9 of 10 already have a gap at the first time step, among 200
users. Spreading these samples over more time, or starting with the users at the edges of the region, finds
gaps no sooner.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache

import numpy as np

from walkersim import _core
from walkersim.backhaul import create_backhaul
from walkersim.config.simulation import EarthFrameName
from walkersim.config.synthesis import SynthesisConfig, UserLayout
from walkersim.coverage import CoverageGap, find_first_gap, simulate_coverage, time_grid
from walkersim.propagation import create_propagator, walker_delta_orbits, walker_star_orbits
from walkersim.synthesis.plane_spacing import latitude_nearest_equator_deg
from walkersim.users import Users, equal_area_users, spiral_users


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
    include_stop_time: bool
    """Whether the end of the stage is a time step even if it is not a whole number of samples away."""

    @property
    def allows_no_gap(self) -> bool:
        """Whether a single uncovered sample rejects a candidate."""
        return self.min_coverage_pct == 100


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


def stages_of(config: SynthesisConfig) -> tuple[Stage, Stage, Stage]:
    """Return the three stages of a configuration, all in the Earth frame `config.earth_frame`.

    To search with other stages, change these and pass them to `gridsearch`. The published paper, for
    example, read the orbits in the axes of the year 2000, but not in its first stage, which also had no
    time step at its end:

        config = load_config("configs/delta_sweep_coverage_threshold.toml")
        first, second, third = stages_of(config)
        first = dataclasses.replace(first, earth_frame="equator_of_date", include_stop_time=False)
        gridsearch(config, orbit_height_m, stages=(first, second, third))
    """
    ultrafast, fast, detailed = (
        Stage(
            name=name,
            num_ues=stage.num_ues,
            duration_s=stage.duration_s,
            min_coverage_pct=stage.min_coverage_pct,
            earth_frame=config.earth_frame,
            include_stop_time=True,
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
    orbits = candidate_orbits(config, orbit_height_m, candidate)
    propagator = create_propagator(config.propagator, orbits, start_time_utc, stage.earth_frame)
    backhaul = None
    if config.backhaul is not None:
        backhaul = create_backhaul(config.backhaul, config.kind, orbits, int(candidate["num_planes"]))
    users, times_s = stage_samples(config, stage)
    problem = (propagator, users.latitude_deg, users.longitude_deg, times_s, config.min_elevation_deg)
    all_samples = len(users) * len(times_s)

    if stage.allows_no_gap:
        gap = find_first_gap(*problem, num_threads, backhaul)
        if gap is None:
            return StageCheck(True, all_samples, 100.0, None)
        return StageCheck(False, (gap.time_step + 1) * len(users), np.nan, gap)

    coverage_pct = simulate_coverage(*problem, num_threads, backhaul).worst_coverage_pct
    if coverage_pct >= stage.min_coverage_pct:
        return StageCheck(True, all_samples, coverage_pct, None)
    return StageCheck(False, all_samples, coverage_pct, find_first_gap(*problem, num_threads, backhaul))


def stage_samples(config: SynthesisConfig, stage: Stage) -> tuple[Users, np.ndarray]:
    """Return the users of a stage and its time steps in seconds since the start time.

    Every user lies in the region of the configuration, its edges included. A gap that any stage finds is
    therefore a gap in the region, also if the users of a later stage all miss it.
    """
    return _samples(
        config.latitude_range_deg,
        config.longitude_range_deg,
        stage.num_ues,
        stage.duration_s,
        config.sample_time_s,
        stage.include_stop_time,
        config.user_layout,
    )


@lru_cache(maxsize=16)
def _samples(
    latitude_range_deg: tuple[float, float],
    longitude_range_deg: tuple[float, float],
    num_ues: int,
    duration_s: float,
    sample_time_s: float,
    include_stop_time: bool,
    user_layout: UserLayout,
) -> tuple[Users, np.ndarray]:
    """Return users and time steps. They are kept, because all candidates of a search share them."""
    place_users = {"spiral": spiral_users, "rings": equal_area_users}[user_layout]
    users = place_users(latitude_range_deg, longitude_range_deg, num_ues)
    return users, time_grid(duration_s, sample_time_s, include_stop_time)


def candidate_orbits(
    config: SynthesisConfig, orbit_height_m: float, candidate: np.void
) -> list[_core.CircularOrbit]:
    """Return the orbits of a candidate. A star closes at the latitude nearest the equator."""
    inclination_deg = float(candidate["inclination_deg"])
    num_planes = int(candidate["num_planes"])
    sats_per_plane = int(candidate["sats_per_plane"])
    if config.kind == "star":
        return walker_star_orbits(
            orbit_height_m,
            inclination_deg,
            num_planes,
            sats_per_plane,
            latitude_nearest_equator_deg(config.latitude_range_deg),
            config.min_elevation_deg,
        )
    phasing = int(candidate["phasing"])
    return walker_delta_orbits(orbit_height_m, inclination_deg, num_planes, sats_per_plane, phasing)
