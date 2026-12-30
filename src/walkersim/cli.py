"""The command line program `walkersim`."""

import argparse
import sys

SUBCOMMANDS = {
    "simulate": "simulate one constellation: coverage and, optionally, the link budget",
    "synthesize": "search for the smallest constellation that covers a region",
    "figure": "make a figure or a table",
    "view": "show a constellation in 3D",
}


def build_parser() -> argparse.ArgumentParser:
    """Return the argument parser with one subparser per subcommand."""
    parser = argparse.ArgumentParser(prog="walkersim", description="Walker satellite constellations")
    subparsers = parser.add_subparsers(dest="subcommand", required=True)
    for name, summary in SUBCOMMANDS.items():
        subparsers.add_parser(name, help=summary, description=summary)
    return parser


def main(arguments: list[str] | None = None) -> int:
    """Run the program on `arguments` (default: the command line) and return its exit code."""
    options = build_parser().parse_args(arguments)
    print(f"walkersim {options.subcommand}: not implemented yet", file=sys.stderr)
    return 1
