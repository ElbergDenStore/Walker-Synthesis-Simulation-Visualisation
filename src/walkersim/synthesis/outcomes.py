"""What a grid search learned about many candidates, as columns with one row per candidate.

The search decides a hundred thousand candidates for one orbit height. Columns of numbers go from one process
to another a hundred times faster than as many `Evaluation` objects.
"""

from collections.abc import Sequence
from dataclasses import dataclass, fields

import numpy as np

from walkersim.synthesis.evaluation import Evaluation
from walkersim.synthesis.rejections import REJECTION_DTYPE, rejection_table


@dataclass(frozen=True, eq=False)
class Outcomes:
    """The fields of `Evaluation` as arrays. `GridsearchResult` has the same ones and describes them."""

    rejections: np.ndarray
    """`[candidate]` of `REJECTION_DTYPE`."""
    margin_deg: np.ndarray
    """`[candidate]`, NaN without a proof."""
    coverage_pct: np.ndarray
    """`[candidate, stage]`, like the next two."""
    num_samples: np.ndarray
    evaluation_time_s: np.ndarray


def outcomes_of(evaluations: Sequence[Evaluation]) -> Outcomes:
    """Return the evaluations of candidates, at least one, as columns."""
    return Outcomes(
        rejections=rejection_table(evaluations),
        margin_deg=np.array([np.nan if e.margin_deg is None else e.margin_deg for e in evaluations]),
        coverage_pct=np.array([e.coverage_pct for e in evaluations], dtype=float),
        num_samples=np.array([e.num_samples for e in evaluations], dtype=np.int64),
        evaluation_time_s=np.array([e.evaluation_time_s for e in evaluations], dtype=float),
    )


def nothing_known(num_candidates: int, num_stages: int) -> Outcomes:
    """Return the outcomes of candidates before anything was looked at, to be filled in."""
    per_stage = (num_candidates, num_stages)
    return Outcomes(
        rejections=np.zeros(num_candidates, REJECTION_DTYPE),
        margin_deg=np.full(num_candidates, np.nan),
        coverage_pct=np.full(per_stage, np.nan),
        num_samples=np.zeros(per_stage, dtype=np.int64),
        evaluation_time_s=np.zeros(per_stage),
    )


def joined(parts: Sequence[Outcomes]) -> Outcomes:
    """Return the outcomes of all candidates of the parts, in their order."""
    names = [field.name for field in fields(Outcomes)]
    return Outcomes(**{name: np.concatenate([getattr(part, name) for part in parts]) for name in names})
