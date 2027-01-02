"""The command `walkersim synthesize beyond-walker`: what is possible for a region beyond one Walker shell.

It makes the tables in `data/beyond_walker/`, which docs/regional_beyond_walker.md explains. The questions
are in `more_questions.py`. A table is written after each answer, and answers that are in it already are not
searched again. The satellites of each design found are in a table of their own beside it.
"""

import argparse
import sys
import time
from collections.abc import Sequence
from pathlib import Path

from walkersim.orbit_history.csv_table import read_rows, write_rows
from walkersim.synthesis.beyond_walker.questions import TABLES, Question
from walkersim.synthesis.beyond_walker.tables import ABOUT_SATELLITES, satellite_rows


def main(arguments: Sequence[str] | None = None) -> int:
    """Run `walkersim synthesize beyond-walker` with the arguments after those words."""
    options = _parser().parse_args(arguments)
    for name, questions in TABLES.items():
        if options.table in (None, name):
            for question in questions():
                _answer(question, options.output)
    return 0


def _answer(question: Question, folder: Path) -> None:
    """Find the answer to one question, unless the table has it, and write it."""
    path, key = folder / f"{question.table}.csv", {name: str(value) for name, value in question.key.items()}
    rows = read_rows(path) if path.exists() else []
    if any(key.items() <= row.items() for row in rows):
        return
    started = time.monotonic()
    print(", ".join([question.table, *key.values()]), flush=True)

    def report(text: str) -> None:
        print(f"    {text} ({time.monotonic() - started:.0f} s)", flush=True)

    row, orbits, region = question.answer(report)
    if orbits:
        satellites_path = folder / f"{question.table}_satellites.csv"
        stored = read_rows(satellites_path) if satellites_path.exists() else []
        # A run that was stopped right here has left the satellites without their row.
        others = [satellite for satellite in stored if not key.items() <= satellite.items()]
        write_rows(
            satellites_path, [*others, *satellite_rows(question.key, region, orbits)], ABOUT_SATELLITES
        )
    write_rows(path, [*rows, row], question.about)  # last: now it counts as answered
    report(", ".join(f"{name} {value}" for name, value in row.items() if value != ""))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="walkersim synthesize beyond-walker",
        description="Look for what serves a region with fewer satellites than one Walker shell: several "
        "shells, and irregular constellations. Makes the tables of docs/regional_beyond_walker.md, and goes "
        "on where it was stopped. Everything together takes some hours on one processor.",
    )
    parser.add_argument(
        "--output", type=Path, default=Path("data/beyond_walker"), metavar="DIR", help="folder of the tables"
    )
    parser.add_argument("--table", choices=tuple(TABLES), help="make only this table")
    return parser


if __name__ == "__main__":
    sys.exit(main())
