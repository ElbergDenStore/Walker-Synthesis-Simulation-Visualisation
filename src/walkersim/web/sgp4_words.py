"""What the test with SGP4 has found, in words, beside what is proven for perfect circles.

What compares how is decided in `synthesis/smallest/sgp4_answer.py`. Nothing here calls an answer with SGP4
proven: a test looked at many places and moments and found no gap. The word is for circles only.
"""

import math

from walkersim.angle_text import full_angle
from walkersim.config import SmallestSearchConfig
from walkersim.plotting.plain_words import ARRANGEMENTS, TERMS, satellites_in_words
from walkersim.synthesis.smallest.sgp4_answer import GridTested, Sgp4Answer, has_sun_and_moon
from walkersim.synthesis.smallest.sgp4_grid import PLANES_IN_ANY_CASE, STEPS_PER_DEGREE
from walkersim.web.latitude_bands import Side
from walkersim.web.real_orbits import spare_in_words
from walkersim.web.search_words import planes
from walkersim.web.wording import band_in_words, not_quite

DO_NOT_RELY = "Do not rely on so few without looking closer."


def headline(answer: Sgp4Answer) -> str:
    """Return both answers in one line, and of each whether it is tested or proven: "126 satellites tested
    with SGP4, 118 proven on perfect circles"."""
    proven = satellites_in_words(answer.proven_num_sats)
    if answer.design is None:
        return f"{proven} {TERMS.proven} on perfect circles, no answer with {TERMS.sgp4}"
    if answer.compared_with_proof == "as many":
        return f"{proven}, {TERMS.proven} on perfect circles and tested with {TERMS.sgp4}"
    found = satellites_in_words(answer.design.num_sats)
    return f"{found} tested with {TERMS.sgp4}, {answer.proven_num_sats} {TERMS.proven} on perfect circles"


def what_was_found(answer: Sgp4Answer) -> str:
    """Return what the test of the design has looked at, and that it is evidence and not proof. For an answer
    with a design."""
    where = band_in_words(answer.latitude_range_deg)
    lowest = full_angle(math.floor(answer.lowest_elevation_deg * 100) / 100)
    return (
        f"No {TERMS.coverage_gap} was found {where}, at {answer.num_places:,} places and "
        f"{answer.num_moments:,} random moments, over {answer.num_days:.0f} days from each of "
        f"{answer.num_start_times} starting times. After a few minutes, the satellites form the same "
        "pattern again. The test also went through one whole repeat of it in small steps, then closer and "
        "closer to the places and moments at which the satellites stand lowest, and nowhere found the "
        f"highest one below {lowest}°. That there is no {TERMS.coverage_gap} is not {TERMS.proven}. It is "
        "evidence: a small one can lie between what was looked at."
    )


def what_it_includes(orbit_height_km: float) -> str:
    """Return what SGP4 adds to a circle at an orbit height, and what it leaves out."""
    adds = (
        f"{TERMS.sgp4} adds the flattening of the Earth and its difference between north and south to the "
        "circle"
    )
    if has_sun_and_moon(orbit_height_km):
        return f"{adds}, and at this height the pull of the Sun and the Moon. It has no air drag here."
    return f"{adds}. It has no air drag here, and no Sun or Moon."


def nothing_found(answer: Sgp4Answer) -> str:
    """Return the same if no design of the grid passed."""
    where = band_in_words(answer.latitude_range_deg)
    return (
        f"Every {TERMS.constellation} that was tested has a {TERMS.coverage_gap} {where}. More satellites "
        "may be enough, but more were not tested."
    )


def compared_with_circles(answer: Sgp4Answer) -> list[str]:
    """Return how the number compares with the one that is proven for circles, and what that can mean."""
    circles = f"perfect circles, {satellites_in_words(answer.proven_num_sats)}"
    smallest = (
        "the smallest number that is enough" if answer.is_proven_smallest else "the smallest number found"
    )
    if answer.compared_with_proof == "as many":
        return [f"That is as many as {smallest} on {circles}."]
    if answer.compared_with_proof == "more":
        return [f"That is {_difference(answer)} more than {smallest} on {circles}. {_why_more(answer)}"]
    return [f"That is {_difference(answer)} fewer than {smallest} on {circles}. {_why_fewer(answer)}"]


def _why_more(answer: Sgp4Answer) -> str:
    if answer.is_over_the_south:
        return (
            f"This is not because of the {TERMS.orbit}s, which are mostly higher than the circles there. The "
            f"test went through the {TERMS.constellation}s in steps, and one between two steps, or further "
            "away, may do with fewer."
        )
    return (
        f"{TERMS.real_orbit.capitalize()}s rise and fall. Where the satellites fly lower than the circles, "
        f"each {TERMS.footprint} is smaller, and a {TERMS.constellation} with little to spare then "
        "leaves gaps."
    )


def _why_fewer(answer: Sgp4Answer) -> str:
    """Return what fewer satellites than on circles can mean."""
    if not answer.is_proven_smallest and answer.on_circles.outcome == "covers":
        return (
            "For circles it was not settled whether fewer are enough, and for these satellites it is now "
            f"{TERMS.proven} that they are."
        )
    unseen = f"a small {TERMS.coverage_gap} that the test has not met"
    if answer.is_over_the_south:
        return (
            "This does not contradict the answer for circles, which is about other orbits. It can mean two "
            "things. Over the south of the Earth, the satellites mostly fly higher than the circles, so "
            f"fewer can be enough there. Or there is {unseen}. {DO_NOT_RELY}"
        )
    return (
        "This does not contradict the answer for circles, which is about other orbits. But over the north of "
        f"the Earth, the satellites fly lower than the circles, so there may well be {unseen}. {DO_NOT_RELY}"
    )


def _difference(answer: Sgp4Answer) -> int:
    return abs(answer.design.num_sats - answer.proven_num_sats)


def same_on_circles(answer: Sgp4Answer, config: SmallestSearchConfig) -> str:
    """Return what is proven of the design if it flies on perfect circles. For an answer with a design."""
    found = answer.on_circles
    these = f"If these {satellites_in_words(answer.design.num_sats)} flew on perfect circles"
    if found.outcome == "covers":
        return (
            f"{these}, they would be {TERMS.proven} to be enough, with {spare_in_words(found.margin_deg)} "
            f"to spare at the edge of each {TERMS.footprint}."
        )
    if found.outcome == "undecided":
        return f"{these}, it would be too close to call whether they are enough."
    worst = not_quite(found.best_elevation_deg, config.min_elevation_deg)
    return (
        f"{these}, they would leave a {TERMS.coverage_gap}: "
        f"{full_angle(round(abs(found.latitude_deg), 1))}° from the equator, the highest satellite then "
        f"stands {worst} at the worst moment."
    )


def what_was_tested(answer: Sgp4Answer) -> list[str]:
    """Return the constellations that were tested, a sentence for each kind, and those that were not."""
    said = [_grid_in_words(grid) for grid in answer.grids]
    for kind in answer.kinds_not_tested:
        said.append(
            f"No {ARRANGEMENTS[kind]}, because on perfect circles they take over a tenth more satellites "
            "than were found here, or none was found that is enough."
        )
    if len(answer.grids) > 1 and answer.grids[-1].sizes[1] < answer.grids[0].sizes[1]:
        said.append(f"{ARRANGEMENTS[answer.grids[-1].kind]}s came second, and only with fewer satellites.")
    if answer.nothing_smaller_was_tested:
        said.append(f"Fewer than {answer.design.num_sats} satellites were not tested, and may pass.")
    return [
        *said,
        "The fewest satellites came first, and of each number the fewest "
        f"{TERMS.orbital_plane}s. The test stopped at the first that passed. These {TERMS.constellation}s "
        f"lie around those that are {TERMS.proven} for circles. Anything else was not tested, also what lies "
        "between two steps.",
    ]


def _grid_in_words(grid: GridTested) -> str:
    first, last = grid.sizes
    sizes = f"{first}" if first == last else f"{first} to {last}"
    angles = f"with the distance between the {TERMS.plane}s in small steps"
    if grid.kind == "delta":
        lowest, highest = map(full_angle, grid.inclination_range_deg)
        angles = (
            f"every {TERMS.phasing}, {TERMS.inclination}s from {lowest}° to {highest}° in steps of "
            f"{1 / STEPS_PER_DEGREE:g}°"
        )
    return (
        f"{ARRANGEMENTS[grid.kind]}s with {sizes} satellites in up to {planes(grid.most_planes)}, {angles}: "
        f"{grid.num_designs:,} in all."
    )


def proven_one_left_out(answer: Sgp4Answer) -> str:
    """Return that the smallest constellation for circles was not among those tested, if it has too many
    orbital planes. Empty if it was."""
    if not answer.leaves_out_proven:
        return ""
    return (
        f"With more than {planes(PLANES_IN_ANY_CASE)} the test would take too long here. So the smallest "
        f"one for circles, in {planes(answer.proven_num_planes)}, was not tested, and with so many "
        f"{TERMS.plane}s fewer satellites may pass."
    )


def about_other_heights(answer: Sgp4Answer, config: SmallestSearchConfig) -> str:
    """Return that the other orbit heights of a search were not tested. Empty if there are none."""
    if len(set(config.orbit_height_values_km())) == 1:
        return ""
    return (
        f"Only {answer.orbit_height_km:g} km was tested, the {TERMS.orbit_height} that takes the fewest "
        f"satellites on perfect circles. With {TERMS.sgp4}, another one may take fewer."
    )


def about_the_south(answer: Sgp4Answer, side: Side) -> str:
    """Return what the test in the north says of places south of the equator, if there are any on both
    sides."""
    if side != "both" or answer.latitude_range_deg[0] < 0:
        return ""
    return (
        f"This was tested north of the equator only. With {TERMS.sgp4}, satellites fly higher over the "
        f"{TERMS.mirror_band} in the south than over the north, so it should be the easier one of the two."
    )
