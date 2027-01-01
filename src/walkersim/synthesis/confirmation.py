"""The last stage of a sampled search for one design only: the one that it is about to show.

The last stage takes nearly all the time of a search, because every design that covers goes through it to the
end, and of the size that covers there can be hundreds. To show one of them, the others need not be known so
well. So with `SynthesisConfig.num_confirming_start_times`, designs pass after the stages before it, and only
the design to show goes through the last one, from that many start times of its own. If a gap turns up, the
design is rejected like any other, and the next one to show is tested, until one holds or none is left.

The time that this saves is spent on that one design. Near the edge of what covers the region, designs have
shallow gaps that a sampled test meets only now and then: one with a gap of 0.03 degrees passed the last stage
from 19 of 24 start times, and so from any three of them every second time. From 20 it does so once in a
hundred times.
"""

from collections.abc import Sequence
from dataclasses import fields, replace

import numpy as np

from walkersim.config.synthesis import SynthesisConfig
from walkersim.synthesis.evaluation import Evaluation
from walkersim.synthesis.outcomes import Outcomes, outcomes_of
from walkersim.synthesis.passing_designs import PassingDesign, representative_design
from walkersim.synthesis.rejections import NOT_REJECTED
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
        num_before = int(outcomes.num_samples[row].sum())
        evaluation = _tested_thoroughly(config, orbit_height_m, stages, candidates[row], num_before)
        found = outcomes_of([evaluation])
        for field in fields(Outcomes):
            getattr(outcomes, field.name)[row] = getattr(found, field.name)[0]
        outcomes.num_samples[row, 0] += num_before
        if evaluation.rejection is None:
            break
    return outcomes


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
