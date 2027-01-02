"""The command `walkersim synthesize ellipses`: how few satellites serve a region from orbits that linger over
it?

It makes the tables in `data/regional_ellipses/`, which docs/regional_ellipses.md explains:

- `fewest.csv`: the fewest satellites for each region, minimum elevation and kind of orbit;
- `widths.csv`: the same for boxes that get wider;
- `walker.csv`: the smallest Walker constellations in low orbit for the same bands of latitude;
- `gentlest.csv`: for the ellipses of 12, 16 and 24 hours in `fewest.csv`, the roundest one with as many
  satellites;
- `irregular.csv`: whether fewer satellites in irregular places would do;
- `known.csv`: three real systems, and what the search says of their regions;
- `left_alone.csv`: the designs of `fewest.csv` and `gentlest.csv` after a year without corrections;
- `in_use.csv`: how much of its time a satellite of a Walker constellation serves each region.

`gentlest` and `irregular` begin from `fewest.csv`, and `known` takes the real orbits from
`data/real_regional/`.

The first five are written after each answer, and answers that are in the output folder already are not
searched again: a run that was stopped goes on where it was. So to make a table from nothing, give an empty
folder with `--output`. A table that lacks nothing is left as it is. One that is continued names the commits
of its earlier rows as well (`# Earlier rows: commit ...`). The last three are always made as a whole.
"""

import argparse
import sys
import time
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from itertools import takewhile
from multiprocessing import Pool
from pathlib import Path
from typing import Any, NamedTuple

from walkersim.orbit_history.csv_table import Row, read_rows, write_rows
from walkersim.synthesis.regional_ellipses.follow_up import gentlest_rows, irregular_rows
from walkersim.synthesis.regional_ellipses.known_systems import SYSTEMS, known_rows
from walkersim.synthesis.regional_ellipses.left_alone import groups, left_alone_rows
from walkersim.synthesis.regional_ellipses.questions import Question, questions
from walkersim.synthesis.regional_ellipses.tables import design_columns, region_columns
from walkersim.synthesis.regional_ellipses.walker_band import band_questions, band_rows, in_use_row

ABOUT = {
    "fewest": "The fewest satellites of one kind of orbit that always keep one above the minimum elevation "
    "over a region, and the design that does it.",
    "widths": "The same as in fewest.csv, for boxes between two latitudes that get wider.",
    "walker": "The smallest Walker constellation in low orbit for the whole band of latitudes of a region.",
    "gentlest": "The roundest ellipse on which as many satellites as in fewest.csv still serve the region.",
    "irregular": "Fewer satellites than in fewest.csv, in any places on ellipses of one shape: how high the "
    "best arrangement found always keeps one.",
}

EARLIER = "# Earlier rows: commit "

MOST_SATS_IRREGULAR = 5
"""Of the constellations that are asked whether one satellite fewer would do. One of 2 needs no trial: a
single satellite has no arrangement, so the proof for regular constellations is for all. More have too many
open numbers."""
KNOWN, IN_USE, LEFT_ALONE = "known", "in_use", "left_alone"
ABOUT_IN_USE = (
    "How much of its time a satellite of the smallest Walker constellation at 1000 km stands highest over "
    "some place of a region, for 20 degrees of minimum elevation."
)
ABOUT_LEFT_ALONE = (
    "A design of fewest.csv or gentlest.csv that nobody corrects for a year: by integration with the uneven "
    "gravity of the Earth, the Sun and the Moon, and by SGP4."
)
ABOUT_KNOWN = (
    "A real system over a region: how high it always keeps a satellite, and the smallest that the search "
    "finds on a track of the same period to keep one above the same whole degree."
)


def main(arguments: Sequence[str] | None = None) -> int:
    """Run `walkersim synthesize ellipses` with the arguments after those words."""
    options = _parser().parse_args(arguments)
    for table in options.table or [*ABOUT, KNOWN, IN_USE, LEFT_ALONE]:
        if table == KNOWN:
            _make_known(options.output, options.real_systems)
        elif table == IN_USE:
            _make_in_use(options.output)
        elif table == LEFT_ALONE:
            _make_left_alone(options.output, options.processes)
        else:
            _make(table, options.output, options.region, options.processes)
    return 0


def _make_left_alone(folder: Path, num_processes: int) -> None:
    """Make `left_alone.csv` from the designs that are stored now. It is made as a whole."""
    stored = [
        {"table": table} | row
        for table in ("fewest", "gentlest")
        for row in read_rows(folder / f"{table}.csv")
    ]
    order = {id(row): number for number, row in enumerate(stored)}
    asked = list(groups(stored))
    rows: dict[int, Row] = {}
    started = time.monotonic()
    with _in_any_order(num_processes) as in_any_order:
        for numbers, new_rows in in_any_order(
            _fly_group, [([order[id(row)] for row in one], one) for one in asked]
        ):
            rows |= zip(numbers, new_rows, strict=True)
            print(f"left alone: {len(rows)} designs ({time.monotonic() - started:.0f} s)", flush=True)
    write_rows(folder / f"{LEFT_ALONE}.csv", [rows[number] for number in sorted(rows)], ABOUT_LEFT_ALONE)


def _fly_group(group: tuple[list[int], list[Any]]) -> tuple[list[int], list[Row]]:
    numbers, rows = group
    return numbers, left_alone_rows(rows)


def _make_in_use(folder: Path) -> None:
    """Make `in_use.csv` from the Walker Deltas at 1000 km and 20 degrees in `walker.csv`."""
    walkers = [
        row
        for row in read_rows(folder / "walker.csv")
        if (row["orbit_height_km"], row["min_elevation_deg"], row["kind"]) == ("1000.0", "20.0", "delta")
    ]
    write_rows(folder / f"{IN_USE}.csv", [in_use_row(walker) for walker in walkers], ABOUT_IN_USE)


def _make_known(folder: Path, real_tables: Path) -> None:
    """Make `known.csv`, if the tables with the real orbits are there."""
    if not real_tables.is_dir():
        print(
            f"known: not made, because the tables of real orbits are missing: {real_tables}", file=sys.stderr
        )
        return
    rows = [row for system in SYSTEMS for row in known_rows(system, real_tables)]
    write_rows(folder / f"{KNOWN}.csv", rows, ABOUT_KNOWN)


def _make(table: str, folder: Path, region: str | None, num_processes: int) -> None:
    """Make one table, or what is missing of it. A file that lacks nothing is not touched."""
    path = folder / f"{table}.csv"
    rows: list[Any] = read_rows(path) if path.exists() else []
    answer, asked = _asked(table, folder)
    done = {_key(table, row) for row in rows}
    missing = [
        question for key, question in asked.items() if key not in done and region in (None, key.region)
    ]
    if not missing:
        print(f"{table}: nothing to calculate, every answer is in {path}", flush=True)
        return
    about = _with_earlier_commits(ABOUT[table], path)
    started = time.monotonic()
    with _in_any_order(num_processes) as in_any_order:
        for new_rows in in_any_order(answer, missing):
            rows += new_rows
            write_rows(path, rows, about)
            seconds = time.monotonic() - started
            print(f"{table}: {_key(table, new_rows[-1])} ({seconds:.0f} s)", flush=True)
    order = {key: number for number, key in enumerate(asked)}
    rows.sort(key=lambda row: (order[_key(table, row)], float(row["min_elevation_deg"])))
    write_rows(path, rows, about)


def _with_earlier_commits(about: str, path: Path) -> str:
    """Return the first lines of a table that goes on from `path`: what one row is, and the commits that made
    the rows which are there. `write_rows` adds the commit of today."""
    if not path.exists():
        return about
    with path.open(encoding="utf-8") as file:
        above_table = list(takewhile(lambda line: line.startswith("#"), file))
    earlier = [
        line.strip().split(mark)[1]
        for mark in (EARLIER, "# Commit: ")
        for line in above_table
        if mark in line
    ]
    return "\n".join([about, *(f"{EARLIER}{commit}" for commit in dict.fromkeys(earlier))])


@contextmanager
def _in_any_order(num_processes: int) -> Iterator[Callable[..., Iterable[Any]]]:
    """Give a function `(function, questions)` whose results come one by one, as soon as each is ready."""
    if num_processes == 1:
        yield map
        return
    with Pool(num_processes) as pool:
        yield pool.imap_unordered


class _Key(NamedTuple):
    """What a question and its rows are known by."""

    region: str
    width_deg: float
    orbit: str
    min_elevation_deg: float | None
    """None in the tables where one question is answered for all minimum elevations together."""

    def __str__(self) -> str:
        elevation = "" if self.min_elevation_deg is None else f", {self.min_elevation_deg:g}° of elevation"
        return f"{self.region}, {self.width_deg:g}° wide, {self.orbit or 'low orbit'}{elevation}"


def _key(table: str, row: Row) -> _Key:
    return _Key(
        row["region"],
        float(row["east_deg"]) - float(row["west_deg"]),
        row.get("orbit", ""),
        None if table in ("fewest", "widths") else float(row["min_elevation_deg"]),
    )


def _asked(table: str, folder: Path) -> tuple[Callable[[Any], list[Row]], dict[_Key, Any]]:
    """Return the function that gives the rows of one question of a table, and all its questions by their
    keys."""
    if table in ("fewest", "widths"):
        of_table = [question for question in questions() if question.table == table]
        rows = [region_columns(asked.name, asked.region) | {"orbit": asked.orbit} for asked in of_table]
        return _rows_of, {_key(table, row): asked for row, asked in zip(rows, of_table, strict=True)}
    if table == "walker":
        of_bands = list(band_questions())
        return band_rows, {_key(table, region_columns(asked.name, asked.region)): asked for asked in of_bands}
    found = [row for row in read_rows(folder / "fewest.csv") if row["num_sats"] and "still" in row["orbit"]]
    if table == "gentlest":
        long_turns = [row for row in found if row["orbit"].startswith(("24 h", "16 h", "12 h"))]
        return gentlest_rows, {_key(table, row): row for row in long_turns}
    few = [row for row in found if 3 <= int(row["num_sats"]) <= MOST_SATS_IRREGULAR]
    return irregular_rows, {_key(table, row): row for row in few}


def _rows_of(question: Question) -> list[Row]:
    """Return the rows of one question of `questions.py`."""
    return [
        region_columns(question.name, answer.region)
        | {
            "orbit": question.orbit,
            "num_sats": "" if answer.constellation is None else answer.constellation.num_sats,
            "at_least": answer.at_least,
            "undecided": ", ".join(answer.undecided),
            "walker": answer.layout,
            "num_tracks": answer.num_tracks or "",
        }
        | design_columns(answer.constellation, answer.lowest, answer.region)
        for answer in question.answers()
    ]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="walkersim synthesize ellipses",
        description="Find the fewest satellites that serve a region from ellipses, geosynchronous and medium "
        "orbits whose ground track repeats, and what that costs. Makes the tables of "
        "docs/regional_ellipses.md. Goes on from the tables in the output folder: to make them from nothing, "
        "give an empty one.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/regional_ellipses"),
        metavar="DIR",
        help="folder of the tables; what is in it is kept (default: %(default)s)",
    )
    parser.add_argument(
        "--table", choices=[*ABOUT, KNOWN, IN_USE, LEFT_ALONE], action="append", help="make only this table"
    )
    parser.add_argument(
        "--real-systems",
        type=Path,
        default=Path("data/real_regional"),
        metavar="DIR",
        help="folder with the tables of real orbits, for the table `known`",
    )
    parser.add_argument("--region", metavar="NAME", help="only the rows of this name")
    parser.add_argument(
        "--processes", type=int, default=2, metavar="N", help="processors to use (default: 2)"
    )
    return parser


if __name__ == "__main__":
    sys.exit(main())
