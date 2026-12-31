"""Would a rejected smaller design pass with another start time? A second look at half (i) of the claim.

The grid search is run again at one orbit height from the smallest candidate on. A sample of the candidates
that are smaller than the size it finds, and that it rejected, goes through all stages again from other
start times: every candidate that got past the first stage, and a random sample of the others. A candidate
that passes then is handed to the exact check, which says whether it covers or was accepted falsely.
"""

from concurrent.futures import ProcessPoolExecutor
from functools import partial

import numpy as np

from walkersim.certification.exact_search import design_of
from walkersim.config.synthesis import SynthesisConfig
from walkersim.exact_coverage.exact_check import ZoneRequirement, find_gap
from walkersim.synthesis.gridsearch import gridsearch
from walkersim.synthesis.sampled_evaluation import evaluate_from
from walkersim.synthesis.stages import draw_start_times, stages_of


def reexamine_rejected(
    config: SynthesisConfig,
    orbit_height_m: float,
    num_from_first_stage: int,
    num_starts: int,
    num_processes: int,
) -> dict:
    """Return one row: where the smaller candidates failed, and what other start times say about them."""
    search = gridsearch(config, orbit_height_m, num_threads=num_processes)
    sizes = search.candidates["num_planes"] * search.candidates["sats_per_plane"]
    found_size = int(sizes[search.is_passing].min())
    is_smaller = sizes < found_size
    failed_in = [
        is_smaller & (search.rejections["stage"] == stage) for stage in range(len(search.stage_names))
    ]

    random = np.random.default_rng(config.seed)
    first_stage_failures = np.flatnonzero(failed_in[0])
    from_first_stage = random.choice(first_stage_failures, num_from_first_stage, replace=False)
    late_failures = np.flatnonzero(is_smaller & (search.rejections["stage"] > 0))

    count = partial(_num_passing_starts, config, orbit_height_m, num_starts)
    with ProcessPoolExecutor(num_processes) as processes:
        early = np.array(list(processes.map(count, search.candidates[from_first_stage], chunksize=8)))
        late = np.array(list(processes.map(count, search.candidates[late_failures])), dtype=int)

    accepted = [
        *search.candidates[from_first_stage[early > 0]],
        *search.candidates[late_failures[late > 0]],
    ]
    return {
        "orbit_height_km": f"{orbit_height_m / 1e3:g}",
        "size_found": found_size,
        "num_smaller": int(is_smaller.sum()),
        **{
            f"num_failed_{name}": int(failed.sum())
            for name, failed in zip(search.stage_names, failed_in, strict=True)
        },
        "num_starts": num_starts,
        "num_resampled_ultrafast": num_from_first_stage,
        "num_of_those_accepted": int(np.count_nonzero(early)),
        "num_resampled_later_stages": len(late_failures),
        "num_of_those_accepted_later": int(np.count_nonzero(late)),
        "largest_share_of_starts_accepted": round(max([0, *early, *late]) / num_starts, 3),
        "num_accepted_that_cover": sum(_covers(config, orbit_height_m, candidate) for candidate in accepted),
    }


def _covers(config: SynthesisConfig, orbit_height_m: float, candidate: np.void) -> bool:
    """Return whether the exact check proves that a candidate covers."""
    zone = ZoneRequirement(
        config.latitude_range_deg, config.min_elevation_deg, config.earth_frame, config.start_time_utc
    )
    return find_gap(design_of(config.kind, orbit_height_m / 1e3, candidate), zone).is_covered


def _num_passing_starts(
    config: SynthesisConfig, orbit_height_m: float, num_starts: int, candidate: np.void
) -> int:
    """Return from how many start times, other than those of the search, a candidate passes every stage."""
    first = config.num_start_times
    start_times_utc = draw_start_times(config, int(candidate["index"]), first + num_starts)[first:]
    stages = stages_of(config)
    evaluations = [
        evaluate_from(config, orbit_height_m, stages, candidate, [start_time_utc])
        for start_time_utc in start_times_utc
    ]
    return sum(evaluation.rejection is None for evaluation in evaluations)
