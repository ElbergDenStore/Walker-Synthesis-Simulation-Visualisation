"""Grid search for the constellation with the fewest satellites that covers a region at one orbit height.

    result = gridsearch(load_preset("regional_delta"), orbit_height_m=1000e3)
    result.passing        # the constellations that cover the region, the smallest first
    result.margin_deg     # per candidate, how much its footprints could shrink
    result.sizes          # per number of satellites: how many were rejected, how soon, and where

Candidates with equally many satellites form a tier. The search takes the tiers from the smallest upwards and
evaluates each one completely, so the outcome does not depend on the number of processors. How candidates are
decided is in layout_evaluation.py or, if the configuration asks for sampling, in sampled_evaluation.py.
"""

import logging
import time
from collections.abc import Callable, Sequence
from functools import partial

import numpy as np

from walkersim.config.backhaul import describe_backhaul, service_requirement
from walkersim.config.synthesis import SynthesisConfig
from walkersim.synthesis.candidates import candidate_grid, parts_with_equal_planes, tiers
from walkersim.synthesis.confirmation import confirm_the_one_shown
from walkersim.synthesis.exact_evaluation import EXACT_STAGE
from walkersim.synthesis.gridsearch_result import GridsearchResult
from walkersim.synthesis.layout_evaluation import evaluate_layout, layouts_of
from walkersim.synthesis.outcomes import Outcomes, joined, nothing_known, outcomes_of
from walkersim.synthesis.parallel import MapInOrder, parallel_map
from walkersim.synthesis.rejections import NOT_REJECTED, SizeSummary, describe_size, summarise_size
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
    returned; with `config.stop_at_fewest_planes`, all of that tier with as many planes or fewer.

    `candidates` are the rows of `candidate_grid(config)` to search, in its order, if the others are known to
    fail; by default those with at least `config.min_num_sats` satellites. If a constellation is left out that
    would have passed, the search returns a larger one, and nothing in the result shows it.

    `num_threads` is how many processors to use, by default all. `stages` replaces the stages of a sampled
    search, `stages_of(config)`.
    """
    begin_s = time.perf_counter()
    stage_names, evaluate_tier = _how_to_evaluate(config, orbit_height_m, stages)
    full_grid = candidate_grid(config)
    grid = full_grid[full_grid["num_sats"] >= config.min_num_sats] if candidates is None else candidates

    outcomes: list[Outcomes] = []
    sizes: list[SizeSummary] = []
    with parallel_map(num_threads) as map_in_order:
        for tier in tiers(grid):
            num_wanted = config.target_num_candidates - sum(size.num_passed for size in sizes)
            parts = parts_with_equal_planes(grid[tier]) if config.stop_at_fewest_planes else [grid[tier]]
            of_this_size = _evaluate_until_enough(partial(evaluate_tier, map_in_order), parts, num_wanted)
            outcomes.append(of_this_size)
            tried = grid[tier][: len(of_this_size.rejections)]
            sizes.append(
                summarise_size(tried, of_this_size.rejections, stage_names, config.latitude_range_deg)
            )
            logger.debug(describe_size(sizes[-1], config.latitude_range_deg))
            if sizes[-1].num_passed >= num_wanted:
                break

    all_outcomes = joined([nothing_known(0, len(stage_names)), *outcomes])
    return GridsearchResult(
        config=config,
        orbit_height_m=orbit_height_m,
        stage_names=stage_names,
        full_grid_size=len(full_grid),
        reduced_grid_size=len(grid),
        candidates=grid[: len(all_outcomes.rejections)].copy(),
        **vars(all_outcomes),
        sizes=tuple(sizes),
        wall_time_s=time.perf_counter() - begin_s,
    )


def _evaluate_until_enough(
    evaluate: Callable[[np.ndarray], Outcomes], parts: Sequence[np.ndarray], num_wanted: int
) -> Outcomes:
    """Evaluate the parts of a tier one after the other, until `num_wanted` candidates have passed."""
    outcomes: list[Outcomes] = []
    num_passed = 0
    for part in parts:
        outcomes.append(evaluate(part))
        num_passed += np.count_nonzero(outcomes[-1].rejections["stage"] == NOT_REJECTED)
        if num_passed >= num_wanted:
            break
    return joined(outcomes)


def _how_to_evaluate(
    config: SynthesisConfig, orbit_height_m: float, stages: Sequence[Stage] | None
) -> tuple[tuple[str, ...], Callable[[MapInOrder, np.ndarray], Outcomes]]:
    """Return the names of the stages, and the function that takes all candidates of one size through them."""
    if config.verification == "exact":
        if stages is not None:
            raise ValueError('stages belong to a search with verification = "sampled"')
        evaluate = partial(evaluate_layout, config, orbit_height_m)
        return (EXACT_STAGE,), lambda map_in_order, tier: joined(
            map_in_order(evaluate, layouts_of(config, tier))
        )
    if config.backhaul is not None:
        requirement = service_requirement(config.backhaul)
        logger.debug("Service requirement: %s (%s)", requirement, describe_backhaul(config.backhaul))
    stages = tuple(stages_of(config) if stages is None else stages)
    names = tuple(stage.name for stage in stages)
    if config.num_confirming_start_times == 0:
        evaluate = partial(evaluate_by_sampling, config, orbit_height_m, stages)
        return names, lambda map_in_order, tier: outcomes_of(map_in_order(evaluate, tier))
    evaluate = partial(evaluate_by_sampling, config, orbit_height_m, stages[:-1])
    confirm = partial(confirm_the_one_shown, config, orbit_height_m, stages)
    return names, lambda map_in_order, tier: confirm(tier, outcomes_of(map_in_order(evaluate, tier)))
