"""The questions of docs/regional_beyond_walker.md, each of which becomes one row of a table:

- `mixtures`: what several inclinations could save at best;
- `splits`: two shells that are not in step share out a band;
- `locked_room`: what two shells in step could save at best;
- `irregular`: irregular designs for regions on repeating tracks;
- `locked`: two shells in step with each other and with the Earth;
- `band_from_lower`: irregular designs for whole bands;
- `savings`: what the designs found are worth.
"""

from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from typing import NamedTuple

import numpy as np

from walkersim._core import CircularOrbit
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.csv_table import Row, read_rows
from walkersim.synthesis.beyond_walker import tables as rows
from walkersim.synthesis.beyond_walker.irregular_bands import WalkerStep, irregular_from_lower, walker_steps
from walkersim.synthesis.beyond_walker.locked_room import best_room
from walkersim.synthesis.beyond_walker.locked_search import LockedSearch, locked_pairs
from walkersim.synthesis.beyond_walker.mixture_bound import mixture_bound
from walkersim.synthesis.beyond_walker.savings import saving_row
from walkersim.synthesis.beyond_walker.smallest_irregular import smallest_for_region
from walkersim.synthesis.beyond_walker.split_band import BandParts, cheapest_pair
from walkersim.synthesis.regional.cases import region_named
from walkersim.synthesis.regional.savings import band_above_90_deg

P55, P35, DENMARK = "One place at 55° north", "One place at 35° north", "Denmark"
GREENLAND, NORDIC, NEW_ZEALAND = "Greenland", "Nordic countries to the Pole", "New Zealand"
BANDS = (GREENLAND, NORDIC, "The paper's region", NEW_ZEALAND, DENMARK, "Uganda", "Indonesia")
MIN_ELEVATIONS_deg = (20.0, 25.0)

HEIGHTS_OF_MIXTURES_m = (500e3, 1200e3)
SPLITS = (
    (25.0, (GREENLAND, NORDIC, NEW_ZEALAND, DENMARK), ((1200e3, 1200e3), (900e3, 1200e3), (1200e3, 900e3))),
    (20.0, (GREENLAND, NEW_ZEALAND, NORDIC), ((500e3, 500e3),)),
)
"""Minimum elevation, bands, and heights of the shell nearer to the equator and of the other one."""
IRREGULAR = ((13, 25.0), (12, 20.0), (15, 25.0), (13, 20.0), (15, 20.0))
"""Turns per day and minimum elevation."""
REGIONS_OF_IRREGULAR = {12: (P55, P35, DENMARK, NEW_ZEALAND), 13: (P55, P35, DENMARK, NEW_ZEALAND),
                        15: (P55, P35, DENMARK)}  # fmt: skip
"""By turns per day. New Zealand takes some 200 satellites on 15 turns, and each size some ten minutes."""
ALSO_WESTWARD = ((DENMARK, 25.0, 13),)
"""Looked at above 90 degrees as well, below the band's minimum there."""
FROM_LOWER = ((P55, 20.0, 1200e3), (P35, 20.0, 1200e3), (DENMARK, 25.0, 1500e3))
"""Region, minimum elevation, and the lowest height."""
HIGHEST_FROM_LOWER_m = 2000e3
CHILE = "Chile"
OTHER_REGIONS = {CHILE: ((-55.9, -17.5), (-75.8, -66.4))}
"""Beside those of `cases.py`: the box of Chile without its islands in the Pacific (Natural Earth). It is
narrow and spans many latitudes, which is where two shells could help most."""
TURNS_OF_LOCKED = ((15, 14), (15, 13), (14, 13), (14, 12), (13, 12))
LOCKED = ((CHILE, 14, 12), (NEW_ZEALAND, 15, 14))
"""Region, and turns per day of the lower and of the higher shell. For 20 degrees."""
INCLINATIONS_OF_LOCKED_deg = (50.0, 60.0)
"""Of the lower shell, in whole degrees: around the best ones of a mixture."""
NUM_TRIES_LOCKED = 1000
FOLDER = Path("data/beyond_walker")
REGULAR_DESIGNS = Path("data/regional_designs/cases.csv")

Report = Callable[[str], None]


class Answer(NamedTuple):
    """A row, and the satellites of its design."""

    row: Row
    orbits: Sequence[CircularOrbit] = ()
    region: Region | None = None
    """What the satellites serve, if there are any."""


class Question(NamedTuple):
    """One row of a table, known by the columns in `key`."""

    table: str
    about: str
    key: Row
    answer: Callable[[Report], Answer]


def box_named(name: str, min_elevation_deg: float) -> Region:
    """Return a region of `cases.py` or of `OTHER_REGIONS`."""
    if name in OTHER_REGIONS:
        return Region(*OTHER_REGIONS[name], min_elevation_deg)
    return region_named(name, min_elevation_deg)


def band_named(name: str, min_elevation_deg: float) -> Region:
    """Return all longitudes of the latitudes of a region. A band in the south or on both sides of the
    equator is given by its distance from the equator, which is all that matters for a Walker constellation.
    """
    south_deg, north_deg = box_named(name, min_elevation_deg).latitude_range_deg
    edges = sorted((abs(south_deg), abs(north_deg)))
    latitudes_deg = (0.0, edges[1]) if south_deg < 0 < north_deg else (edges[0], edges[1])
    return Region(latitudes_deg, (0.0, 360.0), min_elevation_deg)


def mixtures() -> Iterator[Question]:
    """What several inclinations could save at best."""
    for name in BANDS:
        for min_elevation_deg in MIN_ELEVATIONS_deg:
            for height_m in HEIGHTS_OF_MIXTURES_m:
                yield _mixture(name, min_elevation_deg, height_m)


def _mixture(name: str, min_elevation_deg: float, height_m: float) -> Question:
    band = band_named(name, min_elevation_deg)

    def answer(_: Report) -> Answer:
        return Answer(rows.mixture_row(name, band, height_m, mixture_bound(band, height_m)))

    key = {"region": name, "min_elevation_deg": min_elevation_deg, "orbit_height_km": height_m / 1e3}
    return Question("mixtures", rows.ABOUT_MIXTURES, key, answer)


def splits() -> Iterator[Question]:
    """Two shells that are not in step share out a band."""
    for min_elevation_deg, names, pairs_of_heights_m in SPLITS:
        for name in names:
            for heights_m in pairs_of_heights_m:
                yield _split(name, min_elevation_deg, heights_m)


def _split(name: str, min_elevation_deg: float, heights_m: tuple[float, float]) -> Question:
    band = band_named(name, min_elevation_deg)

    def answer(_: Report) -> Answer:
        parts = BandParts(band.latitude_range_deg, min_elevation_deg)
        pair = cheapest_pair(parts, *heights_m)
        whole = [parts.minimum(*band.latitude_range_deg, height_m).num_sats for height_m in heights_m]
        return Answer(rows.split_row(name, band, heights_m, whole, pair))

    key = {
        "region": name,
        "min_elevation_deg": min_elevation_deg,
        "first_height_km": heights_m[0] / 1e3,
        "second_height_km": heights_m[1] / 1e3,
    }
    return Question("splits", rows.ABOUT_SPLITS, key, answer)


def irregular() -> Iterator[Question]:
    """Irregular designs for regions on repeating tracks, flown the way round of the best regular design."""
    for turns, min_elevation_deg in IRREGULAR:
        for name in REGIONS_OF_IRREGULAR[turns]:
            track = RepeatingTrack(turns)
            regular_sats, flies_west = _smallest_regular(name, min_elevation_deg, track)
            yield _irregular(name, min_elevation_deg, track, flies_west, regular_sats)
    for name, min_elevation_deg, turns in ALSO_WESTWARD:
        track = RepeatingTrack(turns)
        of_band = band_above_90_deg(track, region_named(name, min_elevation_deg))[1].num_sats
        yield _irregular(name, min_elevation_deg, track, True, of_band)


def _smallest_regular(name: str, min_elevation_deg: float, track: RepeatingTrack) -> tuple[int, bool]:
    """Return the satellites of the design in `data/regional_designs/`, and whether it flies westward."""
    for row in read_rows(REGULAR_DESIGNS):
        if (row["region"], float(row["min_elevation_deg"]), row["track"]) == (
            name,
            min_elevation_deg,
            str(track),
        ):
            return int(row["regional_sats"]), float(row["inclination_deg"]) > 90
    raise ValueError(f"{REGULAR_DESIGNS} has no row for {name}, {min_elevation_deg} degrees, {track}")


def _irregular(
    name: str, min_elevation_deg: float, track: RepeatingTrack, flies_west: bool, regular_sats: int
) -> Question:
    region = region_named(name, min_elevation_deg)

    def answer(report: Report) -> Answer:
        found = smallest_for_region(track, region, regular_sats, flies_west, report)
        row = rows.irregular_row(name, region, track, flies_west, regular_sats, found)
        return Answer(row, found.design.orbits if found.design else (), region)

    flies = "west" if flies_west else "east"
    key = {"region": name, "min_elevation_deg": min_elevation_deg, "track": str(track), "flies": flies}
    return Question("irregular", rows.ABOUT_IRREGULAR, key, answer)


def locked_room() -> Iterator[Question]:
    """What two locked shells could save at best."""
    for name in (CHILE, NEW_ZEALAND, GREENLAND, NORDIC, DENMARK):
        for min_elevation_deg in MIN_ELEVATIONS_deg:
            for lower, higher in TURNS_OF_LOCKED:
                yield _locked_room(name, min_elevation_deg, RepeatingTrack(lower), RepeatingTrack(higher))


def _locked_room(
    name: str, min_elevation_deg: float, lower: RepeatingTrack, higher: RepeatingTrack
) -> Question:
    band = band_named(name, min_elevation_deg)

    def answer(_: Report) -> Answer:
        room = best_room(band, lower, higher)
        if room is None:
            raise ArithmeticError(f"no locked pair on {lower} and {higher} reaches all of {name}")
        return Answer(rows.locked_room_row(name, band, room))

    key = {
        "region": name,
        "min_elevation_deg": min_elevation_deg,
        "lower_track": str(lower),
        "higher_track": str(higher),
    }
    return Question("locked_room", rows.ABOUT_LOCKED_ROOM, key, answer)


def locked() -> Iterator[Question]:
    """Two shells in step with each other and with the Earth, and each of them alone with the same search."""
    for name, lower, higher in LOCKED:
        for which in ("both", "lower only", "higher only"):
            yield _locked(name, MIN_ELEVATIONS_deg[0], (RepeatingTrack(lower), RepeatingTrack(higher)), which)


def _locked(
    name: str, min_elevation_deg: float, tracks: tuple[RepeatingTrack, RepeatingTrack], which: str
) -> Question:
    region = box_named(name, min_elevation_deg)
    is_allowed = {
        "both": lambda shares: min(shares.num_trains) > 0,
        "lower only": lambda shares: shares.num_trains[1] == 0,
        "higher only": lambda shares: shares.num_trains[0] == 0,
    }[which]

    def answer(report: Report) -> Answer:
        first_deg, last_deg = INCLINATIONS_OF_LOCKED_deg
        pairs = locked_pairs(*tracks, region, np.arange(first_deg, last_deg + 1).tolist())
        found = LockedSearch(region, pairs, report).search(is_allowed, NUM_TRIES_LOCKED)
        row = rows.locked_row(name, region, tracks, which, NUM_TRIES_LOCKED, found)
        return Answer(row, found.design.orbits if found.design else (), region)

    key = {
        "region": name,
        "min_elevation_deg": min_elevation_deg,
        "lower_track": str(tracks[0]),
        "higher_track": str(tracks[1]),
        "which": which,
    }
    return Question("locked", rows.ABOUT_LOCKED, key, answer)


def band_from_lower() -> Iterator[Question]:
    """Irregular designs for whole bands. It takes a minute or two to find the numbers of satellites that are
    worth asking about for each band."""
    for name, min_elevation_deg, lowest_m in FROM_LOWER:
        band = band_named(name, min_elevation_deg)
        for step in walker_steps(band, lowest_m, HIGHEST_FROM_LOWER_m):
            for num_sats in range(step.below.num_sats - 1, step.at.num_sats - 1, -1):
                yield _from_lower(name, band, num_sats, step)


def _from_lower(name: str, band: Region, num_sats: int, step: WalkerStep) -> Question:
    def answer(report: Report) -> Answer:
        found = irregular_from_lower(band, num_sats, step.below_height_m, report)
        height_m = found.design.orbit_height_m if found else step.below_height_m
        bound = mixture_bound(band, height_m).one_inclination
        row = rows.from_lower_row(name, band, num_sats, step, bound, found)
        return Answer(row, found.design.orbits if found else (), band)

    key = {"region": name, "min_elevation_deg": band.min_elevation_deg, "num_sats": num_sats}
    return Question("band_from_lower", rows.ABOUT_FROM_LOWER, key, answer)


def savings() -> Iterator[Question]:
    """What each design found is worth. Asked last, from the stored satellites."""
    for table, track_column in (("irregular", "track"), ("locked", "lower_track")):
        designs: dict[tuple[str, float, str], list[dict[str, str]]] = {}
        for row in read_rows(FOLDER / f"{table}_satellites.csv"):
            key = row["region"], float(row["min_elevation_deg"]), row[track_column]
            designs.setdefault(key, []).append(row)
        for (name, min_elevation_deg, track), satellites in designs.items():
            yield _saving(name, min_elevation_deg, track, [rows.orbit_of(row) for row in satellites])


def _saving(name: str, min_elevation_deg: float, track: str, orbits: Sequence[CircularOrbit]) -> Question:
    def answer(_: Report) -> Answer:
        return Answer(saving_row(name, box_named(name, min_elevation_deg), track, orbits))

    key = {"region": name, "min_elevation_deg": min_elevation_deg, "track": track}
    return Question("savings", rows.ABOUT_SAVINGS, key, answer)


TABLES: dict[str, Callable[[], Iterator[Question]]] = {
    "mixtures": mixtures,
    "splits": splits,
    "irregular": irregular,
    "locked_room": locked_room,
    "locked": locked,
    "band_from_lower": band_from_lower,
    "savings": savings,
}
