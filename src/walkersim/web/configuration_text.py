"""A configuration as text that a person reads and edits.

`walkersim.config.save_config` writes every setting. Here those that have their default value are left out,
and a list is on one line, so that a search is about ten lines.
"""

import dataclasses
import re
import tomllib
from functools import lru_cache
from typing import Any

import tomli_w

from walkersim.config import SimulationConfig, SynthesisConfig
from walkersim.config.smallest_search import BestElevationConfig, SmallestSearchConfig
from walkersim.config.toml_files import CONFIG_CLASSES, config_from_table
from walkersim.web.job_types import JobRequest

AnyConfig = SmallestSearchConfig | BestElevationConfig | SynthesisConfig | SimulationConfig
"""What a text can describe: one of the two searches of the first page, a grid search, or a simulation."""
LIST_OVER_SEVERAL_LINES = re.compile(r"= \[\n(.*?)\n\]", flags=re.DOTALL)
"""As `tomli_w` writes a list: one item per line, indented, and the bracket on a line of its own."""


def as_text(config: AnyConfig) -> str:
    """Return the configuration as TOML. Two equal configurations have the same text."""
    task = next(name for name, config_class in CONFIG_CLASSES.items() if isinstance(config, config_class))
    text = tomli_w.dumps({"task": task, **_without_defaults(config)})
    return LIST_OVER_SEVERAL_LINES.sub(_on_one_line, text)


@lru_cache(maxsize=256)
def configuration_of(text: str) -> AnyConfig:
    """Return the configuration that `as_text` wrote. Text from a visitor goes through limits.py instead."""
    return config_from_table(tomllib.loads(text))


def satellites_needed(request: JobRequest) -> int:
    """Return how many satellites every place needs in view at once: what a search asks for, and what a job
    about one of its designs is therefore about. A simulation only counts them, so its request says it."""
    config = configuration_of(request.configuration)
    if isinstance(config, SimulationConfig):
        return request.min_satellites_in_view
    return config.min_satellites_in_view


def _on_one_line(several_lines: re.Match[str]) -> str:
    items = " ".join(line.strip() for line in several_lines[1].splitlines())
    return f"= [{items.rstrip(',')}]"


def _without_defaults(config: Any) -> dict[str, Any]:
    """Return the settings that differ from their default, nested classes as tables."""
    return {
        field.name: _to_toml(getattr(config, field.name))
        for field in dataclasses.fields(config)
        if getattr(config, field.name) != field.default
    }


def _to_toml(value: Any) -> Any:
    if dataclasses.is_dataclass(value):
        return _without_defaults(value)
    if isinstance(value, tuple):
        return [_to_toml(item) for item in value]
    return value
