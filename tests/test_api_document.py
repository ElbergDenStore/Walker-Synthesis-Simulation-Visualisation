"""docs/api.md describes the public functions as they are."""

import importlib
import inspect
import re
from pathlib import Path

import walkersim.config
from walkersim.cli import COMMANDS

DOCUMENT = Path(__file__).parents[1] / "docs/api.md"


def documented_names() -> list[tuple[str, str, str | None]]:
    """Return module, name and arguments of each table row; the arguments of a class are None."""
    rows, module = [], ""
    for line in DOCUMENT.read_text(encoding="utf-8").splitlines():
        if heading := re.match(r"From `([\w.]+)`", line):
            module = heading[1]
        elif row := re.match(r"\| `(\w+)(?:\((.*?)\))?` \|", line):
            rows.append((module, row[1], row[2]))
    return rows


def commands_listed(before: str) -> set[str]:
    """Return the commands of the first list `one | two | three` after some words, without line breaks."""
    text = " ".join(DOCUMENT.read_text(encoding="utf-8").split())
    after = text[text.index(before) + len(before) :]
    return set(after[: after.index("`")].split(" | "))


def test_every_command_is_listed() -> None:
    assert commands_listed("in a clone): `walkersim ") == COMMANDS.keys()


def test_the_commands_that_take_orbit_heights_are_named() -> None:
    take_heights = {
        name.removeprefix("synthesize ")
        for name, command in COMMANDS.items()
        if hasattr(importlib.import_module(command.function.split(":")[0]), "add_orbit_height_option")
    }
    assert commands_listed("take orbit heights (`synthesize ") == take_heights


def test_every_public_name_of_the_configuration_is_described() -> None:
    text = DOCUMENT.read_text(encoding="utf-8")
    section = text[text.index("## Configuration") : text.index("## Orbits and propagation")]
    missing = [name for name in walkersim.config.__all__ if not re.search(rf"`{name}\b", section)]
    assert missing == []


def test_every_documented_name_exists_with_these_arguments() -> None:
    rows = documented_names()
    assert len(rows) > 40
    for module, name, arguments in rows:
        documented = getattr(importlib.import_module(module), name)
        assert inspect.isclass(documented) == (arguments is None), name
        if arguments is not None:
            assert ", ".join(inspect.signature(documented).parameters) == arguments, name
