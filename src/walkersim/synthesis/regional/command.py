"""The command `walkersim synthesize regional`: would a constellation for one region, on a ground track that
repeats, need fewer satellites than one for the whole band of its latitudes?

It makes the tables in `data/regional_designs/`, which docs/regional_designs.md explains:

- `cases.csv` for the regions of `cases.py`;
- `places.csv` for single places from the equator to 80 degrees of latitude;
- `widths.csv` for a piece of the parallel of 30 degrees that gets wider;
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
from walkersim.synthesis.regional.tables import ABOUT_CASES, ABOUT_SATELLITES, case_row, satellite_rows

TABLES = ("cases", "places", "widths")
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
    return 0


def _answer(question: Question, folder: Path) -> None:
    """Search the answer to one question, unless the table has it, and write it."""
    path = folder / f"{question.table}.csv"
    rows = read_rows(path) if path.exists() else []
    if question.key in map(_key_of_row, rows):
        return
    started = time.monotonic()
    answer = answer_case(question.track, question.region, question.with_irregular)
    row = case_row(question.name, question.region, question.track, answer)
    write_rows(path, [*rows, row], ABOUT_CASES)
    if answer.irregular is not None:
        path = folder / f"{question.table}_irregular.csv"
        satellites = read_rows(path) if path.exists() else []
        satellites += satellite_rows(question.name, question.region, answer)
        write_rows(path, satellites, ABOUT_SATELLITES)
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
    parser.add_argument("--table", choices=TABLES, help="make only this table")
    parser.add_argument("--region", metavar="NAME", help="only the rows of this name")
    parser.add_argument("--track", metavar="TURNS/DAYS", help="only this track, for example 13/1")
    return parser


if __name__ == "__main__":
    sys.exit(main())
