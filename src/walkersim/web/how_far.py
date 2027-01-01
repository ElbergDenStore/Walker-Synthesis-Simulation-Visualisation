"""How far a running search is and where it ends at the latest, in the visitor's words.

What is proven on the way is said by search_words.py and elevation_words.py. Here it is only said what was
checked, which the progress file of the search holds.

No remaining time is given. The estimate of search_cost.py can be wrong by a factor of two in either
direction, and the last sizes take longest. Where similar searches have finished on this server, the page says
how long those took.
"""

from walkersim.plotting.plain_words import TERMS, satellites_in_words
from walkersim.synthesis.best_elevation.search_result import BestElevationResult
from walkersim.synthesis.best_elevation.search_result import HeightResult as ElevationsAtHeight
from walkersim.synthesis.smallest.search import LARGEST_SIZE_IN_TRADE
from walkersim.synthesis.smallest.search_result import (
    NONE_SO_FAR,
    SMALLEST_SO_FAR,
    HeightResult,
    SmallestSearchResult,
)
from walkersim.web.search_words import planes


def how_far(search: SmallestSearchResult | BestElevationResult) -> str:
    """Return how far a search is at the orbit height that it is busy with, and at how many it has finished.
    Empty if there is nothing to add to what the page says anyway."""
    num_heights = len(set(search.config.orbit_height_values_km()))
    said = []
    if num_heights > 1:
        said.append(f"{search.num_heights_finished} of {num_heights} {TERMS.orbit_height}s are finished.")
    for height in search.heights:
        if height.is_finished:
            continue
        if isinstance(search, BestElevationResult):
            now = _planes_checked(height, most=search.config.max_num_planes or search.config.num_sats)
        else:
            now = _sizes_checked(height)
        if now:
            said.append(f"At {height.orbit_height_km:g} km: {now}" if num_heights > 1 else now)
    return " ".join(said)


def _sizes_checked(height: HeightResult) -> str:
    """Return how far the search for the fewest satellites is. It goes upwards, one kind of constellation
    after the other, and once the smallest number is known, on to those with fewer orbital planes."""
    checked = height.complete_up_to
    so_far = f"Checked up to {satellites_in_words(checked)}. " if checked > 0 else ""
    if height.answer_is == NONE_SO_FAR:
        return f"{so_far}The answer is the first number that is enough."
    fewest = height.smallest.num_sats
    if height.answer_is == SMALLEST_SO_FAR:
        return f"{so_far}The answer is the first number that is enough, {fewest} at the latest."
    return (
        f"Every smaller number of satellites is checked. For fewer {TERMS.orbital_plane}s it goes on up to "
        f"{LARGEST_SIZE_IN_TRADE * fewest} satellites at the latest."
    )


def _planes_checked(height: ElevationsAtHeight, most: int) -> str:
    """Return how far the search for the highest elevation is. It goes through the numbers of orbital planes
    upwards, `most` being the largest. Empty once that is done."""
    if height.is_answered:
        return ""
    settled = height.planes_settled
    so_far = f"Checked up to {planes(settled)}. " if settled else ""
    return f"{so_far}It goes up to {planes(most)}."
