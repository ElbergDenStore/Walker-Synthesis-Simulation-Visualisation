"""Grid search for the constellation with the fewest satellites that covers a region at one orbit height.

    result = gridsearch(load_preset("regional_delta"), orbit_height_m=1000e3)
    result.passing        # the constellations that cover the region, the smallest first
    result.num_entered    # how many candidates each stage simulated
    result.sizes          # per number of satellites: how many were rejected, how soon, and where

Candidates with equally many satellites form a tier. The search takes the tiers from the smallest upwards and
evaluates each one completely, so the outcome does not depend on the number of threads. What a candidate must
pass is in evaluation.py.
"""

import csv
import logging
import os
import time
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import numpy as np

from walkersim.config.backhaul import describe_backhaul, service_requirement
from walkersim.config.synthesis import SynthesisConfig
from walkersim.synthesis.candidates import candidate_grid, tiers
from walkersim.synthesis.evaluation import Evaluation, evaluate_candidate
from walkersim.synthesis.rejections import (
    NOT_REJECTED,
    REJECTION_DTYPE,
    SizeSummary,
    describe_size,
    summarise_size,
    write_candidate_table,
)
from walkersim.synthesis.stages import Stage, stages_of

logger = logging.getLogger(__name__)

CANDIDATES_PER_BATCH = 32
"""How many candidates one thread takes at a time. Affects only the speed."""


@dataclass(frozen=True, eq=False)
class GridsearchResult:
    """What a grid search evaluated and found. Candidates are in the order of `candidate_grid`."""

    config: SynthesisConfig
    orbit_height_m: float
    stages: tuple[Stage, ...]
    full_grid_size: int
    """Candidates in the configured ranges."""
    reduced_grid_size: int
    """Candidates left to search, after `config.min_num_sats` or the choice of the caller."""
    candidates: np.ndarray
    """The evaluated candidates, `[candidate]` of `CANDIDATE_DTYPE`."""
    rejections: np.ndarray
    """Why each candidate was rejected, `[candidate]` of `REJECTION_DTYPE`."""
    coverage_pct: np.ndarray
    """Coverage of the worst-covered user, `[candidate, stage]`; NaN if the stage was not reached, or ended
    at the first gap."""
    num_samples: np.ndarray
    """Users times time steps simulated, `[candidate, stage]`, over all start times."""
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
    def passed(self) -> np.ndarray:
        """Whether each candidate passed each stage, `[candidate, stage]`."""
        stage_numbers = np.arange(len(self.stages))
        return self.is_passing[:, None] | (stage_numbers < self.rejections["stage"][:, None])

    @property
    def passing(self) -> np.ndarray:
        """The candidates that passed every stage, the smallest first; empty if there are none."""
        return self.candidates[self.is_passing]

    @property
    def num_entered(self) -> np.ndarray:
        """Number of candidates simulated in each stage, `[stage]`."""
        return np.count_nonzero(self.num_samples, axis=0)

    @property
    def num_passed(self) -> np.ndarray:
        """Number of candidates that passed each stage, `[stage]`."""
        return np.count_nonzero(self.passed, axis=0)

    def candidates_to_hdf5(self, path: Path | str) -> None:
        """Write every simulated candidate and why it was rejected, see `rejections.write_candidate_table`."""
        write_candidate_table(path, self.candidates, self.rejections, self.stages)

    def passing_to_csv(self, path: Path | str) -> None:
        """Write one line per passing candidate, with its coverage and the time spent on it per stage."""
        names = [stage.name for stage in self.stages]
        header = [*self.candidates.dtype.names, *[f"coverage_{name}_pct" for name in names]]
        header += [f"evaluation_time_{name}_s" for name in names]
        rows = zip(
            self.passing.tolist(),
            self.coverage_pct[self.is_passing].tolist(),
            self.evaluation_time_s[self.is_passing].tolist(),
            strict=True,
        )
        with open(path, "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(header)
            writer.writerows([*candidate, *coverage, *times_s] for candidate, coverage, times_s in rows)


def gridsearch(
    config: SynthesisConfig,
    orbit_height_m: float,
    stages: Sequence[Stage] | None = None,
    num_threads: int | None = None,
    candidates: np.ndarray | None = None,
) -> GridsearchResult:
    """Search the configured ranges, from the fewest satellites upwards, at one orbit height.

    The search ends after the tier in which `config.target_num_candidates` candidates in total have passed
    every stage, or at the end of the grid. All candidates of that tier are evaluated, so more than the
    target may be returned.

    `candidates` are the rows of `candidate_grid(config)` to search, in its order, if the others are known to
    fail; by default those with at least `config.min_num_sats` satellites. If a constellation is left out that
    would have passed, the search returns a larger one, and nothing in the result shows it.

    `stages` defaults to `stages_of(config)` and `num_threads` to the number of processors.
    """
    begin_s = time.perf_counter()
    stages = tuple(stages_of(config) if stages is None else stages)
    evaluate = partial(_evaluate_batch, config, orbit_height_m, stages)
    full_grid = candidate_grid(config)
    grid = full_grid[full_grid["num_sats"] >= config.min_num_sats] if candidates is None else candidates

    if config.backhaul is not None:
        requirement = service_requirement(config.backhaul)
        logger.debug("Service requirement: %s (%s)", requirement, describe_backhaul(config.backhaul))

    evaluations: list[Evaluation] = []
    rejections = np.zeros(0, REJECTION_DTYPE)
    sizes: list[SizeSummary] = []
    # Threads share out the candidates, not the inside of a simulation, because most take only 0.2 ms.
    with ThreadPoolExecutor(num_threads or os.cpu_count()) as threads:
        for tier in tiers(grid):
            tier_candidates = grid[tier]
            batches = [
                tier_candidates[first : first + CANDIDATES_PER_BATCH]
                for first in range(0, len(tier_candidates), CANDIDATES_PER_BATCH)
            ]
            tier_evaluations = [e for batch in threads.map(evaluate, batches) for e in batch]
            tier_rejections = _rejection_table(tier_evaluations)
            evaluations += tier_evaluations
            rejections = np.concatenate([rejections, tier_rejections])
            sizes.append(summarise_size(tier_candidates, tier_rejections, stages, config.latitude_range_deg))
            logger.debug(describe_size(sizes[-1], config.latitude_range_deg))
            if sum(size.num_passed for size in sizes) >= config.target_num_candidates:
                break

    per_stage = (len(evaluations), len(stages))
    return GridsearchResult(
        config=config,
        orbit_height_m=orbit_height_m,
        stages=stages,
        full_grid_size=len(full_grid),
        reduced_grid_size=len(grid),
        candidates=grid[: len(evaluations)].copy(),
        rejections=rejections,
        coverage_pct=np.array([e.coverage_pct for e in evaluations], dtype=float).reshape(per_stage),
        num_samples=np.array([e.num_samples for e in evaluations], dtype=np.int64).reshape(per_stage),
        evaluation_time_s=np.array([e.evaluation_time_s for e in evaluations], dtype=float).reshape(
            per_stage
        ),
        sizes=tuple(sizes),
        wall_time_s=time.perf_counter() - begin_s,
    )


def _evaluate_batch(
    config: SynthesisConfig, orbit_height_m: float, stages: tuple[Stage, ...], batch: np.ndarray
) -> list[Evaluation]:
    return [evaluate_candidate(config, orbit_height_m, stages, candidate) for candidate in batch]


def _rejection_table(evaluations: Sequence[Evaluation]) -> np.ndarray:
    """Return the rejections as `[candidate]` of `REJECTION_DTYPE`."""
    table = np.zeros(len(evaluations), REJECTION_DTYPE)
    table["stage"] = NOT_REJECTED
    for name in ("latitude_deg", "longitude_deg", "best_elevation_deg"):
        table[name] = np.nan
    for row, evaluation in enumerate(evaluations):
        rejection = evaluation.rejection
        if rejection is not None:
            table[row] = (
                rejection.stage,
                rejection.start_time,
                rejection.num_samples,
                rejection.time_utc.replace(tzinfo=None),  # NumPy's dates are UTC and take no time zone
                rejection.latitude_deg,
                rejection.longitude_deg,
                rejection.best_elevation_deg,
                rejection.num_in_view,
            )
    return table
