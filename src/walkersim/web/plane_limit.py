"""The largest number of orbital planes that a search may use: when it matters, and one click that raises it.

A search tries every number of orbital planes up to a limit. If it finds nothing, or if its answer has as
many planes as it was allowed to use, the limit may be the reason. A visitor is always told so,
beside the result, and offered the same search with more planes.
"""

from collections.abc import Sequence
from dataclasses import replace

from walkersim.config import SynthesisConfig
from walkersim.plotting.stated_search import StatedDesign
from walkersim.web.configuration_text import as_text, configuration_of
from walkersim.web.job_types import JobRequest
from walkersim.web.limits import Refusal, check_configuration
from walkersim.web.settings import ServerSettings

FIRST_LIMIT = 25
"""On the first page. With it every choice there has an answer; docs/server.md has the measurements."""
STEPS = (FIRST_LIMIT, 40, 60)
"""One click goes from any limit to the next of these, if the server takes such a search."""


def with_more_planes(request: JobRequest, settings: ServerSettings) -> JobRequest | None:
    """Return the same search with the next larger limit, or None if this server does not take it."""
    if request.kind != "search":
        return None
    configs = [configuration_of(text) for text in request.configurations]
    larger = [step for step in STEPS if step > configs[0].num_planes_range[1]]
    if not larger:
        return None
    try:
        first, *others = [
            check_configuration(as_text(_with_most_planes(config, larger[0])), settings) for config in configs
        ]
    except Refusal:
        return None
    return replace(
        request,
        configuration=first.text,
        second_configuration=others[0].text if others else None,
        work=sum(checked.work for checked in (first, *others)),
    )


def _with_most_planes(config: SynthesisConfig, most_planes: int) -> SynthesisConfig:
    return replace(config, num_planes_range=(config.num_planes_range[0], most_planes))


def uses_all_planes(num_planes: int, config: SynthesisConfig) -> bool:
    """Return whether an answer has as many planes as its search was allowed to use."""
    return num_planes == config.num_planes_range[1]


def is_every_smaller_size_tried(smallest: StatedDesign, configs: Sequence[SynthesisConfig]) -> bool:
    """Return whether no limit hides a smaller answer: fewer satellites than this fit into the planes that
    were allowed, even with one satellite in each plane, or with all of them in one."""
    return all(
        smallest.num_sats - 1 <= min(config.num_planes_range[1], config.sats_per_plane_range[1])
        for config in configs
    )
