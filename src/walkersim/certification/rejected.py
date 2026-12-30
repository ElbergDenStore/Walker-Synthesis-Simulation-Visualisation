"""Would a rejected smaller design pass with another start time? A second look at half (i) of the claim.

The grid search is run again at one orbit height from the smallest candidate on. A sample of the candidates
that are smaller than the size it finds, and that it rejected, goes through all stages again from other
start times: every candidate that got past the first stage, and a random sample of the others. A candidate
that passes then is handed to the exact check, which says whether it covers or was accepted falsely.
"""

from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import partial

import numpy as np

from walkersim.certification.exact_check import ZoneRequirement, find_gap
from walkersim.certification.exact_search import design_of
from walkersim.config.synthesis import SynthesisConfig
from walkersim.synthesis.gridsearch import gridsearch
from walkersim.synthesis.stages import draw_start_time, stages_of, worst_coverage_pct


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
    found_size = int(sizes[search.passed[:, -1]].min())
    is_smaller = sizes < found_size
    num_stages_passed = search.passed.sum(axis=1)
    failed_in = [is_smaller & (num_stages_passed == stage) for stage in range(len(search.stages))]

    random = np.random.default_rng(config.seed)
    first_stage_failures = np.flatnonzero(failed_in[0])
    from_first_stage = random.choice(first_stage_failures, num_from_first_stage, replace=False)
    late_failures = np.flatnonzero(is_smaller & (num_stages_passed > 0))

    count = partial(_num_passing_starts, config, orbit_height_m, num_starts)
    with ProcessPoolExecutor(num_processes) as processes:
        early = np.array(list(processes.map(count, search.candidates[from_first_stage], chunksize=8)))
        late = np.array(list(processes.map(count, search.candidates[late_failures])), dtype=int)

    zone = ZoneRequirement(
        config.latitude_range_deg, config.min_elevation_deg, config.earth_frame, config.start_time_utc
    )
    accepted = [
        *search.candidates[from_first_stage[early > 0]],
        *search.candidates[late_failures[late > 0]],
    ]
    verdicts = [
        find_gap(design_of(config.kind, orbit_height_m / 1e3, candidate), zone) for candidate in accepted
    ]
    return {
        "orbit_height_km": f"{orbit_height_m / 1e3:g}",
        "size_found": found_size,
        "num_smaller": int(is_smaller.sum()),
        **{
            f"num_failed_{stage.name}": int(failed.sum())
            for stage, failed in zip(search.stages, failed_in, strict=True)
        },
        "num_starts": num_starts,
        "num_resampled_ultrafast": num_from_first_stage,
        "num_of_those_accepted": int(np.count_nonzero(early)),
        "num_resampled_later_stages": len(late_failures),
        "num_of_those_accepted_later": int(np.count_nonzero(late)),
        "largest_share_of_starts_accepted": round(max([0, *early, *late]) / num_starts, 3),
        "num_accepted_that_cover": sum(verdict.is_covered for verdict in verdicts),
    }


def _num_passing_starts(
    config: SynthesisConfig, orbit_height_m: float, num_starts: int, candidate: np.void
) -> int:
    """Return from how many other start times a candidate passes every stage."""
    num_passing = 0
    for number in range(1, num_starts + 1):
        # Another seed is another start time, drawn as the search draws it.
        start_time_utc = draw_start_time(
            replace(config, seed=config.seed + 1000 * number), int(candidate["index"])
        )
        num_passing += all(
            stage.passes(worst_coverage_pct(config, orbit_height_m, candidate, stage, start_time_utc))
            for stage in stages_of(config)
        )
    return num_passing
