"""Figures are written by walkersim.plotting.save and nowhere else."""

import ast
from pathlib import Path

import pytest

import walkersim

PACKAGE = Path(walkersim.__file__).parent
SAVE_MODULE = PACKAGE / "plotting/save.py"
FORBIDDEN_NAMES = {"savefig", "imsave"}


def lines_that_save_a_figure(source: str) -> list[int]:
    """Return the lines that use `savefig` or `imsave`: as a method, as a function, or in an import."""
    lines = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Attribute):
            name = node.attr
        elif isinstance(node, ast.Name):
            name = node.id
        elif isinstance(node, ast.alias):
            name = node.name
        else:
            continue
        if name in FORBIDDEN_NAMES:
            lines.append(node.lineno)
    return lines


def test_only_the_save_module_writes_figures() -> None:
    offenders = [
        f"{path.relative_to(PACKAGE)}:{line}"
        for path in sorted(PACKAGE.rglob("*.py"))
        if path != SAVE_MODULE
        for line in lines_that_save_a_figure(path.read_text(encoding="utf-8"))
    ]
    assert not offenders, f"use walkersim.plotting.save.save_figure instead of savefig in {offenders}"


def test_the_scan_sees_the_call_in_the_save_module() -> None:
    assert lines_that_save_a_figure(SAVE_MODULE.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "source",
    [
        "plt.savefig('a.png')",
        "axes.figure.savefig('a.png')",
        "plt.imsave('a.png', image)",
        "from matplotlib.pyplot import savefig as write",
        "write = figure.savefig",
    ],
)
def test_the_scan_finds_every_way_to_save(source: str) -> None:
    assert lines_that_save_a_figure(source) == [1]


def test_the_scan_ignores_text_and_settings() -> None:
    assert lines_that_save_a_figure("settings = {'savefig.bbox': 'standard'}  # savefig") == []
