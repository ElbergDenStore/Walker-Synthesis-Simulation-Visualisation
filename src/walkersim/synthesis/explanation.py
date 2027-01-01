"""Why one design does or does not cover the region, in words."""

from collections.abc import Sequence
from datetime import timedelta

import numpy as np

from walkersim.angle_text import full_angle
from walkersim.config.backhaul import describe_backhaul, service_requirement
from walkersim.config.synthesis import SynthesisConfig
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.exact_check import Design, ExactVerdict, ZoneRequirement, check_exactly
from walkersim.synthesis.candidates import design_of, zone_of
from walkersim.synthesis.closer_look import gap_at, look_closer
from walkersim.synthesis.evaluation import SEEN_CLOSER, UNDECIDED, Rejection, margin_text
from walkersim.synthesis.exact_evaluation import (
    MARGIN_TOLERANCE_deg,
    margin_range_text,
    rejection_of,
)
from walkersim.synthesis.sampled_evaluation import evaluate_by_sampling, evaluate_from
from walkersim.synthesis.search_log import count_text
from walkersim.synthesis.smallest.layouts import FreeStar
from walkersim.synthesis.stages import Stage, draw_start_times, stages_of
from walkersim.synthesis.sweep_files import SAMPLED_EVIDENCE

KM_PER_DEGREE = np.radians(1) * EARTH_RADIUS_EQUATOR_m / 1e3


def explain_design(
    config: SynthesisConfig, orbit_height_m: float, candidate: np.void
) -> tuple[str, Rejection | None]:
    """Judge one design as the search does. Return the outcome in words, and a gap if it has one.

    `candidate` is an element of `candidate_grid`. The gap is the worst of all if the search is exact,
    otherwise the first that the samples meet.
    """
    if config.verification == "exact":
        return explain_exactly(design_of(config, orbit_height_m, candidate), zone_of(config))
    text, rejection = _explain_by_sampling(config, orbit_height_m, candidate)
    return f"{describe_design(design_of(config, orbit_height_m, candidate))}\n{text}", rejection


def explain_exactly(design: Design, zone: ZoneRequirement) -> tuple[str, Rejection | None]:
    """Prove that a design covers a zone, or find its worst gap. Return the outcome in words, and the gap."""
    verdict = check_exactly(design, zone, MARGIN_TOLERANCE_deg)
    text, rejection = _outcome(design, zone, verdict)
    return f"{describe_design(design)}\n{text}", rejection


def _outcome(design: Design, zone: ZoneRequirement, verdict: ExactVerdict) -> tuple[str, Rejection | None]:
    needed = zone.min_satellites_in_view
    if verdict.is_covered:
        return (
            "Covers the region: proven for every place and all time, on circular two-body orbits.\n"
            f"The margin is {margin_text(verdict.margin_lower_bound_deg)} degrees: the footprints of the "
            "satellites could shrink by that angle, seen from the Earth's centre. It is smallest at "
            f"{_place_and_time(zone, verdict)}, where the {_deciding_rank(needed)} satellite stands at "
            f"{verdict.best_elevation_deg:.4f} degrees.",
            None,
        )
    worst = rejection_of(zone, design, verdict)
    circle = "without any footprint" if needed == 1 else f"in which nobody had {needed} satellites"
    if worst.stage == UNDECIDED:
        return (
            f"Undecided: the lowest margin is not known better than {margin_range_text(verdict)}, at "
            f"{_place_and_time(zone, verdict)}. It does not count as covering.",
            None,
        )
    return (
        f"Fails. The worst gap is at {_place_and_time(zone, verdict)}: a user there had "
        f"{_too_few(needed, worst.best_elevation_deg, zone.min_elevation_deg)}.\n"
        f"The margin is {verdict.lowest_margin_deg:.4f} degrees: the circle around that place "
        f"{circle} has a radius of {-verdict.lowest_margin_deg * KM_PER_DEGREE:.0f} km.",
        worst,
    )


def _place_and_time(zone: ZoneRequirement, verdict: ExactVerdict) -> str:
    time_utc = zone.start_time_utc + timedelta(seconds=verdict.seconds_since_start)
    return (
        f"latitude {verdict.latitude_deg:.2f}, longitude {verdict.longitude_deg:.2f}, first on "
        f"{time_utc:%Y-%m-%d at %H:%M:%S} UTC"
    )


def _explain_by_sampling(
    config: SynthesisConfig, orbit_height_m: float, candidate: np.void
) -> tuple[str, Rejection | None]:
    stages = stages_of(config)
    evaluation = evaluate_by_sampling(config, orbit_height_m, stages, candidate, num_threads=None)
    rejection = evaluation.rejection
    if rejection is not None:
        return describe_rejection(config, stages, rejection), rejection

    if config.num_confirming_start_times and not config.allows_gaps:
        lowest = look_closer(config, orbit_height_m, candidate)
        if lowest.elevation_deg < config.min_elevation_deg:
            gap = gap_at(
                lowest, config, stage=len(stages) - 1, num_samples_before=sum(evaluation.num_samples)
            )
            return describe_rejection(config, stages, gap), gap

    found, meaning = "No gap found among the sampled users", SAMPLED_EVIDENCE
    if config.allows_gaps:
        found = "The worst-covered user met the coverage threshold of every stage"
        meaning = "Such a threshold allows gaps."
    text = f"{found}: {sum(evaluation.num_samples):,} samples (users times time steps) "
    text += f"over {count_text(config.num_start_times, 'start time')}. {meaning}"
    if config.backhaul is not None:
        text += f"\nThe requirement was {service_requirement(config.backhaul)}: "
        text += f"{describe_backhaul(config.backhaul)}."
    return text, None


def count_start_times_passed(
    config: SynthesisConfig, orbit_height_m: float, candidate: np.void, num_start_times: int
) -> int:
    """Return from how many start times the design passes every sampled stage; the search used the first
    ones."""
    start_times_utc = draw_start_times(config, int(candidate["index"]), num_start_times)
    stages = stages_of(config)
    evaluations = [
        evaluate_from(config, orbit_height_m, stages, candidate, [start_time_utc], num_threads=None)
        for start_time_utc in start_times_utc
    ]
    return sum(evaluation.rejection is None for evaluation in evaluations)


def describe_design(design: Design) -> str:
    """Return the name of a design, for example "Walker Delta 4 x 14 = 56 satellites, ..."."""
    phasing = f"phasing {design.phasing:g}, " if design.kind == "delta" else ""
    spacing = ""
    if isinstance(design, FreeStar) and design.num_planes > 1:
        spacing = f"planes {full_angle(design.plane_spacing_deg)} degrees apart, "
    return (
        f"Walker {design.kind.capitalize()} {design.num_planes} x {design.sats_per_plane} = "
        f"{design.num_planes * design.sats_per_plane} satellites, {phasing}"
        f"inclination {full_angle(design.inclination_deg)} degrees, {spacing}at "
        f"{design.orbit_height_m / 1e3:g} km"
    )


def describe_rejection(config: SynthesisConfig, stages: Sequence[Stage], rejection: Rejection) -> str:
    """Return the reason for which a sampled stage rejected a candidate, in plain words."""
    stage = stages[rejection.stage]
    reason = "" if stage.allows_no_gap else f" The coverage was below {stage.min_coverage_pct:g} %."
    found_in = (
        f"stage {rejection.stage + 1} of {len(stages)} ({stage.name}: {stage.num_ues} users over "
        f"{stage.duration_s / 3600:.0f} h), from start time {rejection.start_time + 1} of "
        f"{config.num_start_times}"
    )
    if rejection.start_time == SEEN_CLOSER:
        found_in = "a closer look at one repeat of the pattern (closer_look.py)"
    return (
        f"Fails.{reason} On {rejection.time_utc:%Y-%m-%d at %H:%M:%S} UTC a user at latitude "
        f"{rejection.latitude_deg:.2f}, longitude {rejection.longitude_deg:.2f} had "
        f"{_describe_view(config, rejection)}.\n"
        f"Found in {found_in}, after {rejection.num_samples:,} samples (users times time steps)."
    )


def _describe_view(config: SynthesisConfig, rejection: Rejection) -> str:
    """Return which requirement failed: a satellite that is high enough, or one that is connected."""
    best_deg, limit_deg = rejection.best_elevation_deg, config.min_elevation_deg
    if rejection.num_in_view == 0:
        return _too_few(config.min_satellites_in_view, best_deg, limit_deg)
    failure = {
        "ground_station_in_view": "none of them in view of a ground station",
        "ground_station_through_links": "none of them connected to a ground station",
    }[service_requirement(config.backhaul)]
    return (
        f"no satellite that could serve: {rejection.num_in_view} stood at or above the limit of "
        f"{limit_deg:g} degrees, the highest at {best_deg:.4f}, but {failure} "
        f"({describe_backhaul(config.backhaul)})"
    )


def _too_few(needed: int, best_deg: float, limit_deg: float) -> str:
    """Return what a user had at a gap, given how high the satellite stood that decides."""
    had = "no satellite" if needed == 1 else f"fewer than {needed} satellites"
    return (
        f"{had}: the {_deciding_rank(needed)} stood at {best_deg:.4f} degrees, "
        f"{limit_deg - best_deg:.2g} below the limit of {limit_deg:g}"
    )


def _deciding_rank(needed: int) -> str:
    """Return which satellite, counted from the highest, decides whether a place is covered: "highest", or
    "second highest" if two are needed."""
    return {1: "highest", 2: "second highest", 3: "third highest"}.get(needed, f"{needed}th highest")
