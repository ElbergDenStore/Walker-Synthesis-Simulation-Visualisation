"""All candidates of one layout decided together: equal planes, satellites and phasing, many inclinations.

The grid of a Walker Delta has about a hundred inclinations per layout, a tenth of a degree apart. A layout
that is too small has nearly the same gap at all of them. So one candidate, in the middle, goes through the
exact check (exact_evaluation.py). The place and time of its gap are then looked up for all others of the
layout in the simulation. Whoever has no satellite there has a gap too, seen directly: this takes no proof,
and nothing is concluded from one candidate about another. Those that are covered there are taken in the same
way, again from the middle, until none is left.

So a candidate is called covering only after an exact check of its own, and every gap on record was seen by
the simulation. What changes against a check of each candidate is only which of its gaps is on record.
"""

import time

import numpy as np

from walkersim import _core
from walkersim.config.synthesis import SynthesisConfig
from walkersim.exact_coverage.exact_check import Design
from walkersim.propagation import earth_frame_at
from walkersim.synthesis.candidates import design_of, zone_of
from walkersim.synthesis.evaluation import Rejection
from walkersim.synthesis.exact_evaluation import evaluate_exactly
from walkersim.synthesis.outcomes import Outcomes, nothing_known, outcomes_of
from walkersim.synthesis.rejections import NOT_REJECTED

CLEAR_GAP_deg = 1e-6
"""How far below the minimum elevation the highest satellite must be for a gap of another candidate to count.
The simulation computes an elevation to about 1e-8 degrees. A candidate whose gap is shallower is left for an
exact check of its own, so that rounding never decides."""


def layouts_of(config: SynthesisConfig, candidates: np.ndarray) -> list[np.ndarray]:
    """Return the candidates, in the order of `candidate_grid`, cut into parts that `evaluate_layout` takes.

    The planes of a Walker Star are as far apart as its inclination allows, so each inclination is a layout of
    its own.
    """
    if config.kind == "star":
        return np.split(candidates, np.arange(1, len(candidates)))
    is_other_layout = np.any(
        [np.diff(candidates[name]) != 0 for name in ("num_planes", "sats_per_plane", "phasing")], axis=0
    )
    return np.split(candidates, np.flatnonzero(is_other_layout) + 1)


def evaluate_layout(config: SynthesisConfig, orbit_height_m: float, candidates: np.ndarray) -> Outcomes:
    """Decide candidates, `[candidate]` of `CANDIDATE_DTYPE`, that differ only in their inclination."""
    outcomes = nothing_known(len(candidates), num_stages=1)
    open_rows = np.arange(len(candidates))
    while len(open_rows):
        middle, others = open_rows[len(open_rows) // 2], np.delete(open_rows, len(open_rows) // 2)
        evaluation = evaluate_exactly(config, orbit_height_m, candidates[middle])
        _record(outcomes, middle, outcomes_of([evaluation]))
        if evaluation.rejection is not None and len(others):
            begin_s = time.perf_counter()
            design = design_of(config, orbit_height_m, candidates[middle])
            best_deg = _best_elevations_deg(
                config, design, candidates["inclination_deg"][others], evaluation.rejection
            )
            has_gap = best_deg < config.min_elevation_deg - CLEAR_GAP_deg
            outcomes.num_samples[others] += 1
            outcomes.evaluation_time_s[others] += (time.perf_counter() - begin_s) / len(others)
            same_gap = np.repeat(outcomes.rejections[middle], np.count_nonzero(has_gap))
            same_gap["best_elevation_deg"] = best_deg[has_gap]
            same_gap["num_samples"] = outcomes.num_samples[others[has_gap], 0]
            outcomes.rejections[others[has_gap]] = same_gap
            others = others[~has_gap]
        open_rows = others
    return outcomes


def _record(outcomes: Outcomes, row: int, checked: Outcomes) -> None:
    """Write down what an exact check found, after the places that were looked at before it."""
    outcomes.num_samples[row] += checked.num_samples[0]
    outcomes.evaluation_time_s[row] += checked.evaluation_time_s[0]
    outcomes.coverage_pct[row] = checked.coverage_pct[0]
    outcomes.margin_deg[row] = checked.margin_deg[0]
    outcomes.rejections[row] = checked.rejections[0]
    if checked.rejections["stage"][0] != NOT_REJECTED:
        outcomes.rejections["num_samples"][row] = outcomes.num_samples[row, 0]


def _best_elevations_deg(
    config: SynthesisConfig, design: Design, inclinations_deg: np.ndarray, gap: Rejection
) -> np.ndarray:
    """Return how high the highest satellite stands at the place and time of a gap, `[inclination]`, if the
    design had these inclinations."""
    return _core.best_elevations_deg(
        design.orbits(zone_of(config)),
        np.radians(inclinations_deg),
        earth_frame_at(config.start_time_utc, config.earth_frame),
        gap.latitude_deg,
        gap.longitude_deg,
        (gap.time_utc - config.start_time_utc).total_seconds(),
    )
