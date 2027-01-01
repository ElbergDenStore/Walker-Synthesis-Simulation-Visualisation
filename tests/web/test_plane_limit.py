"""The limit of orbital planes: this website sets one only where it has to, and offers more where it can."""

from dataclasses import replace

from walkersim.config import SmallestSearchConfig
from walkersim.web.form import configuration_from, read_answers
from walkersim.web.plane_limit import LIMIT_OF_SITE, with_limit_if_needed, with_more_planes
from walkersim.web.search_cost import expected_seconds
from walkersim.web.settings import SHARE_FOR_SEARCH, SHARE_THAT_IS_SURE, ServerSettings

LARGE = {"places": "The whole Earth", "view": "blocked", "height": "low"}


def search(**fields: str) -> SmallestSearchConfig:
    return configuration_from(read_answers(LARGE | fields))


def server_for(seconds: float) -> ServerSettings:
    """Return the settings of a server on which a search of so many expected seconds just finishes."""
    return ServerSettings(max_minutes=seconds / 60 / (SHARE_FOR_SEARCH * SHARE_THAT_IS_SURE))


def test_no_limit_is_set_where_none_is_needed() -> None:
    small = search(places="Greenland")
    assert with_limit_if_needed(small, ServerSettings()) == small


def test_a_search_that_would_not_finish_gets_the_limit_of_the_site() -> None:
    assert with_limit_if_needed(search(), server_for(1)).max_num_planes == LIMIT_OF_SITE
    enough = server_for(expected_seconds(search()) + 1)
    assert with_limit_if_needed(search(), enough).max_num_planes is None


def test_the_limit_of_a_visitor_is_not_changed() -> None:
    own = search(planes="own", most_planes="40")
    for server in (ServerSettings(), server_for(1)):
        assert with_limit_if_needed(own, server) == own


def test_more_planes_are_offered_as_far_as_the_search_will_finish() -> None:
    limited = search(planes="six")
    assert with_more_planes(limited, server_for(1e9)).max_num_planes is None
    enough_for_40 = server_for(expected_seconds(replace(limited, max_num_planes=40)) + 1)
    assert with_more_planes(limited, enough_for_40).max_num_planes == 40
    assert with_more_planes(limited, server_for(expected_seconds(limited))) is None
    assert with_more_planes(search(), server_for(1e9)) is None  # it has no limit


def test_walker_stars_get_no_limit_because_it_would_not_make_them_quicker() -> None:
    """The page said that it looks at up to 25 planes only, and that the search will not finish all the
    same."""
    stars = search(arrangement="star")
    assert expected_seconds(replace(stars, max_num_planes=LIMIT_OF_SITE)) == expected_seconds(stars)
    assert with_limit_if_needed(stars, server_for(1)) == stars
