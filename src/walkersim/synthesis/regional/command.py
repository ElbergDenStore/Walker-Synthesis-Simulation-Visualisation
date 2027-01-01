"""The command `walkersim synthesize regional`: would a constellation for one region, on a ground track that
repeats, need fewer satellites than one for the whole band of its latitudes?

It makes the tables in `data/regional_designs/`, which docs/regional_designs.md explains:

- `cases.csv` for the regions of `cases.py`;
- `places.csv` for single places from the equator to 80 degrees of latitude;
- `widths.csv` for a piece of the parallel of 30 degrees that gets wider;
- `savings.csv` with what each saving in the first two is worth, and `other_way_round.csv` (both from
  `savings.py`), made last, from the stored rows;
- `cases_irregular.csv` and `places_irregular.csv` with the satellites of the irregular designs.

A table is written after each answer. Answers that are in it already are not searched again.
"""

import argparse
import sys
import time
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.csv_table import read_rows, write_rows
from walkersim.synthesis.regional.cases import (
    REGIONS,
    TRACKS,
    MIN_ELEVATIONS_deg,
    answer_case,
    place_at,
    region_named,
)
from walkersim.synthesis.regional.savings import other_way_row, saving_row
from walkersim.synthesis.regional.tables import (
    ABOUT_CASES,
    ABOUT_OTHER_WAY,
    ABOUT_SATELLITES,
    ABOUT_SAVINGS,
    case_row,
    satellite_rows,
)

TABLES = ("cases", "places", "widths")
TABLES_FROM_THEM = ("savings", "other_way_round")
WAYS_ROUND = (("Greenland", 20.0, "14/1"), ("The paper's region", 25.0, "13/1"))
"""The questions of `other_way_round.csv`."""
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
    region: Region
    track: RepeatingTrack
    with_irregular: bool

    @property
    def key(self) -> tuple[str, float, float, str]:
        """What a row is known by."""
        return self.name, round(self.region.width_deg, 6), self.region.min_elevation_deg, str(self.track)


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


def main(arguments: Sequence[str] | None = None) -> int:
    """Run `walkersim synthesize regional` with the arguments after those words."""
    options = _parser().parse_args(arguments)
    for question in questions():
        if options.table and question.table != options.table:
            continue
        if options.region and question.name != options.region:
            continue
        if options.track and str(question.track) != options.track:
            continue
        _answer(question, options.output)
    is_about_all = not (options.region or options.track)
    if is_about_all and options.table in (None, "savings"):
        _write_savings(options.output)
    if is_about_all and options.table in (None, "other_way_round"):
        _write_other_way_round(options.output)
    return 0


def _write_savings(folder: Path) -> None:
    """Write `savings.csv` from the rows of `cases.csv` and `places.csv` that save satellites."""
    stored = [row for table in ("cases", "places") for row in read_rows(folder / f"{table}.csv")]
    rows = [saving_row(row) for row in stored if int(row["saved_sats"]) > 0]
    write_rows(folder / "savings.csv", rows, ABOUT_SAVINGS)


def _write_other_way_round(folder: Path) -> None:
    """Write `other_way_round.csv`, next to the rows of `cases.csv`."""
    stored = {_key_of_row(row): row for row in read_rows(folder / "cases.csv")}
    rows = [
        other_way_row(question.name, question.region, question.track, stored[question.key])
        for question in questions()
        if (question.name, question.region.min_elevation_deg, str(question.track)) in WAYS_ROUND
    ]
    write_rows(folder / "other_way_round.csv", rows, ABOUT_OTHER_WAY)


def _answer(question: Question, folder: Path) -> None:
    """Search the answer to one question, unless the table has it, and write it."""
    path = folder / f"{question.table}.csv"
    rows = read_rows(path) if path.exists() else []
    if question.key in map(_key_of_row, rows):
        return
    started = time.monotonic()
    answer = answer_case(question.track, question.region, question.with_irregular)
    row = case_row(question.name, question.region, question.track, answer)
    if answer.irregular is not None:
        satellites_path = folder / f"{question.table}_irregular.csv"
        stored = read_rows(satellites_path) if satellites_path.exists() else []
        # A run that was stopped right here has left the satellites without their row.
        satellites = [satellite for satellite in stored if _key_of_row(satellite) != question.key]
        satellites += satellite_rows(question.name, question.region, answer)
        write_rows(satellites_path, satellites, ABOUT_SATELLITES)
    write_rows(path, [*rows, row], ABOUT_CASES)  # last, because a question with a row counts as answered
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
        "and goes on where it was stopped. Everything together takes some hours on one processor.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/regional_designs"),
        metavar="DIR",
        help="folder of the tables",
    )
    parser.add_argument("--table", choices=(*TABLES, *TABLES_FROM_THEM), help="make only this table")
    parser.add_argument("--region", metavar="NAME", help="only the rows of this name")
    parser.add_argument("--track", metavar="TURNS/DAYS", help="only this track, for example 13/1")
    return parser


if __name__ == "__main__":
    sys.exit(main())
