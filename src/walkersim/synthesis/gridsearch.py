"""Grid search for the constellation with the fewest satellites that covers a region at one orbit height.

    result = gridsearch(load_preset("regional_delta"), orbit_height_m=1000e3)
    result.passing        # the constellations that cover the region, the smallest first
    result.margin_deg     # per candidate, how much its footprints could shrink
    result.sizes          # per number of satellites: how many were rejected, how soon, and where

Candidates with equally many satellites form a tier. The search takes the tiers from the smallest upwards and
evaluates each one completely, so the outcome does not depend on the number of processors. How one candidate
is decided is in exact_evaluation.py or, if the configuration asks for it, in sampled_evaluation.py.
"""

import logging
import time
from collections.abc import Callable, Sequence
from functools import partial

import numpy as np

from walkersim.config.backhaul import describe_backhaul, service_requirement
from walkersim.config.synthesis import SynthesisConfig
from walkersim.synthesis.candidates import candidate_grid, tiers
from walkersim.synthesis.evaluation import Evaluation
from walkersim.synthesis.exact_evaluation import EXACT_STAGE, evaluate_exactly
from walkersim.synthesis.gridsearch_result import GridsearchResult, columns_of
from walkersim.synthesis.parallel import parallel_map
from walkersim.synthesis.rejections import SizeSummary, describe_size, rejection_table, summarise_size
from walkersim.synthesis.sampled_evaluation import evaluate_by_sampling
from walkersim.synthesis.stages import Stage, stages_of

logger = logging.getLogger(__name__)


def gridsearch(
    config: SynthesisConfig,
    orbit_height_m: float,
    stages: Sequence[Stage] | None = None,
    num_threads: int | None = None,
    candidates: np.ndarray | None = None,
) -> GridsearchResult:
    """Search the configured ranges, from the fewest satellites upwards, at one orbit height.

    The search ends after the tier in which `config.target_num_candidates` candidates in total have passed, or
    at the end of the grid. All candidates of that tier are evaluated, so more than the target may be
    returned.

    `candidates` are the rows of `candidate_grid(config)` to search, in its order, if the others are known to
    fail; by default those with at least `config.min_num_sats` satellites. If a constellation is left out that
    would have passed, the search returns a larger one, and nothing in the result shows it.

    `num_threads` is how many processors to use, by default all. `stages` replaces the stages of a sampled
    search, `stages_of(config)`.
    """
    begin_s = time.perf_counter()
    stage_names, evaluate = _how_to_evaluate(config, orbit_height_m, stages)
    full_grid = candidate_grid(config)
    grid = full_grid[full_grid["num_sats"] >= config.min_num_sats] if candidates is None else candidates

    evaluations: list[Evaluation] = []
    sizes: list[SizeSummary] = []
    with parallel_map(num_threads) as map_in_order:
        for tier in tiers(grid):
            of_this_size = map_in_order(evaluate, grid[tier])
            evaluations += of_this_size
            sizes.append(
                summarise_size(
                    grid[tier], rejection_table(of_this_size), stage_names, config.latitude_range_deg
                )
            )
            logger.debug(describe_size(sizes[-1], config.latitude_range_deg))
            if sum(size.num_passed for size in sizes) >= config.target_num_candidates:
                break

    return GridsearchResult(
        config=config,
        orbit_height_m=orbit_height_m,
        stage_names=stage_names,
        full_grid_size=len(full_grid),
        reduced_grid_size=len(grid),
        candidates=grid[: len(evaluations)].copy(),
        **columns_of(evaluations, len(stage_names)),
        sizes=tuple(sizes),
        wall_time_s=time.perf_counter() - begin_s,
    )


def _how_to_evaluate(
    config: SynthesisConfig, orbit_height_m: float, stages: Sequence[Stage] | None
) -> tuple[tuple[str, ...], Callable[[np.void], Evaluation]]:
    """Return the names of the stages, and the function that takes one candidate through them."""
    if config.verification == "exact":
        if stages is not None:
            raise ValueError('stages belong to a search with verification = "sampled"')
        return (EXACT_STAGE,), partial(evaluate_exactly, config, orbit_height_m)
    if config.backhaul is not None:
        requirement = service_requirement(config.backhaul)
        logger.debug("Service requirement: %s (%s)", requirement, describe_backhaul(config.backhaul))
    stages = tuple(stages_of(config) if stages is None else stages)
    names = tuple(stage.name for stage in stages)
    return names, partial(evaluate_by_sampling, config, orbit_height_m, stages)
