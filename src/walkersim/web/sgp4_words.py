"""What the test with SGP4 has found, in words, beside what is proven for perfect circles.

What compares how is decided in `synthesis/smallest/sgp4_answer.py`. Nothing here calls an answer with SGP4
proven: a test looked at many places and moments and found no gap. The word is for circles only.
"""

from walkersim.angle_text import full_angle
from walkersim.config import SmallestSearchConfig
from walkersim.plotting.plain_words import ARRANGEMENTS, TERMS, satellites_in_words
from walkersim.synthesis.smallest.sgp4_answer import GridTested, Sgp4Answer, has_sun_and_moon
from walkersim.synthesis.smallest.sgp4_grid import PLANES_IN_ANY_CASE
from walkersim.web.latitude_bands import Side
from walkersim.web.real_orbits import spare_in_words
from walkersim.web.search_words import planes
from walkersim.web.wording import band_in_words, not_quite


def headline(answer: Sgp4Answer) -> str:
    """Return both answers in one line, for example "126 satellites with SGP4, 118 on perfect circles"."""
    proven = satellites_in_words(answer.proven_num_sats)
    if answer.design is None:
        return f"{proven} on perfect circles, no answer with {TERMS.sgp4}"
    if answer.compared_with_proof == "as many":
        return f"{proven}, on perfect circles and with {TERMS.sgp4}"
    found = satellites_in_words(answer.design.num_sats)
    return f"{found} with {TERMS.sgp4}, {answer.proven_num_sats} on perfect circles"


def what_was_found(answer: Sgp4Answer) -> str:
    """Return what the test of the design has looked at, and that it is evidence and not proof. For an answer
    with a design."""
    where = band_in_words(answer.latitude_range_deg)
    return (
        f"No {TERMS.coverage_gap} was found {where}, at {answer.num_places:,} places and "
        f"{answer.num_moments:,} moments, over {answer.num_days:.0f} days from each of "
        f"{answer.num_start_times} starting times. That there is none is not {TERMS.proven}. It is "
        f"evidence: a small {TERMS.coverage_gap} can lie between these places and moments."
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
        why = (
            f"{TERMS.real_orbit.capitalize()}s rise and fall. Where the satellites fly lower than the "
            f"circles, each {TERMS.footprint} is smaller, and a {TERMS.constellation} with little to spare "
            "then leaves gaps."
        )
        return [f"That is {_difference(answer)} more than {smallest} on {circles}. {why}"]
    return [
        f"That is {_difference(answer)} fewer than {smallest} on {circles}. This does not contradict the "
        "answer for circles, which is about other orbits. It can mean two things. In the south of the "
        "Earth, the satellites fly higher than the circles, so fewer can be enough there. Or there is a "
        f"small {TERMS.coverage_gap} that the test has not met. Do not rely on so few without looking "
        "closer."
    ]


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
    return [
        *(_grid_in_words(grid) for grid in answer.grids),
        "The fewest satellites came first, and the test stopped at the first number that passed. Around "
        f"the {TERMS.constellation}s that are {TERMS.proven} for circles, this goes further than "
        f"{TERMS.sgp4} can move the answer. Anything else was not tested.",
    ]


def _grid_in_words(grid: GridTested) -> str:
    first, last = grid.sizes
    sizes = f"{first}" if first == last else f"{first} to {last}"
    angles = f"any distance between the {TERMS.plane}s, in small steps"
    if grid.kind == "delta":
        lowest, highest = map(full_angle, grid.inclination_range_deg)
        angles = f"every {TERMS.phasing}, {TERMS.inclination}s from {lowest}° to {highest}° in small steps"
    return (
        f"{ARRANGEMENTS[grid.kind]}s with {sizes} satellites in up to {planes(grid.most_planes)}, {angles}: "
        f"{grid.num_designs:,} in all."
    )


def proven_one_left_out(answer: Sgp4Answer, proven_num_planes: int, proven_kind: str) -> str:
    """Return that the smallest constellation for circles was not among those tested, if it has too many
    orbital planes. Empty if it was."""
    most = max((grid.most_planes for grid in answer.grids if grid.kind == proven_kind), default=0)
    if proven_num_planes <= most:
        return ""
    return (
        f"With more than {planes(PLANES_IN_ANY_CASE)} the test would take too long here. So the smallest "
        f"one for circles, in {planes(proven_num_planes)}, was not tested, and with so many {TERMS.plane}s "
        "fewer satellites may pass."
    )


def about_the_south(answer: Sgp4Answer, side: Side) -> str:
    """Return what the test in the north says of places south of the equator, if there are any on both
    sides."""
    if side != "both" or answer.latitude_range_deg[0] < 0:
        return ""
    return (
        f"This was tested north of the equator. With {TERMS.sgp4}, satellites fly higher over the "
        f"{TERMS.mirror_band} in the south than over the north, so it is the easier one of the two."
    )
