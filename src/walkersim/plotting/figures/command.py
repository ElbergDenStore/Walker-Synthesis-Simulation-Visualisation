"""The command `walkersim figure`: list the figures of the paper and the report, or make one."""

import argparse
from collections.abc import Sequence
from pathlib import Path

import matplotlib as mpl

from walkersim.plotting.figures import FIGURES, NOT_MADE_HERE

DEFAULT_OUTPUT = Path("figures")


def main(arguments: Sequence[str]) -> int:
    """Run `walkersim figure` with the arguments after that word and return the exit code."""
    if arguments and arguments[0] in FIGURES:
        return make_figure(arguments[0], arguments[1:])

    parser = argparse.ArgumentParser(
        prog="walkersim figure",
        usage="walkersim figure --list\n       walkersim figure NAME [--output DIR] [options of the figure]",
        description="Make a figure or a table of the paper or the report. NAME --help shows its options.",
    )
    parser.add_argument("name", nargs="?", metavar="NAME", choices=FIGURES, help="name from the list")
    parser.add_argument("--list", action="store_true", help="show the names of all figures and tables")
    if not parser.parse_args(arguments).list:
        parser.error("give the name of a figure, or --list")
    print(format_list())
    return 0


def make_figure(name: str, arguments: Sequence[str]) -> int:
    """Make one figure with the options in `arguments` and print the files it wrote."""
    entry = FIGURES[name]
    parser = argparse.ArgumentParser(
        prog=f"walkersim figure {name}",
        description=f"{entry.used_in}: {entry.description}",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, metavar="DIR", help="folder to write")
    if hasattr(entry.module(), "add_arguments"):
        entry.module().add_arguments(parser)
    options = vars(parser.parse_args(arguments))

    mpl.use("Agg")  # draws into files only, so no display is needed
    for path in entry.make_function()(options.pop("output"), **options):
        print(f"Wrote {path}")
    return 0


def format_list() -> str:
    """Return one line per figure: name, place in the paper or the report, description."""
    name_width = max(map(len, FIGURES)) + 1
    place_width = max(len(entry.used_in) for entry in FIGURES.values()) + 1
    lines = [
        f"{name:{name_width}} {entry.used_in:{place_width}} {entry.description}"
        for name, entry in FIGURES.items()
    ]
    return "\n".join([*lines, "", NOT_MADE_HERE])
