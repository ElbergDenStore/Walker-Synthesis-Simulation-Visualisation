"""How many designs with a known gap does a sampled search let pass?

    uv run --no-sync python tools/known_gaps.py --processes 2

On perfect circles the exact check knows which designs have a gap. This takes Walker Deltas with a shallow one
from the grids that the test with SGP4 lays around the proven designs of nine regions, and sends them through
the sampled stages in two ways: as the stages were before decision D66 (even steps of time, no closer look),
and as they are now. The designs are not stored: the exact check finds the same ones each time.

There are two sets. In the first, every design already passed the two short stages at even steps, which is
where the long stage and the closer look have to do better. The second takes shallow gaps as they come. It is
the fair one for comparing the short stages, because one of the two ways chose the designs of the first set.

It takes about 20 minutes on two processors.
"""

import argparse
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from typing import NamedTuple

import numpy as np

from walkersim.config import EvenlySpaced, SynthesisConfig
from walkersim.coverage import find_first_gap
from walkersim.exact_coverage.exact_check import check_exactly
from walkersim.propagation import create_propagator
from walkersim.synthesis.candidates import candidate_grid, design_of, zone_of
from walkersim.synthesis.sampled_evaluation import evaluate_by_sampling, evaluate_from
from walkersim.synthesis.stages import draw_start_times, stages_of
from walkersim.users import spiral_users


class Region(NamedTuple):
    """A grid of Walker Deltas around the smallest one that is proven for a band of latitudes."""

    orbit_height_km: float
    latitude_range_deg: tuple[float, float]
    min_elevation_deg: float
    most_planes: int
    sizes: tuple[int, int]
    inclinations_deg: tuple[float, float]
    """In steps of an eighth of a degree."""


REGIONS = {
    "Greenland": Region(1000, (59.8, 83.6), 20, 25, (40, 47), (70.25, 83.75)),
    "40 to 60 degrees": Region(800, (40, 60), 25, 25, (103, 121), (49, 61.25)),
    "30 to 60 degrees": Region(800, (30, 60), 25, 25, (136, 160), (47.75, 60)),
    "0 to 25 degrees": Region(1200, (0, 25), 20, 39, (35, 41), (15, 25.25)),
    "the paper's region": Region(1000, (54.6, 83.7), 20, 25, (50, 58), (71.875, 82)),
    "60 to 90 degrees": Region(1000, (60, 90), 20, 25, (41, 48), (71, 84.375)),
    "New Zealand's main islands": Region(1000, (34.4, 47.3), 25, 25, (59, 69), (38.75, 51)),
    "New Zealand's main islands, lower orbit": Region(800, (34.4, 47.3), 20, 25, (59, 69), (38.75, 50.875)),
    "Denmark": Region(1200, (54.6, 57.8), 10, 24, (17, 20), (63.375, 77.875)),
}
SHALLOW_deg = 0.35
"""A gap is shallow if its margin is not further below 0 than this."""
MOST_PER_REGION = {"past the short stages": 25, "as they come": 60}
LATER_START_TIMES = 20
"""The long stage is also tried from so many, as the test with SGP4 did before."""


def config_of(region: Region) -> SynthesisConfig:
    """Return the sampled search of a region as it is now."""
    first_deg, last_deg = region.inclinations_deg
    return SynthesisConfig(
        kind="delta",
        verification="sampled",
        orbit_heights_km=(region.orbit_height_km,),
        latitude_range_deg=region.latitude_range_deg,
        min_elevation_deg=region.min_elevation_deg,
        num_planes_range=(2, region.most_planes),
        sats_per_plane_range=(1, region.sizes[1]),
        inclination_deg=EvenlySpaced(
            first=first_deg, last=last_deg, count=round(8 * (last_deg - first_deg)) + 1
        ),
        min_num_sats=region.sizes[0],
        max_num_sats=region.sizes[1],
        target_num_candidates=1,
    )


def as_before(config: SynthesisConfig) -> SynthesisConfig:
    """Return the same search with the stages as they were before decision D66."""
    return replace(config, moment_layout="even", closer_look=False)


def shallow_gaps(config: SynthesisConfig) -> Iterator[np.void]:
    """Yield the candidates with a shallow gap, in an order that is random but always the same."""
    height_m, zone = config.orbit_height_values_km()[0] * 1e3, zone_of(config)
    grid = candidate_grid(config)
    grid = grid[grid["num_sats"] >= config.min_num_sats]
    places = spiral_users(config.latitude_range_deg, config.longitude_range_deg, 1500)
    moments_s = np.sort(np.random.default_rng(9).uniform(0, 6000, 60))
    for candidate in np.random.default_rng(3).permutation(grid):
        design = design_of(config, height_m, candidate)
        propagator = create_propagator("kepler", design.orbits(zone), config.start_time_utc)
        # Most designs have a deep gap. To see that takes far less time than the exact check.
        deep_deg = config.min_elevation_deg - 1.5
        if find_first_gap(propagator, places.latitude_deg, places.longitude_deg, moments_s, deep_deg, 1):
            continue
        verdict = check_exactly(design, zone, 1e-4)
        if not verdict.is_covered and verdict.lowest_margin_deg >= -SHALLOW_deg:
            yield candidate


def counts_of_region(region: Region) -> dict[tuple[str, str], np.ndarray]:
    """Return for each set and each way how many designs there are, how many passed the stages (`_passed`),
    and the seconds that a design took."""
    now = config_of(region)
    ways = {"before": as_before(now), "now": now}
    sets = {name: [] for name in MOST_PER_REGION}
    for candidate in shallow_gaps(now):
        if len(sets["as they come"]) < MOST_PER_REGION["as they come"]:
            sets["as they come"].append(candidate)
        if len(sets["past the short stages"]) < MOST_PER_REGION["past the short stages"]:
            height_m = region.orbit_height_km * 1e3
            short_stages = stages_of(ways["before"])[:2]
            if evaluate_by_sampling(ways["before"], height_m, short_stages, candidate).rejection is None:
                sets["past the short stages"].append(candidate)
        elif len(sets["as they come"]) == MOST_PER_REGION["as they come"]:
            break
    return {
        (name, way): np.sum([_passed(config, candidate) for candidate in candidates], axis=0)
        for name, candidates in sets.items()
        for way, config in ways.items()
    }


def _passed(config: SynthesisConfig, candidate: np.void) -> list[float]:
    """Return 1 for the design itself, then 0 or 1: did it pass the first stage, also the second, also the
    third, and the third from the later start times instead. Then the seconds until it was decided."""
    height_m, stages = config.orbit_height_values_km()[0] * 1e3, stages_of(config)
    evaluation = evaluate_by_sampling(config, height_m, stages, candidate)
    num_passed = 3 if evaluation.rejection is None else evaluation.rejection.stage
    starts = draw_start_times(config, int(candidate["index"]), config.num_start_times + LATER_START_TIMES)
    later = num_passed >= 2 and (
        evaluate_from(config, height_m, stages[2:], candidate, starts[config.num_start_times :]).rejection
        is None
    )
    seconds = float(np.nansum(evaluation.evaluation_time_s))
    return [1, *(num_passed >= stage for stage in (1, 2, 3)), later, seconds]


def main() -> None:
    """Print a table of the counts."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--processes", type=int, default=2, help="how many regions at the same time")
    with ProcessPoolExecutor(parser.parse_args().processes) as processes:
        counts = list(processes.map(counts_of_region, REGIONS.values()))
    heads = f"{'all':>5} {'passed 1':>9} {'2':>5} {'3':>5} {'3 from 20':>10}  s each"
    print(f"{'Designs with a known gap':32} {heads}")
    for name, way in counts[0]:
        *passed, seconds = np.sum([of_region[name, way] for of_region in counts], axis=0)
        num, first, second, third, later = map(int, passed)
        print(
            f"{name + ', ' + way:32} {num:5} {first:9} {second:5} {third:5} {later:10}  {seconds / num:.2f}"
        )


if __name__ == "__main__":
    main()
