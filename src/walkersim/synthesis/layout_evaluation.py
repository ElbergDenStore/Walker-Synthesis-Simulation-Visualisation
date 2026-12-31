"""All candidates of one layout decided together: equal planes, satellites and phasing, many inclinations.

The grid of a Walker Delta has about a hundred inclinations per layout, a tenth of a degree apart. A layout
that is too small has nearly the same gap at all of them. So one candidate, in the middle, goes through the
exact check (exact_evaluation.py). The place and time of its gap are then looked up for all others of the
layout in the simulation. Whoever has no satellite there, or fewer than `min_satellites_in_view`, has a gap
too, seen directly: this takes no proof, and nothing is concluded from one candidate about another. Those that
are covered there are taken in the same way, again from the middle, until none is left.

If the middle candidate is undecided, the place of its lowest margin is looked up just the same. What is seen
there is a fact about each of the others and does not depend on what the middle one is. Those with a clear gap
there are rejected; the undecided one alone is recorded as undecided.

So a candidate is called covering, or undecided, only after an exact check of its own, and every gap on record
was seen by the simulation at the place and time on record. What changes against a check of each candidate is
only which of its gaps is on record.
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
A candidate whose gap is shallower is left for an exact check of its own, so that rounding never decides.

Angles of a few turns in double precision place a satellite to 1e-14 of the orbit radius, so from 200 km up a
user sees it in the right direction to 1e-10 degrees, and its elevation is wrong by no more than that. This is
far above it, so that another program sees the gap too."""

SINE_ROUNDING = 32 * 2.0**-53
"""How much the roundings in the sine of an elevation can add up to. An elevation is computed from its sine,
so besides the direction it has this error, divided by the cosine of the elevation: 2e-13 degrees at 20
degrees and 1e-9 at 89.99, but up to 5e-6 straight overhead, where the sine hardly changes with the elevation.

An operation is wrong by half a unit in the last place, 2^-53 of its result, and a sine or cosine by twice
that. Counted in this unit:

- the sine, (line of sight . vertical) / range: 5 for the length of the vertical, 3 for the product, 3 for the
  range, 1 for the division;
- the visibility rule, which compares the squares of the sine and of the limit: 13, as an error of the sine;
- turning the elevation and the limit into sines again: 2 each.

That is 29 in all, and 32 is the next power of two."""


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
            has_gap = is_clearly_below(best_deg, config.min_elevation_deg)
            outcomes.num_samples[others] += 1
            outcomes.evaluation_time_s[others] += (time.perf_counter() - begin_s) / len(others)
            # The place and time are those of the middle candidate, the gap is their own.
            same_gap = np.repeat(outcomes.rejections[middle], np.count_nonzero(has_gap))
            same_gap["stage"] = 0
            same_gap["best_elevation_deg"] = best_deg[has_gap]
            same_gap["num_samples"] = outcomes.num_samples[others[has_gap], 0]
            outcomes.rejections[others[has_gap]] = same_gap
            others = others[~has_gap]
        open_rows = others
    return outcomes


def is_clearly_below(best_elevation_deg: np.ndarray, min_elevation_deg: float) -> np.ndarray:
    """Return whether elevations that the simulation computed are below the limit by more than
    `CLEAR_GAP_deg`, also if rounding made their sines too small."""
    highest_possible_sine = np.sin(np.radians(best_elevation_deg)) + SINE_ROUNDING
    return highest_possible_sine < np.sin(np.radians(min_elevation_deg - CLEAR_GAP_deg))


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
    config: SynthesisConfig, design: Design, inclinations_deg: np.ndarray, place: Rejection
) -> np.ndarray:
    """Return how high the highest satellite stands at a place and time, `[inclination]`, if the design had
    these inclinations. If k satellites are needed, it is the k-th highest: when that one is out of view, at
    most k - 1 are in view."""
    return _core.best_elevations_deg(
        design.orbits(zone_of(config)),
        np.radians(inclinations_deg),
        earth_frame_at(config.start_time_utc, config.earth_frame),
        place.latitude_deg,
        place.longitude_deg,
        place.seconds_since_start,
        config.min_satellites_in_view,
    )
