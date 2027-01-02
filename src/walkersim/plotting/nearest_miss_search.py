"""Which design with fewer satellites comes closest to covering a region: the search behind nearest_miss.py.

The files of a grid search cannot say it. They hold some gap of each design, not its worst one, and a
design with a shallow gap on record can have a deep one elsewhere.
"""

import heapq
from collections.abc import Sequence

import numpy as np

from walkersim import _core
from walkersim.config import SynthesisConfig
from walkersim.exact_coverage.exact_check import Design, ExactVerdict, check_exactly, find_gap
from walkersim.propagation import earth_frame_at
from walkersim.synthesis.candidates import candidate_grid, design_of, zone_of
from walkersim.synthesis.layout_evaluation import layouts_of

TOLERANCE_deg = 0.05
"""How well the worst moments are known when designs are compared: about 5 km on the ground."""
FIRST_LOOKS = 3
"""Places at which every layout is looked at before the worst moments are worked out."""


class _Layout:
    """Designs that differ in their inclination only, and what is known of how bad their worst moments are."""

    def __init__(self, config: SynthesisConfig, orbit_height_m: float, candidates: np.ndarray) -> None:
        self.config, self.orbit_height_m, self.candidates = config, orbit_height_m, candidates
        self.at_most_deg = np.full(len(candidates), np.inf)
        """`[candidate]` At the worst moment, the satellite that decides stands no higher than this: the
        highest, or the k-th highest if k are needed."""

    @property
    def promise_deg(self) -> float:
        """The most that can be hoped for from any design that has not been worked out yet."""
        return float(self.at_most_deg.max())

    def most_promising(self) -> np.void:
        """Return the design that may have the least bad worst moment."""
        return self.candidates[int(self.at_most_deg.argmax())]

    def look_at(self, design: Design, moment: ExactVerdict) -> None:
        """Learn from one place and time what it means for all inclinations of the layout."""
        elevations_deg = _core.best_elevations_deg(
            design.orbits(zone_of(self.config)),
            np.radians(self.candidates["inclination_deg"]),
            earth_frame_at(self.config.start_time_utc, self.config.earth_frame),
            moment.latitude_deg,
            moment.longitude_deg,
            moment.seconds_since_start,
            self.config.min_satellites_in_view,
        )
        self.at_most_deg = np.minimum(self.at_most_deg, elevations_deg)

    def cross_out(self, candidate: np.void) -> None:
        """Take a design off the list, because its worst moment is known."""
        self.at_most_deg[self.candidates["index"] == candidate["index"]] = -np.inf


def find_nearest_miss(
    config: SynthesisConfig, orbit_height_m: float, fewer_than: int
) -> tuple[np.void, ExactVerdict]:
    """Return the design with fewer than `fewer_than` satellites whose worst moment is the least bad.

    One look at any place and time tells how high a design's highest satellite stands at most at its worst
    moment. If k satellites are needed, the same holds for the k-th highest. So the designs are taken in the
    order of what they still promise, and each is worked out exactly. When nothing left promises more than the
    best one found, that one is it. This takes a second or a few, because of many thousands of designs only
    some dozens have to be worked out.
    """
    if config.verification != "exact":
        raise ValueError('the nearest miss is known only for a search with verification = "exact"')
    grid = candidate_grid(config)
    grid = grid[(grid["num_sats"] < fewer_than) & (grid["num_sats"] >= config.min_num_sats)]
    if len(grid) == 0:
        raise ValueError(f"the search has no design with fewer than {fewer_than} satellites")
    layouts = [_Layout(config, orbit_height_m, candidates) for candidates in layouts_of(config, grid)]
    zone = zone_of(config)
    for layout in layouts:
        for _ in range(FIRST_LOOKS):
            design = design_of(config, orbit_height_m, layout.most_promising())
            layout.look_at(design, find_gap(design, zone, TOLERANCE_deg))

    best, best_verdict = None, None
    queue = [(-layout.promise_deg, number) for number, layout in enumerate(layouts)]
    heapq.heapify(queue)
    while queue and (best_verdict is None or -queue[0][0] > best_verdict.best_elevation_deg):
        _, number = heapq.heappop(queue)
        layout = layouts[number]
        candidate = layout.most_promising()
        design = design_of(config, orbit_height_m, candidate)
        verdict = check_exactly(design, zone, TOLERANCE_deg)
        is_miss = verdict.has_gap
        if is_miss and (best_verdict is None or verdict.best_elevation_deg > best_verdict.best_elevation_deg):
            best, best_verdict = candidate, verdict
        layout.look_at(design, verdict)
        layout.cross_out(candidate)
        if np.isfinite(layout.promise_deg):
            heapq.heappush(queue, (-layout.promise_deg, number))
    if best is None:
        raise ValueError(f"every design with fewer than {fewer_than} satellites covers the region")
    return best, best_verdict


def nearest_miss_of(
    configs: Sequence[SynthesisConfig], orbit_height_m: float, fewer_than: int
) -> tuple[SynthesisConfig, np.void]:
    """Return the nearest miss of several searches of one region, and the search that it belongs to."""
    found, problems = [], []
    for config in configs:
        try:
            candidate, verdict = find_nearest_miss(config, orbit_height_m, fewer_than)
            found.append((verdict.best_elevation_deg, config, candidate))
        except ValueError as problem:  # one of them may have no design that is so small
            problems.append(str(problem))
    if not found:
        raise ValueError("; ".join(problems))
    _, config, candidate = max(found, key=lambda one: one[0])
    return config, candidate
