"""Read and write configurations as TOML files.

A file's keys are the field names of the configuration class, and a nested class is a table. The extra key
`task` says which class the file holds: "simulate" for `SimulationConfig`, "find_smallest" for
`SmallestSearchConfig`, "find_best_elevation" for `BestElevationConfig`, and "synthesize" for
`SynthesisConfig`, the grid search.
"""

import dataclasses
import tomllib
from pathlib import Path
from types import NoneType, UnionType
from typing import Any, Literal, get_args, get_origin, get_type_hints

import tomli_w

from walkersim.config.simulation import SimulationConfig
from walkersim.config.smallest_search import BestElevationConfig, SmallestSearchConfig
from walkersim.config.synthesis import SynthesisConfig

CONFIG_CLASSES = {
    "simulate": SimulationConfig,
    "find_smallest": SmallestSearchConfig,
    "find_best_elevation": BestElevationConfig,
    "synthesize": SynthesisConfig,
}
Config = SimulationConfig | SmallestSearchConfig | BestElevationConfig | SynthesisConfig


SAMPLED_BEFORE = {"moment_layout": "even", "closer_look": False}
"""What every sampled search did before `SynthesisConfig` had these settings (decision D66)."""


def load_config(path: Path | str) -> Config:
    """Read a configuration that somebody has written. A setting that it leaves out has its default. For the
    `config.toml` of a result there is `load_stored_config`.

    A ValueError names the file and what is wrong in it: the line that is not TOML, the unknown or missing
    key, or the impossible value.
    """
    return _load(path, {})


def load_stored_config(path: Path | str) -> Config:
    """Read the `config.toml` of a grid search that was made, so that it says what was done.

    `save_config` writes every setting, also the defaults. So if a stored sampled search does not name a
    setting, it is older than the setting, and did what `SAMPLED_BEFORE` says and not what is the default now.
    An exact search uses neither.
    """
    return _load(path, SAMPLED_BEFORE)


def _load(path: Path | str, if_a_sampled_search_leaves_out: dict[str, Any]) -> Config:
    if not Path(path).is_file():
        raise FileNotFoundError(f"there is no file {path} (looked in {Path.cwd()})")
    try:
        with open(path, "rb") as file:
            table = tomllib.load(file)
        if table.get("task") == "synthesize" and table.get("verification") == "sampled":
            table = if_a_sampled_search_leaves_out | table
        return config_from_table(table)
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error


def config_from_table(table: dict[str, Any]) -> Config:
    """Return the configuration that the content of a TOML file describes, or raise a ValueError that says
    what is wrong in it."""
    settings = {key: value for key, value in table.items() if key != "task"}
    task = table.get("task")
    if task not in list(CONFIG_CLASSES):  # a list, because a task that is itself a list has no hash
        raise ValueError(f"task is {task!r}, expected one of {', '.join(map(repr, CONFIG_CLASSES))}")
    return _to_dataclass(settings, CONFIG_CLASSES[task], prefix="")


def read_task(path: Path | str) -> str | None:
    """Return the `task` that a TOML file names, also if the rest is no valid configuration, for example
    because an older program wrote it. None if it names none."""
    try:
        with open(path, "rb") as file:
            return tomllib.load(file).get("task")
    except ValueError:  # no TOML
        return None


def save_config(config: Config, path: Path | str) -> None:
    """Write a configuration so that `load_config` returns an equal one. Fields that are None are left out."""
    task = next(name for name, config_class in CONFIG_CLASSES.items() if isinstance(config, config_class))
    table = {"task": task, **_without_none(dataclasses.asdict(config))}
    with open(path, "wb") as file:
        tomli_w.dump(table, file)


def _without_none(table: dict[str, Any]) -> dict[str, Any]:
    """Return the table and the tables in it without their None values, which TOML cannot hold."""
    return {
        key: _without_none(value) if isinstance(value, dict) else value
        for key, value in table.items()
        if value is not None
    }


def _to_dataclass(table: dict[str, Any], config_class: type, prefix: str) -> Any:
    """Build `config_class` from a TOML table. `prefix` is the table's own key, for messages: "link."."""
    field_types = get_type_hints(config_class)
    for key in table:
        if key not in field_types:
            raise ValueError(f"unknown key '{prefix}{key}', known are: {', '.join(field_types)}")
    for field in dataclasses.fields(config_class):
        if field.default is dataclasses.MISSING and field.name not in table:
            raise ValueError(f"missing key '{prefix}{field.name}'")
    return config_class(
        **{key: _to_type(value, field_types[key], prefix + key) for key, value in table.items()}
    )


def _to_type(value: Any, expected: Any, key: str) -> Any:
    """Return `value` as the field type `expected`, or raise ValueError naming its `key`.

    Tables become configuration classes and lists become tuples. A whole number is accepted where a float is
    expected; no other type is converted.
    """
    if get_origin(expected) is UnionType:
        # "X | None": a TOML file has no None, so the value must be an X.
        # "X | tuple[...]": a list is the tuple, and anything else the X.
        options = [option for option in get_args(expected) if option is not NoneType]
        is_right_kind = [(get_origin(option) is tuple) == isinstance(value, list) for option in options]
        expected = options[is_right_kind.index(True)] if any(is_right_kind) else options[0]
    if dataclasses.is_dataclass(expected):
        _require_type(value, dict, "a table", key)
        return _to_dataclass(value, expected, prefix=f"{key}.")
    if get_origin(expected) is tuple:
        item_types = get_args(expected)
        if item_types[-1] is Ellipsis:  # tuple[X, ...]: a list of any length
            _require_type(value, list, "a list", key)
            return tuple(_to_type(item, item_types[0], key) for item in value)
        _require_type(value, list, f"a list of {len(item_types)}", key)
        if len(value) != len(item_types):
            raise ValueError(f"key '{key}' is {value!r}, expected a list of {len(item_types)}")
        return tuple(
            _to_type(item, item_type, key) for item, item_type in zip(value, item_types, strict=True)
        )
    if get_origin(expected) is Literal:
        return value  # the configuration class itself checks its choices
    if expected is float and type(value) is int:
        return float(value)
    _require_type(value, expected, f"a value of type {expected.__name__}", key)
    return value


def _require_type(value: Any, expected: type, description: str, key: str) -> None:
    if type(value) is not expected:
        raise ValueError(f"key '{key}' is {value!r}, expected {description}")
