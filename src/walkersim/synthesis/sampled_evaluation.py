"""One candidate on its way through the sampled stages: accepted without a gap seen, or rejected with a gap.

A candidate must pass each stage from several start times. The cheap stage comes first for all start times,
so that an unlucky first start time does not cost a detailed simulation. A gap from any start time rejects the
candidate, also if other start times found none: the gap is real, the others missed it.

The last stage, which is the long one, begins with a closer look at one repeat of the candidate's pattern
(`closer_look.py`). It finds shallow gaps that the samples of the stages miss. A place without any satellite
is a gap whatever `SynthesisConfig.backhaul` requires besides, so the look is right for every search. What it
cannot see is a satellite without a connection to the ground. That is left to the stages.
"""

import time
from collections.abc import Sequence
from datetime import datetime

import numpy as np

from walkersim.config.synthesis import SynthesisConfig
from walkersim.synthesis.closer_look import gap_at, look_closer
from walkersim.synthesis.evaluation import Evaluation, Rejection
from walkersim.synthesis.stages import Stage, StageCheck, check_stage, draw_start_times


def evaluate_by_sampling(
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
        if stage.begins_with_closer_look:
            lowest = look_closer(config, orbit_height_m, candidate)
            num_samples[column] = lowest.num_samples
            if lowest.elevation_deg < config.min_elevation_deg:
                rejection = gap_at(lowest, config, stage=column, num_samples=sum(num_samples))
        if rejection is None:
            checks = []
            for start_time_utc in start_times_utc:
                checks.append(
                    check_stage(config, orbit_height_m, candidate, stage, start_time_utc, num_threads)
                )
                if not checks[-1].passed:
                    break
            coverage_pct[column] = float(np.min([check.coverage_pct for check in checks]))  # NaN if one is
            num_samples[column] += sum(check.num_samples for check in checks)
            if not checks[-1].passed:
                rejection = _gap_of(checks[-1], column, len(checks) - 1, start_time_utc, sum(num_samples))
        evaluation_time_s[column] = time.perf_counter() - begin_s
        if rejection is not None:
            break
    return Evaluation(rejection, coverage_pct, num_samples, evaluation_time_s)


def _gap_of(
    check: StageCheck, stage: int, start_time: int, start_time_utc: datetime, num_samples: int
) -> Rejection:
    """Return the gap that a stage has found, for the record of the search."""
    gap = check.gap
    return Rejection(
        stage=stage,
        start_time=start_time,
        num_samples=num_samples,
        start_time_utc=start_time_utc,
        seconds_since_start=float(check.times_s[gap.time_step]),
        latitude_deg=float(check.users.latitude_deg[gap.ue]),
        longitude_deg=float(check.users.longitude_deg[gap.ue]),
        best_elevation_deg=gap.best_elevation_deg,
        num_in_view=gap.num_in_view,
    )
