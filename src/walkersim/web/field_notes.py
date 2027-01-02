"""What every setting of a configuration means, taken from the classes that define them.

A field's type says what may be entered, its `Between` the plausible range, the ending of its name the unit,
and the text below it in the source what it is for. So the page with all settings cannot differ from the
program.
"""

import ast
import dataclasses
import inspect
import re
import textwrap
from dataclasses import dataclass
from functools import lru_cache
from types import NoneType, UnionType
from typing import Annotated, Any, Literal, get_args, get_origin, get_type_hints

from walkersim.config import BestElevationConfig, SimulationConfig, SmallestSearchConfig, SynthesisConfig
from walkersim.config.plausible import Between

FOR_READERS_OF_THE_SOURCE = "; see the top of this file"
"""Left out: nobody who reads the page has the file."""


@dataclass(frozen=True)
class FieldNote:
    """One setting."""

    name: str
    expects: str
    """In words, for example "a number, 100 km to 50 000 km"."""
    default: str
    """As it is written in a file; empty if the setting must be given."""
    help: str


@dataclass(frozen=True)
class ClassNote:
    """The settings of one table of a configuration file."""

    table: str
    """The name of the table, for example "link.beams"; empty for the top of the file."""
    help: str
    fields: tuple[FieldNote, ...]


@lru_cache(maxsize=4)
def notes_of(config_class: type) -> list[ClassNote]:
    """Return the settings of a configuration class and of the tables in it."""
    return _notes(config_class, "")


def _notes(config_class: type, table: str) -> list[ClassNote]:
    types = get_type_hints(config_class, include_extras=True)
    texts = _texts_below_fields(config_class)
    fields = tuple(
        FieldNote(field.name, _expects(types[field.name]), _default(field), texts.get(field.name, ""))
        for field in dataclasses.fields(config_class)
    )
    notes = [ClassNote(table, _without_line_ends(config_class.__doc__), fields)]
    for field in dataclasses.fields(config_class):
        for inner in _config_classes_in(types[field.name]):
            notes += _notes(inner, f"{table}.{field.name}".lstrip("."))
    return notes


def _texts_below_fields(config_class: type) -> dict[str, str]:
    """Return the string that stands below each field in the source of a class, or of the class it extends."""
    texts = {}
    for base in config_class.__bases__:
        if dataclasses.is_dataclass(base):
            texts |= _texts_below_fields(base)
    (definition,) = ast.parse(textwrap.dedent(inspect.getsource(config_class))).body
    for statement, following in zip(definition.body, definition.body[1:], strict=False):
        is_text = isinstance(following, ast.Expr) and isinstance(following.value, ast.Constant)
        if isinstance(statement, ast.AnnAssign) and is_text:
            texts[statement.target.id] = _without_line_ends(following.value.value)
    return texts


def _without_line_ends(text: str) -> str:
    """Return a docstring with each paragraph on one line, so that the page breaks the lines itself."""
    return re.sub(r"(?<!\n)\n(?!\n)", " ", inspect.cleandoc(text)).replace(FOR_READERS_OF_THE_SOURCE, "")


def _expects(field_type: Any) -> str:
    """Return a type in words."""
    if get_origin(field_type) is Annotated:
        inner, *notes = get_args(field_type)
        plausible = next(note for note in notes if isinstance(note, Between))
        zero = "0, or " if plausible.or_zero else ""
        return f"{_expects(inner)}, {zero}{plausible.lowest} to {plausible.highest}"
    if get_origin(field_type) is UnionType:
        return " or ".join(_expects(option) for option in get_args(field_type) if option is not NoneType)
    if get_origin(field_type) is Literal:
        return " or ".join(f'"{choice}"' for choice in get_args(field_type))
    if get_origin(field_type) is tuple:
        items = get_args(field_type)
        is_any_length = items[-1] is Ellipsis
        return f"a list of {_expects(items[0])}" if is_any_length else f"[{', '.join(map(_expects, items))}]"
    if dataclasses.is_dataclass(field_type):
        inner = ", ".join(field.name for field in dataclasses.fields(field_type))
        return f"a table with {inner}"
    words = {float: "a number", int: "a whole number", bool: "true or false", str: "a text"}
    return words.get(field_type, "a date and time in UTC")


def _config_classes_in(field_type: Any) -> list[type]:
    """Return the configuration classes with a table of their own that a field can hold."""
    if get_origin(field_type) is Annotated:
        field_type = get_args(field_type)[0]
    if dataclasses.is_dataclass(field_type):
        return [field_type]
    return [found for part in get_args(field_type) for found in _config_classes_in(part)]


def _default(field: dataclasses.Field) -> str:
    if field.default is dataclasses.MISSING:
        return ""
    if field.default is None or dataclasses.is_dataclass(field.default):
        return "left out" if field.default is None else "see its table"
    if isinstance(field.default, bool):
        return str(field.default).lower()
    if isinstance(field.default, tuple):
        return str(list(field.default))
    return f'"{field.default}"' if isinstance(field.default, str) else str(field.default)


def all_notes() -> dict[str, list[ClassNote]]:
    """Return the settings of the two searches, a simulation and a grid search, by the `task` that names them
    in a file."""
    classes = {
        "find_smallest": SmallestSearchConfig,
        "find_best_elevation": BestElevationConfig,
        "simulate": SimulationConfig,
        "synthesize": SynthesisConfig,
    }
    return {task: notes_of(config_class) for task, config_class in classes.items()}
