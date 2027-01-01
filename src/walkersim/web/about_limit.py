"""What this website will not do of a search for lack of time, said before it is asked for (D61)."""

from walkersim.config import BestElevationConfig
from walkersim.plotting.plain_words import TERMS
from walkersim.web.limits import CheckedConfiguration
from walkersim.web.settings import ServerSettings


def about_limit(checked: CheckedConfiguration, settings: ServerSettings) -> str:
    """Return the limit of orbital planes that this website sets, and whether the search will probably be
    stopped all the same and what is then shown. Empty if the search will do all that was asked.

    The time is that of the search alone, which the page of a result names too. The pictures of a job come
    after it."""
    minutes, said = f"{settings.search_minutes:g} minutes", []
    if checked.has_plane_limit_of_site:
        said.append(
            f"This is a large search. With every number of {TERMS.orbital_plane}s, it would not finish in "
            f"the {minutes} that a search may take here. So this website will look at up to "
            f"{checked.config.max_num_planes} {TERMS.orbital_plane}s."
        )
    if checked.is_too_long_to_finish:
        what = (  # each orbit height by itself would finish (limits.py)
            f"the answers for the greatest {TERMS.orbit_height}s, which come first."
            if isinstance(checked.config, BestElevationConfig)
            else f"mostly a number of satellites that is enough, but not whether fewer are, or not every "
            f"choice with fewer {TERMS.plane}s."
        )
        search = "It" if said else "This search"
        said.append(
            f"{search} is so large that it will probably not come to its end in {minutes}. You will then see "
            f"what is {TERMS.proven} until then: {what}"
        )
    return " ".join(said)
