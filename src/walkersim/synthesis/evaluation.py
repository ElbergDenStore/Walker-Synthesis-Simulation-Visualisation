"""One candidate on its way through the stages: accepted without any gap, or rejected with the proof.

A candidate must pass each stage from several start times. The cheap stage comes first for all start times,
so that an unlucky first start time does not cost a detailed simulation. A gap from any start time rejects the
candidate, also if other start times found none: the gap is real, the others missed it.
"""

import time
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np

from walkersim.config.synthesis import SynthesisConfig
from walkersim.synthesis.stages import Stage, check_stage, draw_start_times, stage_samples


@dataclass(frozen=True)
class Rejection:
    """Why a candidate was rejected: where and when a user had no satellite."""

    stage: int
    """Index of the stage that found the gap."""
    start_time: int
    """Index of the start time from which it was found."""
    num_samples: int
    """Users times time steps that were simulated until then, over all stages and start times."""
    time_utc: datetime
    latitude_deg: float
    longitude_deg: float
    best_elevation_deg: float
    """Elevation of the satellite that stood highest for the user."""
    num_in_view: int
    """Satellites above the minimum elevation, none of which reached a ground station as `config.backhaul`
    requires. 0 if the user saw no satellite at all, which is the only reason without a backhaul."""


@dataclass(frozen=True)
class Evaluation:
    """The path of one candidate. The lists are `[stage]`, with NaN or 0 for a stage that was not reached."""

    rejection: Rejection | None
    """None if the candidate was accepted."""
    coverage_pct: list[float]
    """Coverage of the worst-covered user, the lowest over the start times. Also NaN if the stage ended at the
    first gap, because the coverage was then not counted."""
    num_samples: list[int]
    evaluation_time_s: list[float]


def evaluate_candidate(
    config: SynthesisConfig,
    orbit_height_m: float,
    stages: Sequence[Stage],
    candidate: np.void,
    num_threads: int | None = 1,
) -> Evaluation:
    """Take a candidate, an element of `candidate_grid`, through the stages until it fails one.

    Its `config.num_start_times` start times follow from the seed and its index.
    """
    start_times_utc = draw_start_times(config, int(candidate["index"]), config.num_start_times)
    return evaluate_from(config, orbit_height_m, stages, candidate, start_times_utc, num_threads)


def evaluate_from(
    config: SynthesisConfig,
    orbit_height_m: float,
    stages: Sequence[Stage],
    candidate: np.void,
    start_times_utc: Sequence[datetime],
    num_threads: int | None = 1,
) -> Evaluation:
    """Do the same from the given start times. `num_threads` None means one per processor."""
    coverage_pct = [np.nan] * len(stages)
    num_samples = [0] * len(stages)
    evaluation_time_s = [np.nan] * len(stages)
    rejection = None

    for column, stage in enumerate(stages):
        begin_s = time.perf_counter()
        checks = []
        for start_time_utc in start_times_utc:
            checks.append(check_stage(config, orbit_height_m, candidate, stage, start_time_utc, num_threads))
            if not checks[-1].passed:
                break
        coverage_pct[column] = float(np.min([check.coverage_pct for check in checks]))  # NaN if one is NaN
        num_samples[column] = sum(check.num_samples for check in checks)
        evaluation_time_s[column] = time.perf_counter() - begin_s

        if not checks[-1].passed:
            users, times_s = stage_samples(config, stage)
            gap = checks[-1].gap
            rejection = Rejection(
                stage=column,
                start_time=len(checks) - 1,
                num_samples=sum(num_samples),
                time_utc=start_time_utc + timedelta(seconds=float(times_s[gap.time_step])),
                latitude_deg=float(users.latitude_deg[gap.ue]),
                longitude_deg=float(users.longitude_deg[gap.ue]),
                best_elevation_deg=gap.best_elevation_deg,
                num_in_view=gap.num_in_view,
            )
            break
    return Evaluation(rejection, coverage_pct, num_samples, evaluation_time_s)
