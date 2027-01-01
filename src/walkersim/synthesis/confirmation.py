"""The last stage of a sampled search for one design only: the one that it is about to show.

The last stage takes nearly all the time of a search, because every design that covers goes through it to the
end, and of the size that covers there can be hundreds. To show one of them, the others need not be known so
well. So with `SynthesisConfig.num_confirming_start_times`, designs pass after the stages before it, and only
the design to show goes on: first through a closer look at its pattern (`closer_look.py`), which finds most
shallow gaps, then through the last stage, from that many start times of its own. If a gap turns up, the
design is rejected like any other, and the next one to show is tested, until one holds or none is left.
"""

import time
from collections.abc import Sequence
from dataclasses import fields, replace

import numpy as np

from walkersim.config.synthesis import SynthesisConfig
from walkersim.synthesis.closer_look import gap_at, look_closer
from walkersim.synthesis.evaluation import Evaluation
from walkersim.synthesis.outcomes import Outcomes, outcomes_of
from walkersim.synthesis.passing_designs import PassingDesign, representative_design
from walkersim.synthesis.rejections import NOT_REJECTED, rejection_table
from walkersim.synthesis.sampled_evaluation import evaluate_from
from walkersim.synthesis.stages import Stage, draw_start_times


def confirm_the_one_shown(
    config: SynthesisConfig,
    orbit_height_m: float,
    stages: Sequence[Stage],
    candidates: np.ndarray,
    outcomes: Outcomes,
) -> Outcomes:
    """Return the outcomes of candidates of equal size, `[candidate]`, after the design to show has passed all
    `stages`, or after none is left. `outcomes` are those of the stages before the last."""
    outcomes = _with_last_stage(outcomes)
    names = candidates.dtype.names
    while len(passing := np.flatnonzero(outcomes.rejections["stage"] == NOT_REJECTED)):
        designs = [PassingDesign(**{name: candidates[row][name].item() for name in names}) for row in passing]
        row = passing[designs.index(representative_design(designs))]
        if not config.allows_gaps and _has_gap_seen_closer(
            config, orbit_height_m, candidates[row], outcomes, row
        ):
            continue
        num_before = int(outcomes.num_samples[row].sum())
        evaluation = _tested_thoroughly(config, orbit_height_m, stages, candidates[row], num_before)
        found = outcomes_of([evaluation])
        for field in fields(Outcomes):
            getattr(outcomes, field.name)[row] = getattr(found, field.name)[0]
        outcomes.num_samples[row, 0] += num_before
        if evaluation.rejection is None:
            break
    return outcomes


def _has_gap_seen_closer(
    config: SynthesisConfig, orbit_height_m: float, candidate: np.void, outcomes: Outcomes, row: int
) -> bool:
    """Look closer at one candidate. If it has a gap, record that in the `row` of the last stage."""
    begin_s = time.perf_counter()
    lowest = look_closer(config, orbit_height_m, candidate)
    if lowest.elevation_deg >= config.min_elevation_deg:
        return False
    num_before = int(outcomes.num_samples[row].sum())
    last = outcomes.num_samples.shape[1] - 1
    gap = gap_at(lowest, config, stage=last, num_samples_before=num_before)
    outcomes.rejections[row] = rejection_table([Evaluation(gap, [], [], [])])[0]
    outcomes.num_samples[row, last] = lowest.num_samples
    outcomes.evaluation_time_s[row, last] = time.perf_counter() - begin_s
    return True


def _with_last_stage(outcomes: Outcomes) -> Outcomes:
    """Return the outcomes with a column more in what is `[candidate, stage]`: a stage that nobody reached."""

    def widened(column: np.ndarray, nothing: float) -> np.ndarray:
        return np.pad(column, ((0, 0), (0, 1)), constant_values=nothing)

    return replace(
        outcomes,
        coverage_pct=widened(outcomes.coverage_pct, np.nan),
        num_samples=widened(outcomes.num_samples, 0),
        evaluation_time_s=widened(outcomes.evaluation_time_s, np.nan),
    )


def _tested_thoroughly(
    config: SynthesisConfig,
    orbit_height_m: float,
    stages: Sequence[Stage],
    candidate: np.void,
    num_samples_before: int,
) -> Evaluation:
    """Take one candidate through all stages from start times that it has not had yet."""
    num_before = config.num_start_times
    start_times_utc = draw_start_times(
        config, int(candidate["index"]), num_before + config.num_confirming_start_times
    )
    evaluation = evaluate_from(config, orbit_height_m, stages, candidate, start_times_utc[num_before:])
    if evaluation.rejection is None:
        return evaluation
    rejection = replace(
        evaluation.rejection,
        # Counted from the first start time of all, as `explain.py` draws them again.
        start_time=num_before + evaluation.rejection.start_time,
        num_samples=num_samples_before + evaluation.rejection.num_samples,
    )
    return replace(evaluation, rejection=rejection)
