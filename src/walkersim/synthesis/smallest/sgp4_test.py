"""The test with SGP4 that can follow a search for the smallest constellation (decision D64).

    search = find_smallest(replace(load_preset("greenland"), test_with_sgp4=True), "runs/greenland")
    answer = read_sgp4_answer(search.folder)
    answer.design, answer.compared_with_proof
    answer.on_circles        # what the exact check says of the same design on perfect circles

It writes into the folder of the search:

    sgp4/delta/, sgp4/star/    one grid search for each kind, as `walkersim synthesize grid` makes it
    sgp4/answer.json           the answer, and how it compares with the proof
    sgp4/design.toml           the design found, for `walkersim simulate` and `walkersim view`, with SGP4

**What the test covers.** The design that is reported was looked at from 2146 places, each on a latitude of
its own, at 2147 moments over 16 days, from each of 20 start times within two days: 92 million looks without a
gap. A design in which one look in 20 million meets a gap, as in those with a shallow one, passes that with a
probability of 1 percent.

**Why 16 days are long enough.** Without air drag, SGP4 turns all planes of one height and inclination about
the Earth's axis at one rate, and moves all satellites along them at another. A satellite's height depends
only on where on its orbit it is, today and after 120 days (measured, to 10 m). So within one orbit, when
each satellite has moved on to where another one was, they form the same pattern again, only turned about the
Earth's axis. The places go all around the Earth, so they meet the pattern however it is turned, and nobody
has to wait the months that the planes take to drift once around. More time would only add moments in between,
of which these are 43 thousand. What the test can miss is therefore not late but small. (From 5900 km up, SGP4
also has the pull of the Moon and the Sun, which shifts the planes over months. There the result holds for its
days.)

**What SGP4 has and what not.** It is the usual model of real satellites and not a complete one. Of the
Earth's field it has J2, J3 and J4, with the WGS 72 constants. It has nothing finer, no pressure of
sunlight, and below 5900 km no Sun, no Moon and nothing that depends on longitude. Drag is a part of it but
set to 0 here (`sgp4_records.cpp`), and no satellite corrects its orbit or fails. With a mean eccentricity
of 0, J3 does not build up over weeks as on a circle that is left alone, which swings twice as far: every
orbit is frozen from the start.
"""

from dataclasses import replace
from pathlib import Path

from walkersim.config.synthesis import SynthesisConfig
from walkersim.config.toml_files import save_config
from walkersim.exact_coverage.exact_check import check_exactly
from walkersim.synthesis.candidates import design_of
from walkersim.synthesis.evaluation import UNDECIDED
from walkersim.synthesis.exact_evaluation import MARGIN_TOLERANCE_deg, rejection_of
from walkersim.synthesis.sides import Side
from walkersim.synthesis.smallest.found_design import as_found
from walkersim.synthesis.smallest.layouts import FreeStar
from walkersim.synthesis.smallest.result_files import simulation_of, zone_of
from walkersim.synthesis.smallest.search_result import THE_SMALLEST, SmallestSearchResult
from walkersim.synthesis.smallest.sgp4_answer import (
    DESIGN,
    FOLDER,
    DesignFound,
    GridTested,
    OnCircles,
    Sgp4Answer,
    write_sgp4_answer,
)
from walkersim.synthesis.smallest.sgp4_grid import grid_around, kinds_in_order, region_to_test_deg
from walkersim.synthesis.sweep import OtherSearchError, sweep
from walkersim.synthesis.sweep_files import AltitudeResult, write_atomically


def answer_with_sgp4(
    search: SmallestSearchResult, *, num_threads: int | None = None, side: Side | None = None
) -> Sgp4Answer | None:
    """Search the grids around the designs of a finished search, write the files above and return the answer.

    None if the search has found no design to begin with. `side` is that of `find_smallest`.
    """
    if search.smallest is None:
        return None
    found: DesignFound | None = None
    tested = []
    for kind in kinds_in_order(search):
        grid = grid_around(search, kind, fewer_than=found and found.num_sats, side=side)
        if grid is None:
            continue
        altitude = _searched(grid, search.folder / FOLDER / kind, num_threads)
        found = _design_found(grid, altitude) or found
        tested.append((grid, altitude))

    grid, _ = tested[0]  # all have the same places and moments
    thorough = grid.stages()[-1]
    answer = Sgp4Answer(
        orbit_height_km=search.smallest.orbit_height_km,
        latitude_range_deg=region_to_test_deg(search.config.latitude_range_deg, side),
        proven_num_sats=search.smallest.num_sats,
        is_proven_smallest=search.answer_is == THE_SMALLEST,
        grids=tuple(_what_was_tested(*one) for one in tested),
        num_places=thorough.num_ues,
        num_start_times=grid.num_confirming_start_times,
        num_moments=grid.num_confirming_start_times * (round(thorough.duration_s / grid.sample_time_s) + 1),
        num_days=thorough.duration_s / 86_400,
        design=found,
        on_circles=found and on_circles(found, search),
    )
    if found is not None:
        # Places all over the region are followed for a day, as for the designs of the search itself.
        simulation = simulation_of(search.config, as_found(found.design(), 0.0), side)
        simulation = replace(simulation, propagator="sgp4")
        write_atomically(search.folder / DESIGN, lambda path: save_config(simulation, path))
    write_sgp4_answer(search.folder, answer)
    return answer


def _searched(grid: SynthesisConfig, folder: Path, num_threads: int | None) -> AltitudeResult:
    """Return the grid search at its one orbit height, from its folder if it was finished before."""
    try:
        search = sweep(grid, folder, num_threads=num_threads, store_candidates=False)
    except OtherSearchError:  # the search for circles has other designs by now
        search = sweep(grid, folder, num_threads=num_threads, store_candidates=False, resume=False)
    return search.altitudes[0]


def _what_was_tested(grid: SynthesisConfig, altitude: AltitudeResult) -> GridTested:
    sizes = [size.num_sats for size in altitude.sizes]
    return GridTested(
        kind=grid.kind,
        sizes=(grid.min_num_sats, sizes[-1] if altitude.passing else grid.max_num_sats),
        most_planes=grid.num_planes_range[1],
        inclination_range_deg=(grid.inclination_deg.first, grid.inclination_deg.last),
        num_designs=altitude.stages[0].num_entered,
    )


def _design_found(grid: SynthesisConfig, altitude: AltitudeResult) -> DesignFound | None:
    if altitude.selected is None:
        return None
    design = design_of(grid, altitude.orbit_height_km * 1e3, vars(altitude.selected))
    return DesignFound(
        kind=design.kind,
        num_planes=design.num_planes,
        sats_per_plane=design.sats_per_plane,
        phasing=design.phasing,
        inclination_deg=design.inclination_deg,
        plane_spacing_deg=design.plane_spacing_deg if isinstance(design, FreeStar) else None,
        orbit_height_km=altitude.orbit_height_km,
    )


def on_circles(found: DesignFound, search: SmallestSearchResult) -> OnCircles:
    """Decide exactly whether a design covers the band of the search on perfect circles."""
    zone, design = zone_of(search.config), found.design()
    verdict = check_exactly(design, zone, MARGIN_TOLERANCE_deg)
    outcome = "covers"
    if not verdict.is_covered:
        outcome = "undecided" if rejection_of(zone, design, verdict).stage == UNDECIDED else "has a gap"
    return OnCircles(
        outcome=outcome,
        margin_deg=verdict.margin_lower_bound_deg if verdict.is_covered else verdict.lowest_margin_deg,
        latitude_deg=verdict.latitude_deg,
        best_elevation_deg=verdict.best_elevation_deg,
    )
