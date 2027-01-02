"""The rows of the tables in `data/beyond_walker/`."""

import math
from collections.abc import Sequence

from walkersim._core import CircularOrbit
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.csv_table import Row
from walkersim.synthesis.beyond_walker.flown_check import uncovered_samples_of
from walkersim.synthesis.beyond_walker.irregular_bands import FromLower, WalkerStep
from walkersim.synthesis.beyond_walker.irregular_search import CopiesDesign
from walkersim.synthesis.beyond_walker.locked_room import Room
from walkersim.synthesis.beyond_walker.locked_search import LockedAnswer, LockedDesign
from walkersim.synthesis.beyond_walker.mixture_bound import MixtureBound
from walkersim.synthesis.beyond_walker.smallest_irregular import SmallestIrregular
from walkersim.synthesis.beyond_walker.split_band import Pair

ABOUT_MIXTURES = (
    "One band of latitudes at one height: fewer satellites are never enough, with one inclination for all "
    "and with any mixture of them."
)
ABOUT_SPLITS = (
    "Two shells that slip past each other in planes and in satellites share out a band at a border: the "
    "cheapest pair, and the cost that none goes below. Below 1 a pair would be worth it."
)
ABOUT_LOCKED_ROOM = (
    "One band and two tracks: an estimate, no limit, of the lowest cost of two locked shells that come as "
    "near to their bound as one shell does to its own."
)
ABOUT_SAVINGS = (
    "One irregular design: its planes, the band's minimum at its height and a little higher, and how much "
    "its lowest point with SGP4 is above the minimum elevation."
)
ABOUT_IRREGULAR = (
    "One region on one track: the smallest irregular design found, beside the smallest regular one and the "
    "band's minimum."
)
ABOUT_FROM_LOWER = (
    "One number of satellites for a band: from which height a Walker constellation of so many or fewer "
    "serves it, and from which an irregular one was found."
)
ABOUT_LOCKED = "One region and two tracks: the cheapest pair of locked shells found, or the best try."
ABOUT_SATELLITES = (
    "The satellites of one design, in degrees at the first moment: inclination, ascending node counted from "
    "Greenwich, and place along the orbit counted from the node."
)


def question_columns(name: str, region: Region) -> Row:
    """Return the columns that say what was asked, which begin every row."""
    return {
        "region": name,
        "south_deg": region.latitude_range_deg[0],
        "north_deg": region.latitude_range_deg[1],
        "min_elevation_deg": region.min_elevation_deg,
    }


def box_columns(region: Region) -> Row:
    """Return the longitudes of a region. Without them the nodes of a design say nothing about it."""
    west_deg, east_deg = region.longitude_range_deg
    return {"west_deg": west_deg, "east_deg": east_deg}


def mixture_row(name: str, region: Region, orbit_height_m: float, bound: MixtureBound) -> Row:
    """Return a row of `mixtures.csv`."""
    return {
        **question_columns(name, region),
        "orbit_height_km": orbit_height_m / 1e3,
        "one_inclination_at_least": round(bound.one_inclination, 1),
        "mixture_at_least": round(bound.mixed, 1),
        "mixture_pct_less": round(100 * (1 - bound.mixed / bound.one_inclination), 1),
    }


def split_row(name: str, region: Region, heights_m: tuple[float, float], whole: list[int], pair: Pair) -> Row:
    """Return a row of `splits.csv`."""
    return {
        **question_columns(name, region),
        "first_height_km": heights_m[0] / 1e3,
        "second_height_km": heights_m[1] / 1e3,
        "first_alone_sats": whole[0],
        "second_alone_sats": whole[1],
        "border_deg": pair.border_deg,
        "first_sats": pair.first.num_sats,
        "second_sats": pair.second.num_sats,
        "cost": round(pair.cost, 3),
        "cost_at_least_if_both_slip": math.floor(pair.at_least * 1e3) / 1e3,
        "is_proven": pair.is_proven,
    }


def locked_room_row(name: str, region: Region, room: Room) -> Row:
    """Return a row of `locked_room.csv`."""
    lower, higher = room.shells
    return {
        **question_columns(name, region),
        "lower_track": str(lower.track),
        "higher_track": str(higher.track),
        "estimated_cost": round(room.cost, 3),
        "lower_inclination_deg": lower.inclination_deg,
        "higher_inclination_deg": round(higher.inclination_deg, 1),
    }


def irregular_row(
    name: str,
    region: Region,
    track: RepeatingTrack,
    flies_west: bool,
    regular_sats: int,
    answer: SmallestIrregular,
) -> Row:
    """Return a row of `irregular.csv`."""
    design, (closest_sats, closest_deg) = answer.design, _closest(answer)
    if design is not None:
        region_is_open = uncovered_samples_of(
            design.orbits, [track.days_per_turn] * design.num_sats, track.turns, region
        )
        if region_is_open:
            raise ArithmeticError(f"the simulation sees a gap in {design.way}")
    return {
        **question_columns(name, region),
        **box_columns(region),
        "track": str(track),
        "flies": "west" if flies_west else "east",
        "fewer_than": regular_sats,
        "irregular_sats": design.num_sats if design else "",
        "band_sats": answer.band.num_sats,
        "lower_bound": math.ceil(answer.lower_bound),
        **_design_columns(design),
        "closest_other_sats": closest_sats,
        "closest_other_gap_deg": closest_deg,
    }


def from_lower_row(
    name: str, region: Region, num_sats: int, step: WalkerStep, lower_bound: float, found: FromLower | None
) -> Row:
    """Return a row of `band_from_lower.csv`."""
    design = found.design if found else None
    if design is not None and uncovered_samples_of(design.orbits, [1 / 13] * num_sats, 13, region):
        raise ArithmeticError(f"the simulation sees a gap in {design.way}")
    return {
        **question_columns(name, region),
        "num_sats": num_sats,
        "walker_from_km": round(step.from_height_m / 1e3, 1),
        "irregular_from_km": round(design.orbit_height_m / 1e3, 1) if design else "",
        "walker_sats_there": found.walker.num_sats if found else "",
        "lower_bound_there": round(lower_bound, 1),
        **_design_columns(design),
    }


def _design_columns(design: CopiesDesign | None) -> Row:
    """Return how an irregular design is made and what it has to spare."""
    return {
        "orbit_height_km": round(design.orbit_height_m / 1e3, 1) if design else "",
        "inclination_deg": round(design.way.inclination_deg, 3) if design else "",
        "num_copies": design.way.num_copies if design else "",
        "group": "/".join(map(str, design.way.group)) if design else "",
        "margin_deg": math.floor(design.margin_deg * 1e4) / 1e4 if design else "",
    }


def _closest(answer: SmallestIrregular) -> tuple[int | str, float | str]:
    """Return the number of satellites below the design that came closest to covering, and its gap."""
    below = {
        num_sats: gap_deg
        for num_sats, gap_deg in answer.gaps_deg.items()
        if math.isfinite(gap_deg) and (answer.design is None or num_sats < answer.design.num_sats)
    }
    if not below:
        return "", ""
    num_sats = max(below, key=below.get)
    return num_sats, round(-below[num_sats], 3)


def locked_row(
    name: str,
    region: Region,
    tracks: tuple[RepeatingTrack, RepeatingTrack],
    which: str,
    num_tries: int,
    answer: LockedAnswer,
) -> Row:
    """Return a row of `locked.csv`. `which` says whether both shells had to be used."""
    design = answer.design
    shares = design.shares if design else answer.closest[1] if answer.closest else None
    if design and _simulation_sees_gap(design, region):
        raise ArithmeticError(f"the simulation sees a gap in {design.shares}")
    lower, higher = design.pair.shells if design else (None, None)
    return {
        **question_columns(name, region),
        **box_columns(region),
        "lower_track": str(tracks[0]),
        "higher_track": str(tracks[1]),
        "which": which,
        "tries": num_tries,
        "covers": "yes" if design else "no",
        "cost": round(design.cost if design else answer.closest[2], 4) if shares else "",
        "sats_per_train": shares.sats_per_train if shares else "",
        "lower_sats": shares.sats_per_train * shares.num_trains[0] if shares else "",
        "higher_sats": shares.sats_per_train * shares.num_trains[1] if shares else "",
        "lower_alone_sats": design.pair.alone[0] if design else "",
        "higher_alone_sats": design.pair.alone[1] if design else "",
        "lower_inclination_deg": round(lower.inclination_deg, 4) if lower else "",
        "higher_inclination_deg": round(higher.inclination_deg, 4) if higher else "",
        "lower_height_km": round(lower.track.orbit_height_m(lower.inclination_deg) / 1e3, 1) if lower else "",
        "higher_height_km": round(higher.track.orbit_height_m(higher.inclination_deg) / 1e3, 1)
        if higher
        else "",
        "margin_or_gap_deg": round(design.margin_deg if design else answer.closest[0], 4) if shares else "",
    }


def _simulation_sees_gap(design: LockedDesign, region: Region) -> bool:
    lower, higher = design.pair.shells
    first = lower if design.shares.num_trains[0] else higher
    rates = [
        shell.track.days_per_turn
        for orbit in design.orbits
        for shell in (lower, higher)
        if abs(orbit.radius_m - shell.orbit_radius_m) < 1
    ]
    return uncovered_samples_of(design.orbits, rates, first.track.turns, region) > 0


def satellite_rows(key: Row, region: Region, orbits: Sequence[CircularOrbit]) -> list[Row]:
    """Return a row for each satellite of a design, which begins with the columns of its question."""
    return [
        {
            **key,
            **box_columns(region),
            "orbit_radius_m": round(orbit.radius_m, 3),
            "inclination_deg": round(math.degrees(orbit.inclination_rad), 9),
            "node_deg": round(math.degrees(orbit.ascending_node_rad), 9),
            "along_orbit_deg": round(math.degrees(orbit.argument_of_latitude_rad), 9),
        }
        for orbit in orbits
    ]


def orbit_of(satellite: dict[str, str]) -> CircularOrbit:
    """Return the orbit of a stored satellite, its node counted from Greenwich."""
    angles_deg = (satellite[name] for name in ("inclination_deg", "node_deg", "along_orbit_deg"))
    return CircularOrbit(float(satellite["orbit_radius_m"]), *map(math.radians, map(float, angles_deg)))
