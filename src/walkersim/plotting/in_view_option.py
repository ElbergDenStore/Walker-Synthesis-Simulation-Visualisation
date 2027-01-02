"""The command-line option `--min-satellites-in-view`, the same for every command that draws a simulation.

A search says in its configuration how many satellites every place needs at once. A simulation only counts
them, so its pictures have to be told from which number on a place is covered.
"""

import argparse


def add_in_view_option(parser: argparse.ArgumentParser) -> None:
    """Add the option. It gives a whole number, 1 if it is not used."""
    parser.add_argument(
        "--min-satellites-in-view",
        type=_number_of_satellites,
        default=1,
        metavar="K",
        help="show a place as covered while it has at least K satellites in view (default: 1)",
    )


def _number_of_satellites(text: str) -> int:
    if not text.isdecimal() or int(text) < 1:
        raise argparse.ArgumentTypeError(f"{text!r} is not a whole number from 1 on")
    return int(text)
