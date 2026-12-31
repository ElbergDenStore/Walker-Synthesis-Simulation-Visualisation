"""The limit of orbital planes: every choice on the first page can be searched again with a larger one."""

import dataclasses
from types import SimpleNamespace

import pytest

from walkersim.web.choices import HEIGHT_CHOICES, VIEW_CHOICES
from walkersim.web.configuration_text import as_text, configuration_of
from walkersim.web.form import Answers, configurations_of, read_answers
from walkersim.web.job_types import JobRequest
from walkersim.web.plane_limit import FIRST_LIMIT, is_every_smaller_size_tried, with_more_planes
from walkersim.web.settings import ServerSettings, load_settings


def request_of(**fields: str) -> JobRequest:
    first, second = configurations_of(read_answers(fields))
    return JobRequest("search", as_text(first), second_configuration=as_text(second), places=("Norway",))


@pytest.mark.parametrize("settings", [ServerSettings(), load_settings(is_public=True)])
def test_every_choice_can_be_searched_again_with_more_planes(settings: ServerSettings) -> None:
    for view in VIEW_CHOICES:
        for height in HEIGHT_CHOICES:
            request = request_of(places="The whole Earth", view=view.key, height=height.key)
            wider = with_more_planes(request, settings)
            assert wider is not None, (view.key, height.key)
            assert [configuration_of(text).num_planes_range for text in wider.configurations] == [
                (1, 40),
                (2, 40),
            ]
            assert (
                dataclasses.replace(
                    wider,
                    configuration=request.configuration,
                    second_configuration=request.second_configuration,
                    work=request.work,
                )
                == request
            )


def test_a_smaller_limit_goes_to_that_of_the_first_page() -> None:
    wider = with_more_planes(request_of(most_rings="7"), ServerSettings())
    assert configuration_of(wider.configuration) == configurations_of(Answers())[0]
    assert configuration_of(wider.configuration).num_planes_range[1] == FIRST_LIMIT


def test_what_the_server_does_not_take_is_not_offered() -> None:
    assert with_more_planes(request_of(most_rings="60"), ServerSettings()) is None
    assert with_more_planes(request_of(), ServerSettings(max_satellites=1500)) is None


def test_more_planes_cannot_help_when_each_already_holds_one_satellite_or_none() -> None:
    configs = configurations_of(Answers())
    assert is_every_smaller_size_tried(SimpleNamespace(num_sats=26), configs)
    assert not is_every_smaller_size_tried(SimpleNamespace(num_sats=27), configs)
