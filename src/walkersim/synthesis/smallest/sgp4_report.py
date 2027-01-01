"""What `walkersim synthesize numerical --test-with-sgp4` prints of the test with SGP4, below the proof."""

from walkersim.angle_text import full_angle, latitude_text
from walkersim.synthesis.evaluation import margin_text
from walkersim.synthesis.search_log import count_text
from walkersim.synthesis.smallest.search_result import SmallestSearchResult
from walkersim.synthesis.smallest.sgp4_answer import DESIGN, DesignFound, Sgp4Answer, has_sun_and_moon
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
    tested = [
        f"  Walker {grid.kind.capitalize()}s of {grid.sizes[0]} to {grid.sizes[1]} satellites in up to "
        f"{count_text(grid.most_planes, 'plane')}: {count_text(grid.num_designs, 'design')}"
        for grid in answer.grids
    ]
    heading = f"With SGP4 at {answer.orbit_height_km:g} km, for the region from {south} to {north}:"
    if answer.design is None:
        none = "Every design that was tested has a gap. These were:"
        return "\n".join([heading, f"  {none}", *tested])
    covered = (
        f"no gap was found at {answer.num_places:,} places and {answer.num_moments:,} moments, over "
        f"{answer.num_days:.0f} days from each of {answer.num_start_times} start times."
    )
    return "\n".join(
        [
            heading,
            f"  {_in_numbers(answer.design)}: {covered}",
            f"  {SAMPLED_EVIDENCE}",
            f"  {_compared(answer)}",
            f"  {_on_circles(answer)}",
            "Tested, the fewest satellites first, until one passed:",
            *tested,
            _what_it_includes(answer.orbit_height_km),
            f"The design to simulate or view is in {search.folder / DESIGN}",
        ]
    )


def _what_it_includes(orbit_height_km: float) -> str:
    sun_and_moon = "with" if has_sun_and_moon(orbit_height_km) else "without"
    return (
        "SGP4 is the usual model of real satellites and not a complete one. Here it has the Earth's J2, J3 "
        f"and J4, no air drag, and is {sun_and_moon} the Sun and the Moon at this height."
    )


def _in_numbers(design: DesignFound) -> str:
    """Return for example "45 satellites, Walker Delta 45/9/5 at 75.375 degrees"."""
    spacing = ""
    if design.plane_spacing_deg is not None:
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
        "On perfect circles, this design has a gap: at latitude "
        f"{found.latitude_deg:.2f} no satellite stands higher than {found.best_elevation_deg:.4f} degrees at "
        "the worst moment."
    )
