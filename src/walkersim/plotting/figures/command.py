"""The command `walkersim figure`: list the figures of the paper and the report, or make one."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

import matplotlib as mpl

from walkersim.plotting.figures import FIGURES, NOT_MADE_HERE

DEFAULT_OUTPUT = Path("figures")


def main(argv: Sequence[str]) -> int:
    """Run `walkersim figure` with the arguments after that word and return the exit code."""
    if argv and argv[0] in FIGURES:
        return make_figure(argv[0], argv[1:])

    parser = argparse.ArgumentParser(
        prog="walkersim figure",
        usage="walkersim figure --list\n       walkersim figure NAME [--output DIR] [options of the figure]",
        description="Make a figure or a table of the paper or the report. NAME --help shows its options.",
    )
    parser.add_argument("name", nargs="?", metavar="NAME", choices=FIGURES, help="name from the list")
    parser.add_argument("--list", action="store_true", help="show the names of all figures and tables")
    if not parser.parse_args(argv).list:
        parser.error("give the name of a figure, or --list")
    print(format_list())
    return 0


def make_figure(name: str, argv: Sequence[str]) -> int:
    """Make one figure with the options in `argv` and print the files it wrote."""
    entry = FIGURES[name]
    if entry.maker is None:
        print(f"{name} is not available yet: it needs {entry.waits_for}", file=sys.stderr)
        return 1

    parser = argparse.ArgumentParser(
        prog=f"walkersim figure {name}",
        description=f"{entry.used_in}: {entry.description}",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, metavar="DIR", help="folder to write")
    if hasattr(entry.module(), "add_arguments"):
        entry.module().add_arguments(parser)
    options = vars(parser.parse_args(argv))

    mpl.use("Agg")  # draws into files only, so no display is needed
    for path in entry.make_function()(options.pop("output"), **options):
        print(f"Wrote {path}")
    return 0


def format_list() -> str:
    """Return one line per figure: name, place in the paper or the report, description.

    Below a figure that cannot be made yet stands what it needs.
    """
    name_width = max(map(len, FIGURES)) + 1
    place_width = max(len(entry.used_in) for entry in FIGURES.values()) + 1
    lines = []
    for name, entry in FIGURES.items():
        lines.append(f"{name:{name_width}} {entry.used_in:{place_width}} {entry.description}")
        if entry.waits_for:
            lines.append(f"{'':{name_width}} [not available yet: it needs {entry.waits_for}]")
    return "\n".join([*lines, "", NOT_MADE_HERE])
