"""The limit of orbital planes: this website sets one only where it has to, and offers more where it can."""

from dataclasses import replace

import pytest

from walkersim.config import SmallestSearchConfig
from walkersim.web.form import configuration_from, read_answers
from walkersim.web.plane_limit import LIMITS_OF_SITE, WIDER, with_affordable_planes, with_more_planes
from walkersim.web.search_cost import expected_seconds
from walkersim.web.settings import ServerSettings

LARGE = {"places": "The whole Earth", "view": "blocked", "height": "low"}


def search(**fields: str) -> SmallestSearchConfig:
    return configuration_from(read_answers(LARGE | fields))


def server_for(seconds: float) -> ServerSettings:
    return ServerSettings(max_expected_minutes=seconds / 60)


def test_no_limit_is_set_where_none_is_needed() -> None:
    small = search(places="Greenland")
    assert with_affordable_planes(small, ServerSettings()) == small


def test_the_site_allows_as_many_planes_as_it_has_the_time_for() -> None:
    for limit in LIMITS_OF_SITE:
        enough_for_it = server_for(expected_seconds(replace(search(), max_num_planes=limit)) + 1)
        assert with_affordable_planes(search(), enough_for_it).max_num_planes == limit
    assert with_affordable_planes(search(), server_for(1)) is None


def test_the_limit_of_a_visitor_is_not_changed() -> None:
    own = search(planes="own", most_planes="40")
    assert with_affordable_planes(own, ServerSettings()) == own
    assert with_affordable_planes(own, server_for(expected_seconds(own) - 1)) is None


def test_more_planes_are_offered_as_far_as_the_server_takes_them() -> None:
    limited = search(planes="six")
    assert with_more_planes(limited, server_for(1e9)).max_num_planes is None
    enough_for_40 = server_for(expected_seconds(replace(limited, max_num_planes=40)) + 1)
    assert with_more_planes(limited, enough_for_40).max_num_planes == 40
    assert with_more_planes(limited, server_for(expected_seconds(limited))) is None
    assert with_more_planes(search(), server_for(1e9)) is None  # it has no limit


@pytest.mark.parametrize("limits", [LIMITS_OF_SITE, WIDER[1:]])
def test_the_largest_limit_is_tried_first(limits: tuple[int, ...]) -> None:
    assert list(limits) == sorted(limits, reverse=True)
