"""docs/api.md describes the public functions as they are."""

import importlib
import inspect
import re
from pathlib import Path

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


def test_every_documented_name_exists_with_these_arguments() -> None:
    rows = documented_names()
    assert len(rows) > 40
    for module, name, arguments in rows:
        documented = getattr(importlib.import_module(module), name)
        assert inspect.isclass(documented) == (arguments is None), name
        if arguments is not None:
            assert ", ".join(inspect.signature(documented).parameters) == arguments, name
