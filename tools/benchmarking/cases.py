"""What the benchmark runs. To add a case, add a `Case` to `CASES` and store its result with
`python -m tools.benchmark write-expected <name>`; nothing else needs to change.

The sizes are those of the real work: the Walker Delta sweep of the paper (preset `regional_delta`), at
1040 km, where the smallest designs have 56 satellites.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any

import numpy as np

from tools.benchmarking.checks import Description, Near, Same, counts, measurements
from walkersim.config import SynthesisConfig, load_preset
from walkersim.coverage import Coverage, simulate_coverage
from walkersim.propagation import create_propagator, walker_delta_orbits
from walkersim.results import SimulationResult
from walkersim.simulate import simulate
from walkersim.synthesis.evaluation import Evaluation
from walkersim.synthesis.exact_evaluation import MARGIN_TOLERANCE_deg, evaluate_exactly
from walkersim.synthesis.explain import find_candidate
from walkersim.synthesis.gridsearch import gridsearch
from walkersim.synthesis.gridsearch_result import GridsearchResult
from walkersim.synthesis.smallest.found_design import FoundDesign
from walkersim.synthesis.smallest.layouts import DeltaFamily
from walkersim.synthesis.smallest.result_files import zone_of
from walkersim.synthesis.smallest.search import FamilySearch
from walkersim.synthesis.stages import StageCheck, check_stage, draw_start_times, stages_of
from walkersim.users import equal_area_users


@dataclass(frozen=True)
class Case:
    """One piece of work whose time is measured."""

    name: str
    what: str
    """One line for the reader of the table."""
    prepare: Callable[[], Callable[[int], Any]]
    """Does everything that is not to be timed, and returns the function that is. The argument of that
    function is the number of threads."""
    describe: Callable[[Any], Description]
    """Reduces what that function returned to the numbers that are checked."""
    uses_threads: bool = True
    """False for work that always runs on one thread; it is then not measured with all threads."""


EXACT_SWEEP = load_preset("regional_delta")
SWEEP = replace(
    EXACT_SWEEP, verification="sampled", user_layout="equal_area", moment_layout="even", closer_look=False
)
"""With the users in rows of the published paper, so that times can be compared with those before the exact
search."""
ORBIT_HEIGHT_m = 1040e3
EPOCH = datetime(2025, 6, 1, 12, tzinfo=UTC)

# The first design passes every stage. Each of the others is typical of those that a stage of the search
# rejects, and has one user who is deepest in the gap, not two by symmetry.
PASSING_DESIGN = dict(num_planes=4, sats_per_plane=14, inclination_deg=76.73, phasing=2)
GAP_AT_FIRST_STEP = dict(num_planes=4, sats_per_plane=14, inclination_deg=70.0, phasing=0)
GAP_AT_SECOND_STEP = dict(num_planes=4, sats_per_plane=14, inclination_deg=74.09, phasing=1)
GAP_AT_FOURTH_STEP = dict(num_planes=8, sats_per_plane=7, inclination_deg=74.55, phasing=3)

POSITION_TOLERANCE_m = 1e-5
"""An orbit angle grows to 1400 rad in the 16 days of the last stage. A double holds it to 2e-13 rad, which is
2e-6 m at orbit radius, and a formula rounds it a few times."""

ELEVATION_TOLERANCE_deg = 1e-9
"""The tolerance above, seen from 1000 km."""

DECIBEL_TOLERANCE_dB = 1e-6
"""PLAN.md, "How the port is checked": the link budget kernels."""

THROUGHPUT_TOLERANCE_Mbps = 1e-5
"""The tolerance above: one decibel of SINR is worth about 15 Mbit/s in the band of 50 MHz."""


def positions(propagator_name: str, earth_frame: str) -> Callable[[], Callable[[int], np.ndarray]]:
    """The satellites at every time step of the last stage of the search, as `[time, satellite, xyz]`."""

    def prepare() -> Callable[[int], np.ndarray]:
        orbits = walker_delta_orbits(ORBIT_HEIGHT_m, **PASSING_DESIGN)
        propagator = create_propagator(propagator_name, orbits, EPOCH, earth_frame)
        times_s = np.arange(2147) * SWEEP.sample_time_s
        return lambda num_threads: propagator.positions_ecef(times_s)

    return prepare


def describe_positions(positions_m: np.ndarray) -> Description:
    return measurements("positions_m", positions_m, POSITION_TOLERANCE_m)


def first_gap(stage_number: int, design: dict[str, float]) -> Callable[[], Callable[[int], StageCheck]]:
    """One design in one stage (0, 1, 2) of the search, from one start time."""

    def prepare() -> Callable[[int], StageCheck]:
        stage = stages_of(SWEEP)[stage_number]
        candidate = find_candidate(SWEEP, **design)
        start_time_utc = draw_start_times(SWEEP, int(candidate["index"]), 1)[0]
        return lambda num_threads: check_stage(
            SWEEP, ORBIT_HEIGHT_m, candidate, stage, start_time_utc, num_threads
        )

    return prepare


def describe_stage_check(check: StageCheck) -> Description:
    description = {"passed": Same(check.passed), "num_samples": Same(check.num_samples)}
    if check.gap is not None:
        description["gap_time_step"] = Same(check.gap.time_step)
        description["gap_ue"] = Same(check.gap.ue)
        description["gap_best_elevation_deg"] = Near([check.gap.best_elevation_deg], ELEVATION_TOLERANCE_deg)
    return description


def search_one_height(sweep: SynthesisConfig) -> Callable[[], Callable[[int], GridsearchResult]]:
    """The candidates that the sweep tries at 1040 km, after what it found at 1050 km."""

    def prepare() -> Callable[[int], GridsearchResult]:
        config = replace(sweep, min_num_sats=54)
        return lambda num_threads: gridsearch(config, ORBIT_HEIGHT_m, num_threads=num_threads)

    return prepare


def search_global_band() -> Callable[[int], GridsearchResult]:
    """The whole grid of the preset `global_delta` at 500 km: a request of the expensive kind."""
    return lambda num_threads: gridsearch(load_preset("global_delta"), 500e3, num_threads=num_threads)


def search_every_design() -> Callable[[int], list[FoundDesign]]:
    """The main search for Greenland from 1000 km: the fewest satellites, and what fewer planes cost."""
    config = load_preset("greenland")
    return lambda num_threads: list(FamilySearch(zone_of(config), DeltaFamily()).designs_at(1000e3))


def describe_designs(designs: list[FoundDesign]) -> Description:
    return {"satellites_and_planes": Same([[one.num_sats, one.num_planes] for one in designs])}


def describe_search(result: GridsearchResult) -> Description:
    rejections = result.rejections
    designs = result.passing[["num_planes", "sats_per_plane", "inclination_deg", "phasing"]]
    return {
        "num_entered": Same(result.num_entered.tolist()),
        "num_passed": Same(result.num_passed.tolist()),
        "passing": Same([list(design) for design in designs.tolist()]),
        # Every rejected candidate with its proof: the stage, start time and time step of its gap, and how
        # deep it was. The longitude of the gap is left out. A symmetric design leaves several users of a
        # parallel equally deep in the gap, and rounding decides which of them is named: with other compiler
        # flags it is another one for 172 of the 9402.
        **counts("rejection_stage", rejections["stage"]),
        **counts("rejection_start_time", rejections["start_time"]),
        **counts("rejection_num_samples", rejections["num_samples"]),
        **measurements("rejection_latitude_deg", rejections["latitude_deg"], ELEVATION_TOLERANCE_deg),
        **measurements("rejection_elevation_deg", rejections["best_elevation_deg"], ELEVATION_TOLERANCE_deg),
    }


def describe_exact_search(result: GridsearchResult) -> Description:
    """What is proven. Which gap of a rejected candidate is met first is not part of the result."""
    designs = result.passing[["num_planes", "sats_per_plane", "inclination_deg", "phasing"]]
    return {
        "num_decided": Same(len(result.candidates)),
        "passing": Same([list(design) for design in designs.tolist()]),
        **measurements("margin_deg", result.margin_deg[result.is_passing], MARGIN_TOLERANCE_deg),
    }


def prove_one_design() -> Callable[[int], Evaluation]:
    candidate = find_candidate(EXACT_SWEEP, **PASSING_DESIGN)
    return lambda num_threads: evaluate_exactly(EXACT_SWEEP, ORBIT_HEIGHT_m, candidate)


def describe_proof(evaluation: Evaluation) -> Description:
    return {"margin_deg": Near([evaluation.margin_deg], MARGIN_TOLERANCE_deg)}


def coverage_of_many_users() -> Callable[[int], Coverage]:
    """The users of the stricter check for the review (21 460), for a tenth of its 21 460 time steps.
    The design has gaps, so that counting them is checked too."""
    orbits = walker_delta_orbits(ORBIT_HEIGHT_m, **GAP_AT_SECOND_STEP)
    propagator = create_propagator("kepler", orbits, EPOCH)
    users = equal_area_users(SWEEP.latitude_range_deg, SWEEP.longitude_range_deg, 21460)
    times_s = np.arange(2146) * SWEEP.sample_time_s
    return lambda num_threads: simulate_coverage(
        propagator, users.latitude_deg, users.longitude_deg, times_s, SWEEP.min_elevation_deg, num_threads
    )


def describe_coverage(coverage: Coverage) -> Description:
    return {
        **counts("num_uncovered_steps", coverage.num_uncovered_steps),
        **counts("min_visible_satellites", coverage.min_visible_satellites),
        **counts("num_gaps", coverage.num_gaps),
        **counts("longest_gap_steps", coverage.longest_gap_steps),
        # A sum of integers divided by the 2146 time steps: a different sum differs by 5e-4.
        **measurements("mean_visible_satellites", coverage.mean_visible_satellites, 1e-12),
    }


def link_simulation() -> Callable[[int], SimulationResult]:
    """What `walkersim simulate default_walker_star` computes, without starting Python and writing files."""
    config = load_preset("default_walker_star")
    return lambda num_threads: simulate(config, num_threads=num_threads)


def describe_link(result: SimulationResult) -> Description:
    return {
        **counts("num_visible", result.service.num_visible),
        **counts("serving_satellite", result.service.serving_satellite),
        **counts("serving_beam", result.link.signals.serving_beam),
        **measurements("SNR_dB", result.link.budget.SNR_dB, DECIBEL_TOLERANCE_dB),
        **measurements("SINR_dB", result.link.budget.SINR_dB, DECIBEL_TOLERANCE_dB),
        **measurements(
            "throughput_Mbps", result.link.throughput.throughput_bit_s / 1e6, THROUGHPUT_TOLERANCE_Mbps
        ),
    }


CASES = (
    Case(
        "positions-kepler",
        "56 satellites at 2147 times, two-body motion, equator_of_date",
        positions("kepler", "equator_of_date"),
        describe_positions,
        uses_threads=False,
    ),
    Case(
        "positions-iau-2006",
        "the same with precession and nutation, iau_2006",
        positions("kepler", "iau_2006"),
        describe_positions,
        uses_threads=False,
    ),
    Case(
        "positions-sgp4",
        "the same with SGP4",
        positions("sgp4", "equator_of_date"),
        describe_positions,
        uses_threads=False,
    ),
    Case(
        "stage-1-pass",
        "search stage 1: 200 users, 17 times, no gap",
        first_gap(0, PASSING_DESIGN),
        describe_stage_check,
    ),
    Case(
        "stage-1-fail",
        "search stage 1, gap at the first time step",
        first_gap(0, GAP_AT_FIRST_STEP),
        describe_stage_check,
    ),
    Case(
        "stage-2-pass",
        "search stage 2: 800 users, 273 times, no gap",
        first_gap(1, PASSING_DESIGN),
        describe_stage_check,
    ),
    Case(
        "stage-2-fail",
        "search stage 2, gap at the second time step",
        first_gap(1, GAP_AT_SECOND_STEP),
        describe_stage_check,
    ),
    Case(
        "stage-3-pass",
        "search stage 3: 2146 users, 2147 times, no gap",
        first_gap(2, PASSING_DESIGN),
        describe_stage_check,
    ),
    Case(
        "stage-3-fail",
        "search stage 3, gap at the fourth time step",
        first_gap(2, GAP_AT_FOURTH_STEP),
        describe_stage_check,
    ),
    Case(
        "search-1040km",
        "the sampled Delta sweep at one orbit height",
        search_one_height(SWEEP),
        describe_search,
    ),
    Case(
        "search-1040km-exact",
        "the same candidates, decided exactly",
        search_one_height(EXACT_SWEEP),
        describe_exact_search,
    ),
    Case(
        "search-global-exact",
        "every Delta of the preset global_delta up to 182 satellites, 500 km",
        search_global_band,
        describe_exact_search,
    ),
    Case(
        "search-every-delta",
        "the main search: every Delta for Greenland from 1000 km",
        search_every_design,
        describe_designs,
        uses_threads=False,
    ),
    Case(
        "exact-proof",
        "proof that one design covers, with its margin",
        prove_one_design,
        describe_proof,
        uses_threads=False,
    ),
    Case(
        "coverage",
        "21 460 users, 2146 times, counting all visible satellites",
        coverage_of_many_users,
        describe_coverage,
    ),
    Case(
        "link",
        "coverage and downlink of the preset default_walker_star",
        link_simulation,
        describe_link,
    ),
)
