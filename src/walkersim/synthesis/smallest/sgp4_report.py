"""What `walkersim synthesize numerical --test-with-sgp4` prints of the test with SGP4, below the proof."""

from walkersim.angle_text import full_angle, latitude_text
from walkersim.synthesis.evaluation import margin_text
from walkersim.synthesis.search_log import count_text
from walkersim.synthesis.smallest.search_result import SmallestSearchResult
from walkersim.synthesis.smallest.sgp4_answer import (
    DESIGN,
    DesignFound,
    GridTested,
    Sgp4Answer,
    has_sun_and_moon,
)
from walkersim.synthesis.smallest.sgp4_grid import STEPS_PER_DEGREE
from walkersim.synthesis.sweep_files import SAMPLED_EVIDENCE


def about_sgp4(search: SmallestSearchResult, answer: Sgp4Answer | None) -> str:
    """Return what was found with SGP4, what was tested, and how it compares with the proof."""
    if answer is None:
        why = (
            "the search was stopped before its end"
            if not search.is_finished
            else "no design covers on circles"
        )
        return f"Not tested with SGP4, because {why}."
    south, north = map(latitude_text, answer.latitude_range_deg)
    lines = [f"With SGP4 at {answer.orbit_height_km:g} km, for the region from {south} to {north}:"]
    if answer.design is None:
        lines.append("  Every design that was tested has a gap. These were:")
    else:
        lines += [f"  {line}" for line in _what_was_found(answer)]
        lines.append(
            "Tested, the fewest satellites first, until some passed, and of these the fewest planes:"
        )
    lines += [f"  {_grid_in_numbers(grid)}" for grid in answer.grids]
    lines += [*_what_was_left_out(answer), _what_it_includes(answer.orbit_height_km)]
    if answer.design is not None:
        lines.append(f"The design to simulate or view is in {search.folder / DESIGN}")
    return "\n".join(lines)


def _what_was_found(answer: Sgp4Answer) -> list[str]:
    return [
        f"{_in_numbers(answer.design)}: no gap was found at {answer.num_places:,} places and "
        f"{answer.num_moments:,} random moments, over {answer.num_days:.0f} days from each of "
        f"{answer.num_start_times} start times.",
        "A closer look at one repeat of its pattern found the highest satellite nowhere lower than "
        f"{margin_text(answer.lowest_elevation_deg)} degrees.",
        SAMPLED_EVIDENCE,
        _compared(answer),
        _on_circles(answer),
    ]


def _grid_in_numbers(grid: GridTested) -> str:
    first, last = grid.sizes
    angles = "polar, with the distance between their planes in small steps"
    if grid.kind == "delta":
        lowest, highest = map(full_angle, grid.inclination_range_deg)
        angles = f"inclinations from {lowest} to {highest} degrees in steps of {1 / STEPS_PER_DEGREE:g}"
    sizes = f"{first}" if first == last else f"{first} to {last}"
    return (
        f"Walker {grid.kind.capitalize()}s of {sizes} satellites in up to "
        f"{count_text(grid.most_planes, 'plane')}, {angles}: {count_text(grid.num_designs, 'design')}"
    )


def _what_was_left_out(answer: Sgp4Answer) -> list[str]:
    """Return what a reader might think was tested, a line for each. Nothing else was tested either."""
    lines = []
    if answer.leaves_out_proven:
        lines.append(
            f"The smallest for circles, in {answer.proven_num_planes} planes, was not among them: with so "
            "many planes the grid is too large. Fewer satellites in more planes may pass."
        )
    if answer.nothing_smaller_was_tested:
        lines.append(f"Fewer than {answer.design.num_sats} satellites were not tested, and may pass.")
    for kind in answer.kinds_not_tested:
        lines.append(
            f"Walker {kind.capitalize()}s were not tested: on circles they need over a tenth more satellites "
            "than were found here, or none was found that covers."
        )
    return lines


def _what_it_includes(orbit_height_km: float) -> str:
    sun_and_moon = "with" if has_sun_and_moon(orbit_height_km) else "without"
    return (
        "SGP4 is the usual model of real satellites and not a complete one. Here it has the Earth's J2, J3 "
        f"and J4, no air drag, and is {sun_and_moon} the Sun and the Moon at this height."
    )


def _in_numbers(design: DesignFound) -> str:
    """Return for example "45 satellites, Walker Delta 45/9/5 at 75.375 degrees"."""
    spacing = ""
    if design.plane_spacing_deg is not None and design.num_planes > 1:
        spacing = f", planes {full_angle(design.plane_spacing_deg)} degrees apart"
    return (
        f"{count_text(design.num_sats, 'satellite')}, Walker {design.kind.capitalize()} "
        f"{design.num_sats}/{design.num_planes}/{design.phasing:g} at {full_angle(design.inclination_deg)} "
        f"degrees{spacing}"
    )


def _compared(answer: Sgp4Answer) -> str:
    proven = count_text(answer.proven_num_sats, "satellite")
    smallest = "proven smallest" if answer.is_proven_smallest else "smallest found"
    than = {
        "as many": "That is as many as",
        "more": "That is more than",
        "fewer": "That is fewer than",
    }[answer.compared_with_proof]
    return f"{than} the {smallest} for circles, {proven}."


def _on_circles(answer: Sgp4Answer) -> str:
    found = answer.on_circles
    if found.outcome == "covers":
        margin = margin_text(found.margin_deg)
        return f"On perfect circles, this design is proven to cover, with a margin of {margin} degrees."
    if found.outcome == "undecided":
        return "On perfect circles, it is too close to call whether this design covers."
    return (
        f"On perfect circles, this design has a gap: {abs(found.latitude_deg):.2f} degrees from the equator "
        f"the highest satellite stands at {full_angle(found.best_elevation_deg)} degrees at the worst moment."
    )
