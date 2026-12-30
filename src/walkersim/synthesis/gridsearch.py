"""Grid search for the constellation with the fewest satellites that covers a region at one orbit height.

    result = gridsearch(load_preset("regional_delta"), orbit_height_m=1000e3)
    result.passing        # the constellations that cover the region, the smallest first
    result.num_entered    # how many candidates each stage simulated

Candidates with equally many satellites form a tier. The search takes the tiers from the smallest upwards and
evaluates each one completely, so the outcome does not depend on the number of threads.
"""

import csv
import logging
import os
import time
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from pathlib import Path
from typing import NamedTuple

import numpy as np

from walkersim.config.synthesis import SynthesisConfig
from walkersim.synthesis.candidates import candidate_grid, tiers
from walkersim.synthesis.stages import Stage, draw_start_time, stages_of, worst_coverage_pct

logger = logging.getLogger(__name__)


@dataclass(frozen=True, eq=False)
class GridsearchResult:
    """What a grid search evaluated and found. Candidates are in the order of `candidate_grid`."""

    config: SynthesisConfig
    orbit_height_m: float
    stages: tuple[Stage, ...]
    full_grid_size: int
    """Candidates in the configured ranges."""
    reduced_grid_size: int
    """Candidates left after applying `config.min_total_sats`."""
    candidates: np.ndarray
    """The evaluated candidates, `[candidate]` of `CANDIDATE_DTYPE`."""
    start_times_utc: tuple[datetime, ...]
    """Start of the simulations of each evaluated candidate, the same for all its stages."""
    coverage_pct: np.ndarray
    """Coverage of the worst-covered user, `[candidate, stage]`; NaN if the stage was not reached."""
    evaluation_time_s: np.ndarray
    """Time spent on each simulation, `[candidate, stage]`; NaN if the stage was not reached. Threads that
    compete for a processor make it longer."""
    wall_time_s: float

    @property
    def passed(self) -> np.ndarray:
        """Whether each candidate passed each stage, `[candidate, stage]`."""
        return np.column_stack(
            [stage.passes(self.coverage_pct[:, column]) for column, stage in enumerate(self.stages)]
        )

    @property
    def passing(self) -> np.ndarray:
        """The candidates that passed every stage, the smallest first; empty if there are none."""
        return self.candidates[self.passed[:, -1]]

    @property
    def num_entered(self) -> np.ndarray:
        """Number of candidates simulated in each stage, `[stage]`."""
        return np.count_nonzero(~np.isnan(self.coverage_pct), axis=0)

    @property
    def num_passed(self) -> np.ndarray:
        """Number of candidates that passed each stage, `[stage]`."""
        return np.count_nonzero(self.passed, axis=0)

    def to_csv(self, path: Path | str) -> None:
        """Write one line per evaluated candidate; `nan` stands for a stage that was not reached."""
        stage_names = [stage.name for stage in self.stages]
        header = [
            *self.candidates.dtype.names,
            "start_time_utc",
            *[f"coverage_{name}_pct" for name in stage_names],
            *[f"evaluation_time_{name}_s" for name in stage_names],
            "is_passing",
        ]
        rows = zip(
            self.candidates.tolist(),
            self.start_times_utc,
            self.coverage_pct.tolist(),
            self.evaluation_time_s.tolist(),
            self.passed[:, -1].tolist(),
            strict=True,
        )
        with open(path, "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(header)
            for candidate, start_time_utc, coverage_pct, evaluation_time_s, is_passing in rows:
                writer.writerow(
                    [*candidate, start_time_utc.isoformat(), *coverage_pct, *evaluation_time_s, is_passing]
                )


def gridsearch(
    config: SynthesisConfig,
    orbit_height_m: float,
    stages: Sequence[Stage] | None = None,
    num_threads: int | None = None,
) -> GridsearchResult:
    """Search the configured ranges, from the fewest satellites upwards, at one orbit height.

    The search ends after the tier in which `config.target_num_candidates` candidates in total have passed
    every stage, or at the end of the grid. All candidates of that tier are evaluated, so more than the
    target may be returned.

    Candidates with fewer than `config.min_total_sats` satellites are skipped without a simulation. This
    saves time if a smaller constellation is known to be impossible, for example because a greater orbit
    height already needed that many. If the number is too high, the search returns a constellation that is
    larger than necessary, and nothing in the result shows it.

    `stages` defaults to `stages_of(config)` and `num_threads` to the number of processors.
    """
    begin_s = time.perf_counter()
    stages = tuple(stages_of(config) if stages is None else stages)
    evaluate = partial(_evaluate_candidate, config, orbit_height_m, stages)

    full_grid = candidate_grid(config)
    grid = full_grid[full_grid["total_sats"] >= config.min_total_sats]
    evaluations: list[_Evaluation] = []
    num_found = 0
    # One thread per candidate. More threads for the last stage would gain little: 4 of them make one
    # simulation of 0.4 s only 1.8 times as fast, and few tiers have any candidate that gets that far.
    with ThreadPoolExecutor(num_threads or os.cpu_count()) as threads:
        for tier in tiers(grid):
            tier_begin_s = time.perf_counter()
            tier_evaluations = list(threads.map(evaluate, grid[tier]))
            evaluations += tier_evaluations

            stages_passed = np.array([e.num_stages_passed for e in tier_evaluations])
            num_passed = [np.count_nonzero(stages_passed > column) for column in range(len(stages))]
            num_found += num_passed[-1]
            logger.info(
                "%d satellites: %d candidates, passed per stage: %s, %.1f s",
                grid["total_sats"][tier.start],
                len(tier_evaluations),
                " / ".join(map(str, num_passed)),
                time.perf_counter() - tier_begin_s,
            )
            if num_found >= config.target_num_candidates:
                break

    per_stage = (len(evaluations), len(stages))
    return GridsearchResult(
        config=config,
        orbit_height_m=orbit_height_m,
        stages=stages,
        full_grid_size=len(full_grid),
        reduced_grid_size=len(grid),
        candidates=grid[: len(evaluations)].copy(),
        start_times_utc=tuple(e.start_time_utc for e in evaluations),
        coverage_pct=np.array([e.coverage_pct for e in evaluations]).reshape(per_stage),
        evaluation_time_s=np.array([e.evaluation_time_s for e in evaluations]).reshape(per_stage),
        wall_time_s=time.perf_counter() - begin_s,
    )


class _Evaluation(NamedTuple):
    """The path of one candidate through the stages; the lists are `[stage]`, NaN where not reached."""

    start_time_utc: datetime
    coverage_pct: list[float]
    evaluation_time_s: list[float]
    num_stages_passed: int


def _evaluate_candidate(
    config: SynthesisConfig, orbit_height_m: float, stages: tuple[Stage, ...], candidate: np.void
) -> _Evaluation:
    """Take a candidate through the stages until it fails one. All its stages start at the same time."""
    start_time_utc = draw_start_time(config, int(candidate["index"]))
    coverage_pct = [np.nan] * len(stages)
    evaluation_time_s = [np.nan] * len(stages)
    num_stages_passed = 0
    for column, stage in enumerate(stages):
        begin_s = time.perf_counter()
        coverage_pct[column] = worst_coverage_pct(config, orbit_height_m, candidate, stage, start_time_utc)
        evaluation_time_s[column] = time.perf_counter() - begin_s
        if not stage.passes(coverage_pct[column]):
            break
        num_stages_passed += 1
    return _Evaluation(start_time_utc, coverage_pct, evaluation_time_s, num_stages_passed)
