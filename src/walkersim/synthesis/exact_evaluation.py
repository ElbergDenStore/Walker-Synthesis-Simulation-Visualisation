"""One candidate decided with a proof: it covers the region at every place and all the time, or it has a gap.

The proof is in `walkersim.exact_coverage`. Every gap is looked up in the simulation too, which computes the
satellites with other code, so a rejection does not rest on the proof. A candidate is rejected at the first
gap met, which takes a fraction of a millisecond for most. One that covers gets its margin, which takes about
15 ms.
"""

import logging
import time
from datetime import timedelta
from functools import lru_cache

import numpy as np

from walkersim.config.synthesis import SynthesisConfig
from walkersim.exact_coverage.exact_check import (
    Design,
    ExactVerdict,
    ZoneRequirement,
    check_exactly,
    find_gap,
    is_confirmed_by_simulation,
)
from walkersim.synthesis.evaluation import UNDECIDED, Evaluation, Rejection

logger = logging.getLogger(__name__)

EXACT_STAGE = "exact"
"""The name under which files and tables count what was decided this way."""

MARGIN_TOLERANCE_deg = 1e-4
"""How far the margin of a design may be below its true value. Ten times less takes a tenth longer."""


def evaluate_exactly(config: SynthesisConfig, orbit_height_m: float, candidate: np.void) -> Evaluation:
    """Prove that a candidate, an element of `candidate_grid`, covers the region, or return a gap."""
    begin_s = time.perf_counter()
    design, zone = design_of(config, orbit_height_m, candidate), zone_of(config)
    verdict = find_gap(design, zone, MARGIN_TOLERANCE_deg)
    if not (verdict.is_covered or is_confirmed_by_simulation(design, zone, verdict)):
        # The first gap met can be too shallow for two programs to agree on; the deepest place decides.
        verdict = check_exactly(design, zone, MARGIN_TOLERANCE_deg)
    rejection = None if verdict.is_covered else rejection_of(config, design, verdict)
    if rejection is not None and rejection.stage == UNDECIDED:
        logger.warning("Undecided, %s: %s", margin_range_text(verdict), design)
    return Evaluation(
        rejection=rejection,
        coverage_pct=[100.0 if verdict.is_covered else np.nan],
        num_samples=[verdict.num_points],
        evaluation_time_s=[time.perf_counter() - begin_s],
        margin_deg=verdict.margin_lower_bound_deg if verdict.is_covered else None,
    )


def rejection_of(config: SynthesisConfig, design: Design, verdict: ExactVerdict) -> Rejection:
    """Return a verdict that is no proof in the form in which the search records gaps."""
    return Rejection(
        stage=0 if is_confirmed_by_simulation(design, zone_of(config), verdict) else UNDECIDED,
        start_time=0,
        num_samples=verdict.num_points,
        time_utc=config.start_time_utc + timedelta(seconds=verdict.seconds_since_start),
        latitude_deg=verdict.latitude_deg,
        longitude_deg=verdict.longitude_deg,
        best_elevation_deg=verdict.best_elevation_deg,
        num_in_view=0,
    )


def margin_range_text(verdict: ExactVerdict) -> str:
    """Return the two bounds of the lowest margin in words."""
    return f"margin between {verdict.margin_lower_bound_deg:.2g} and {verdict.lowest_margin_deg:.2g} degrees"


def design_of(config: SynthesisConfig, orbit_height_m: float, candidate: np.void) -> Design:
    """Return a candidate as a design at an orbit height."""
    return Design(
        kind=config.kind,
        orbit_height_m=orbit_height_m,
        inclination_deg=float(candidate["inclination_deg"]),
        num_planes=int(candidate["num_planes"]),
        sats_per_plane=int(candidate["sats_per_plane"]),
        phasing=float(candidate["phasing"]),
    )


@lru_cache(maxsize=4)
def zone_of(config: SynthesisConfig) -> ZoneRequirement:
    """Return the region of a configuration, kept for all candidates of a search."""
    return ZoneRequirement(
        config.latitude_range_deg, config.min_elevation_deg, config.earth_frame, config.start_time_utc
    )
