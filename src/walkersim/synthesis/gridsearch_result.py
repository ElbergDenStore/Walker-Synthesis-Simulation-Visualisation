"""What a grid search evaluated and found, as one table with a row per candidate."""

import csv
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from walkersim.config.synthesis import SynthesisConfig
from walkersim.synthesis.evaluation import UNDECIDED, Evaluation, margin_text
from walkersim.synthesis.rejections import (
    NOT_REJECTED,
    SizeSummary,
    rejection_table,
    write_candidate_table,
)


@dataclass(frozen=True, eq=False)
class GridsearchResult:
    """What a grid search evaluated and found. Candidates are in the order of `candidate_grid`."""

    config: SynthesisConfig
    orbit_height_m: float
    stage_names: tuple[str, ...]
    """What `[stage]` counts: `exact` alone, or the sampled stages in their order."""
    full_grid_size: int
    """Candidates in the configured ranges."""
    reduced_grid_size: int
    """Candidates left to search, after `config.min_num_sats` or the choice of the caller."""
    candidates: np.ndarray
    """The evaluated candidates, `[candidate]` of `CANDIDATE_DTYPE`."""
    rejections: np.ndarray
    """Why each candidate was rejected, `[candidate]` of `REJECTION_DTYPE`."""
    margin_deg: np.ndarray
    """Proven margin of each candidate that covers (`Evaluation.margin_deg`), `[candidate]`; NaN for the
    others, and for all in a sampled search."""
    coverage_pct: np.ndarray
    """Coverage of the worst-covered user, `[candidate, stage]`; NaN if the stage was not reached, or ended
    at the first gap."""
    num_samples: np.ndarray
    """Samples looked at, `[candidate, stage]`, over all start times."""
    evaluation_time_s: np.ndarray
    """Time spent, `[candidate, stage]`; NaN if the stage was not reached. Threads that compete for a
    processor make it longer."""
    sizes: tuple[SizeSummary, ...]
    """One summary per number of satellites, fewest first."""
    wall_time_s: float

    @property
    def is_passing(self) -> np.ndarray:
        """Whether each candidate passed every stage, `[candidate]`."""
        return self.rejections["stage"] == NOT_REJECTED

    @property
    def undecided_indices(self) -> tuple[int, ...]:
        """The `index` of each candidate for which the exact check found neither a proof nor a gap."""
        return tuple(self.candidates["index"][self.rejections["stage"] == UNDECIDED].tolist())

    @property
    def passed(self) -> np.ndarray:
        """Whether each candidate passed each stage, `[candidate, stage]`."""
        stage_numbers = np.arange(len(self.stage_names))
        return self.is_passing[:, None] | (stage_numbers < self.rejections["stage"][:, None])

    @property
    def passing(self) -> np.ndarray:
        """The candidates that passed every stage, the smallest first; empty if there are none."""
        return self.candidates[self.is_passing]

    @property
    def num_entered(self) -> np.ndarray:
        """Number of candidates tested in each stage, `[stage]`."""
        return np.count_nonzero(self.num_samples, axis=0)

    @property
    def num_passed(self) -> np.ndarray:
        """Number of candidates that passed each stage, `[stage]`."""
        return np.count_nonzero(self.passed, axis=0)

    def candidates_to_hdf5(self, path: Path | str) -> None:
        """Write every candidate and why it was rejected, see `rejections.write_candidate_table`."""
        write_candidate_table(path, self.candidates, self.rejections, self.stage_names)

    def passing_to_csv(self, path: Path | str) -> None:
        """Write one line per passing candidate: the design, its proven margin or, from a sampled search, its
        coverage in each stage, and the time spent on it in each stage."""
        is_exact = self.config.verification == "exact"
        header = [*self.candidates.dtype.names]
        header += ["margin_deg"] if is_exact else [f"coverage_{name}_pct" for name in self.stage_names]
        header += [f"evaluation_time_{name}_s" for name in self.stage_names]
        with open(path, "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(header)
            for row in np.flatnonzero(self.is_passing):
                result = [margin_text(self.margin_deg[row])] if is_exact else self.coverage_pct[row].tolist()
                writer.writerow(
                    [*self.candidates[row].item(), *result, *self.evaluation_time_s[row].tolist()]
                )


def columns_of(evaluations: Sequence[Evaluation], num_stages: int) -> dict[str, np.ndarray]:
    """Return the columns of `GridsearchResult` that hold what was learned about each candidate."""
    per_stage = (len(evaluations), num_stages)
    return {
        "rejections": rejection_table(evaluations),
        "margin_deg": np.array([np.nan if e.margin_deg is None else e.margin_deg for e in evaluations]),
        "coverage_pct": np.array([e.coverage_pct for e in evaluations], dtype=float).reshape(per_stage),
        "num_samples": np.array([e.num_samples for e in evaluations], dtype=np.int64).reshape(per_stage),
        "evaluation_time_s": np.array([e.evaluation_time_s for e in evaluations], dtype=float).reshape(
            per_stage
        ),
    }
