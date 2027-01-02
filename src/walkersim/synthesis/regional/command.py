"""The command `walkersim synthesize regional`: would a constellation for one region, on a ground track that
repeats, need fewer satellites than one for the whole band of its latitudes?

It makes the tables in `data/regional_designs/`, which docs/regional_designs.md explains:

- `cases.csv` for the regions of `cases.py`;
- `places.csv` for single places from the equator to 80 degrees of latitude;
- `widths.csv` for a piece of the parallel of 30 degrees that gets wider;
- `outlines.csv` for the outlines of the regions, as strips of latitude (`outlines.py`);
- `savings.csv` with what each saving in the tables of regions, outlines and places is worth, made from the
  stored rows;
- `smallest_of_track.csv` with the smallest design of the track for every stored row, over all inclinations
  (`smallest_of_track.py`);
- `edges.csv`, `gap_latitudes.csv`, `kinds.csv` and `steps.csv` with the latitudes and heights that decide
  (`latitudes.py`, `saving_kinds.py`);
- `cases_irregular.csv` and `places_irregular.csv` with the satellites of the irregular designs.

A table is written after each answer. Answers that are in it already are not searched again.
"""

import argparse
import sys
import time
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

from walkersim.exact_coverage.region_check import Area
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.csv_table import Row, read_rows, write_rows
from walkersim.synthesis.regional.cases import (
    REGIONS,
    TRACKS,
    MIN_ELEVATIONS_deg,
    answer_case,
    place_at,
    region_named,
)
from walkersim.synthesis.regional.latitudes import (
    edge_rows,
    gap_latitude_rows,
    has_edges,
    has_steps,
    step_rows,
)
from walkersim.synthesis.regional.outlines import OUTLINES, outline
from walkersim.synthesis.regional.saving_kinds import has_kind, kind_rows
from walkersim.synthesis.regional.savings import saving_row
from walkersim.synthesis.regional.smallest_of_track import smallest_row
from walkersim.synthesis.regional.tables import (
    ABOUT_CASES,
    ABOUT_EDGES,
    ABOUT_GAP_LATITUDES,
    ABOUT_KINDS,
    ABOUT_OUTLINES,
    ABOUT_SATELLITES,
    ABOUT_SAVINGS,
    ABOUT_SMALLEST,
    ABOUT_STEPS,
    case_row,
    is_saving,
    outline_row,
    satellite_rows,
)

TABLES = ("cases", "places", "widths", "outlines")
LATITUDES_deg = range(0, 81, 10)
TRACKS_OF_PLACES = tuple(RepeatingTrack(turns) for turns in (15, 14, 13, 12))
TRACKS_OF_IRREGULAR_PLACES = (RepeatingTrack(15), RepeatingTrack(13))
LATITUDE_OF_WIDTHS_deg = 30.0
WIDTHS_deg = (0.0, 0.25, 0.5, 1.0, 2.0, 4.0, 6.0, 8.0, 12.0, 16.0, 20.0, 24.0, 28.0)
MIN_ELEVATION_deg = 20.0
"""For places and widths."""


@dataclass(frozen=True)
class Question:
    """One row of a table."""

    table: str
    name: str
    region: Area
    track: RepeatingTrack
    with_irregular: bool

    @property
    def key(self) -> tuple[str, float, float, str]:
        """What a row is known by."""
        return self.name, round(self.region.width_deg, 6), self.region.min_elevation_deg, str(self.track)


NAMES_OF_A_ROW = ("table", "region", "width_deg", "min_elevation_deg", "track")
NAMES_OF_AN_OUTLINE = ("region", "min_elevation_deg", "track")


@dataclass(frozen=True)
class FromStored:
    """How a table is made from the rows of others."""

    sources: tuple[str, ...]
    is_asked: Callable[[dict[str, str]], bool]
    """Whether a stored row has rows in the new table."""
    to_rows: Callable[[str, dict[str, str]], Iterable[Row]]
    """From the name of the source and its row."""
    about: str
    names: tuple[str, ...] = NAMES_OF_AN_OUTLINE
    """The columns by which a new row shows from which row it was made."""


FROM_STORED = {
    "savings": FromStored(
        ("cases", "places", "outlines"),
        is_saving,
        lambda table, row: [saving_row(table, row)],
        ABOUT_SAVINGS,
        NAMES_OF_A_ROW,
    ),
    "smallest_of_track": FromStored(
        TABLES,
        lambda row: True,
        lambda table, row: [smallest_row(table, row)],
        ABOUT_SMALLEST,
        NAMES_OF_A_ROW,
    ),
    "edges": FromStored(("outlines",), has_edges, edge_rows, ABOUT_EDGES),
    "gap_latitudes": FromStored(("outlines",), is_saving, gap_latitude_rows, ABOUT_GAP_LATITUDES),
    "kinds": FromStored(("cases", "outlines"), has_kind, kind_rows, ABOUT_KINDS, NAMES_OF_A_ROW),
    "steps": FromStored(("outlines",), has_steps, step_rows, ABOUT_STEPS),
}


def questions() -> Iterator[Question]:
    """Give all questions of the document. Irregular designs are looked for on tracks that close after a day:
    those of more days give a place hardly more time in view than a track that does not repeat."""
    for track in TRACKS:
        for min_elevation_deg in MIN_ELEVATIONS_deg:
            for name in REGIONS:
                region = region_named(name, min_elevation_deg)
                yield Question("cases", name, region, track, with_irregular=track.days == 1)
    for track in TRACKS_OF_PLACES:
        for latitude_deg in LATITUDES_deg:
            place = place_at(float(latitude_deg), 0.0, MIN_ELEVATION_deg)
            has_irregular = track in TRACKS_OF_IRREGULAR_PLACES
            yield Question("places", f"{latitude_deg}° north", place, track, has_irregular)
    for width_deg in WIDTHS_deg:
        piece = place_at(LATITUDE_OF_WIDTHS_deg, width_deg, MIN_ELEVATION_deg)
        yield Question("widths", f"{LATITUDE_OF_WIDTHS_deg:g}° north", piece, RepeatingTrack(15), False)
    for name in OUTLINES:
        for track in TRACKS:
            for min_elevation_deg in MIN_ELEVATIONS_deg:
                yield Question("outlines", name, outline(name, min_elevation_deg), track, False)


def main(arguments: Sequence[str] | None = None) -> int:
    """Run `walkersim synthesize regional` with the arguments after those words."""
    options = _parser().parse_args(arguments)
    num_asked = 0
    for question in questions():
        if options.table and question.table != options.table:
            continue
        if options.region and question.name != options.region:
            continue
        if options.track and str(question.track) != options.track:
            continue
        num_asked += 1
        _answer(question, options.output)
    for table in FROM_STORED:
        if options.table in (None, table):
            num_asked += _write_from_stored(table, options)
    if num_asked == 0:
        print("No table has rows for these options.", file=sys.stderr)
        return 1
    return 0


def _write_from_stored(table: str, options: argparse.Namespace) -> int:
    """Write the rows of a table for each stored row that is asked for, and return how many stored rows were.
    What is in the table already stays."""
    made, path = FROM_STORED[table], options.output / f"{table}.csv"
    rows = read_rows(path) if path.exists() else []
    answered = {tuple(row[name] for name in made.names) for row in rows}
    num_asked = 0
    for source in made.sources:
        for row in read_rows(options.output / f"{source}.csv"):
            key = tuple(({"table": source} | row)[name] for name in made.names)
            is_chosen = options.region in (None, row["region"]) and options.track in (None, row["track"])
            if not (is_chosen and made.is_asked(row)):
                continue
            num_asked += 1
            if key in answered:
                continue
            started = time.monotonic()
            rows += made.to_rows(source, row)
            write_rows(path, rows, made.about)
            print(table, *rows[-1].values(), f"({time.monotonic() - started:.0f} s)", flush=True)
    return num_asked


def _answer(question: Question, folder: Path) -> None:
    """Search the answer to one question, unless the table has it, and write it."""
    path = folder / f"{question.table}.csv"
    rows = read_rows(path) if path.exists() else []
    if question.key in map(_key_of_row, rows):
        return
    started = time.monotonic()
    answer = answer_case(question.track, question.region, question.with_irregular)
    to_row = outline_row if question.table == "outlines" else case_row
    row = to_row(question.name, question.region, question.track, answer)
    if answer.irregular is not None:
        satellites_path = folder / f"{question.table}_irregular.csv"
        stored = read_rows(satellites_path) if satellites_path.exists() else []
        # A run that was stopped right here has left the satellites without their row.
        satellites = [satellite for satellite in stored if _key_of_row(satellite) != question.key]
        satellites += satellite_rows(question.name, question.region, answer)
        write_rows(satellites_path, satellites, ABOUT_SATELLITES)
    about = ABOUT_OUTLINES if question.table == "outlines" else ABOUT_CASES
    write_rows(path, [*rows, row], about)  # last, because a question with a row counts as answered
    irregular = (
        f", irregular {row['irregular_sats']} of {row['irregular_band_sats']}" if answer.irregular else ""
    )
    print(
        f"{question.name}, width {row['width_deg']:g}°, {row['min_elevation_deg']:g}°, track {row['track']}: "
        f"band {row['band_sats']}, region {row['regional_sats']} at {row['orbit_height_km']:.0f} km, "
        f"at least {row['lower_bound']}{irregular} ({time.monotonic() - started:.0f} s)",
        flush=True,
    )


def _key_of_row(row: dict[str, str]) -> tuple[str, float, float, str]:
    return row["region"], float(row["width_deg"]), float(row["min_elevation_deg"]), row["track"]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="walkersim synthesize regional",
        description="Compare constellations for one region, on a ground track that repeats, with the "
        "smallest ones for the whole band of its latitudes. Makes the tables of docs/regional_designs.md, "
        "and goes on where it was stopped: a row that is in the folder is not made again. Everything "
        "together takes about twelve hours on one processor.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/regional_designs"),
        metavar="DIR",
        help="folder of the tables; to make them from nothing, name an empty one",
    )
    parser.add_argument("--table", choices=(*TABLES, *FROM_STORED), help="make only this table")
    parser.add_argument("--region", metavar="NAME", help="only the rows of this name")
    parser.add_argument("--track", metavar="TURNS/DAYS", help="only this track, for example 13/1")
    return parser


if __name__ == "__main__":
    sys.exit(main())
