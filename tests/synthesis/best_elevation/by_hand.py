"""Results of the search for the best elevation, built by hand in a line or two, for the tests of what is
proven:

    kind("delta", (10.0, 2), (20.0, 4), limits={2: 10.01, 4: 20.01})

is a finished search of Walker Deltas whose best with 2 planes keeps 10 degrees and with 4 planes 20, and
which has proven that none reaches 0.01 degrees more. With fewer planes than the first of these limits, none
stays above the horizon."""

from dataclasses import replace
from pathlib import Path

from walkersim.config import BestElevationConfig
from walkersim.synthesis.best_elevation.search import (
    ElevationAnswer,
    HIGHEST_deg,
    PlaneLimit,
    RatedDesign,
)
from walkersim.synthesis.best_elevation.search_result import (
    BestElevationResult,
    HeightResult,
    HORIZON_deg,
    KindResult,
)
from walkersim.synthesis.smallest.found_design import FoundDesign

QUESTION = BestElevationConfig(
    kind="both", orbit_heights_km=(1000.0,), latitude_range_deg=(50.0, 60.0), num_sats=60
)


def rated(elevation_deg: float, num_planes: int, name: str = "delta", num_sats: int = 60) -> RatedDesign:
    """Return a design with the elevation that it guarantees."""
    numbers = (1000.0, name, num_sats, num_planes, num_sats // num_planes)
    if name == "delta":
        return RatedDesign(elevation_deg, FoundDesign(*numbers, 0, 80.0, None, 0.001))
    return RatedDesign(elevation_deg, FoundDesign(*numbers, num_planes / 2, 90.0, 20.0, 0.001))


def kind(
    name: str,
    *designs: tuple[float, int],
    limits: dict[int, float] | None = None,
    settled: int | None = None,
    num_sats: int = 60,
) -> KindResult:
    """Return what is known of one kind. Designs are elevations with numbers of planes. Without `limits`, each
    design is a step below the next one that nothing reaches. Up to `settled` planes everything is settled;
    without it, everything is."""
    if limits is None:
        limits = {planes: round(elevation_deg + 0.01, 2) for elevation_deg, planes in designs}
    answer = ElevationAnswer(
        tuple(rated(*design, name, num_sats) for design in designs),
        tuple(PlaneLimit(planes, limit) for planes, limit in ({0: HORIZON_deg} | limits).items()),
        settled,
    )
    return KindResult(name, answer, fewest_at_horizon=9, search_time_s=1.0)


def height(
    *kinds: KindResult, uses_all: RatedDesign | None = None, none_with_all_deg: float = HIGHEST_deg
) -> HeightResult:
    """Return the result of an orbit height; the height is finished if all kinds are."""
    is_finished = all(one.is_finished for one in kinds)
    return HeightResult(1000.0, kinds, uses_all, none_with_all_deg, 0.0, {}, is_finished)


def search(*heights: HeightResult, **settings: object) -> BestElevationResult:
    """Return a search of these heights, with other `settings` of its configuration."""
    return BestElevationResult(Path(), replace(QUESTION, **settings), heights)
