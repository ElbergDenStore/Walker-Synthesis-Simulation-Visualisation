"""What this website will not do of a search for lack of time, said before it is asked for (D61)."""

from walkersim.config import BestElevationConfig
from walkersim.plotting.plain_words import TERMS
from walkersim.web.limits import CheckedConfiguration
from walkersim.web.settings import ServerSettings


def about_limit(checked: CheckedConfiguration, settings: ServerSettings) -> str:
    """Return what this website will do of a search for lack of time: look at a limited number of orbital
    planes, or stop it and show what is proven until then. Empty if the search will do all that was asked.

    The time is that of the search alone, which the page of a job and that of its result name too. The
    pictures come after it."""
    if not checked.has_plane_limit_of_site and not checked.is_too_long_to_finish:
        return ""
    minutes = f"{settings.search_minutes:g} minutes"
    planes = f"up to {checked.config.max_num_planes} {TERMS.orbital_plane}s"
    if not checked.is_too_long_to_finish:
        return (
            f"This is a large search. So that it finishes in the {minutes} that a search may take here, this "
            f"website will look at {planes} only."
        )
    although = (
        f", although this website will look at {planes} only" if checked.has_plane_limit_of_site else ""
    )
    shown = (  # each orbit height by itself would finish (limits.py)
        f"the answers for the greatest {TERMS.orbit_height}s, which come first."
        if isinstance(checked.config, BestElevationConfig)
        else f"mostly a number of satellites that is enough, but not whether fewer are, or not every choice "
        f"with fewer {TERMS.plane}s."
    )
    return (
        f"This search is so large that it will probably be stopped after {minutes}{although}. You will then "
        f"see what is {TERMS.proven} until then: {shown}"
    )
