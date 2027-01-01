"""The command `walkersim synthesize designs`: the designs that a search found, as they are stated.

    walkersim synthesize designs runs/regional_delta
    walkersim synthesize designs runs/regional_delta runs/star --smallest smallest.toml

A search stores its designs to many decimals. This command writes them so that a person can use them (D55):

    designs.csv              one row per orbit height, with the inclination rounded as far as the design still
                             covers, and the margin of exactly the rounded design
    designs/1000km.toml      the same design as a configuration for `walkersim simulate` and `walkersim view`:
                             users all over the region, followed for a day
    smallest_design.toml     a copy of the one with the fewest satellites; of several, the lowest orbit

The files go into the folder of the search. An orbit height at which nothing covers has no row and no file.
With `--smallest FILE`, the smallest design of all the searches given is written there as well.

A constellation serves a strip south of the equator exactly as the same strip north of it
(`geometry/northern_image.py`). With `--side south` or `--side both`, that is where the users of the
simulations stand.
"""

import argparse
import csv
import sys
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import get_args

from walkersim.angle_text import full_angle
from walkersim.config import SimulationConfig, SynthesisConfig, UserConfig, save_config
from walkersim.config.result_folder import SEARCH, OtherContentError, check_folder
from walkersim.exact_coverage.exact_check import Design
from walkersim.plotting.plain_words import at_least_in_view
from walkersim.plotting.stated_design import as_printed
from walkersim.synthesis.candidates import design_of, zone_of
from walkersim.synthesis.exact_gap import constellation_of_design
from walkersim.synthesis.sides import Side, region_on_side
from walkersim.synthesis.smallest.layouts import FreeStar
from walkersim.synthesis.smallest.result_files import DURATION_S, NUM_USERS, SAMPLE_TIME_S
from walkersim.synthesis.sweep_files import AltitudeResult, SweepResult, read_sweep, write_atomically


@dataclass(frozen=True)
class StatedDesign:
    """One row of designs.csv."""

    orbit_height_km: float
    kind: str
    num_sats: int
    num_planes: int
    sats_per_plane: int
    phasing: float
    inclination_deg: str
    """As text, because its number of decimals is part of the statement."""
    margin_deg: float | None
    """Proven margin of the design with this inclination. None after a sampled search."""
    min_satellites_in_view: int = 1
    """How many satellites the design keeps in view of every place at once."""
    plane_spacing_deg: float | None = None
    """Between the planes of a Star of a search that tried several distances (`seam_ratio`). None for a Delta
    and for a Star with the distance of the street-of-coverage formula."""


def state_design(config: SynthesisConfig, altitude: AltitudeResult) -> StatedDesign | None:
    """Return the design found at one orbit height as it is stated, or None if nothing covers there."""
    found = altitude.selected
    if found is None:
        return None
    inclination, margin_deg = full_angle(found.inclination_deg), None
    design = design_of(config, altitude.orbit_height_km * 1e3, asdict(found))
    if config.verification == "exact":
        printed = as_printed(design, zone_of(config))
        inclination, margin_deg = printed.inclination, printed.verdict.margin_lower_bound_deg
    return StatedDesign(
        orbit_height_km=altitude.orbit_height_km,
        kind=config.kind,
        num_sats=found.num_sats,
        num_planes=found.num_planes,
        sats_per_plane=found.sats_per_plane,
        phasing=found.phasing,
        inclination_deg=inclination,
        margin_deg=margin_deg,
        min_satellites_in_view=config.min_satellites_in_view,
        plane_spacing_deg=design.plane_spacing_deg if isinstance(design, FreeStar) else None,
    )


def simulation_of_design(
    config: SynthesisConfig, stated: StatedDesign, side: Side | None = None
) -> SimulationConfig:
    """Return a day with a stated design, seen by users all over the region of the search, or of the same
    region on another `side` of the equator."""
    latitude_range_deg, without_users = region_on_side(config.latitude_range_deg, side)
    return SimulationConfig(
        start_time_utc=config.start_time_utc,
        duration_s=DURATION_S,
        sample_time_s=SAMPLE_TIME_S,
        min_elevation_deg=config.min_elevation_deg,
        latitude_range_deg=latitude_range_deg,
        constellation=constellation_of_design(_design_as_stated(stated), zone_of(config)),
        users=UserConfig(
            kind="spiral",
            num_ues=NUM_USERS,
            longitude_range_deg=config.longitude_range_deg,
            excluded_boxes=without_users,
        ),
        propagator=config.propagator,
        earth_frame=config.earth_frame,
        backhaul=config.backhaul,
    )


def _design_as_stated(stated: StatedDesign) -> Design:
    numbers = {name: getattr(stated, name) for name in ("kind", "num_planes", "sats_per_plane", "phasing")}
    numbers |= {
        "orbit_height_m": stated.orbit_height_km * 1e3,
        "inclination_deg": float(stated.inclination_deg),
    }
    if stated.plane_spacing_deg is None:
        return Design(**numbers)
    return FreeStar(**numbers, plane_spacing_deg=stated.plane_spacing_deg)


def write_designs(search: SweepResult, side: Side | None = None) -> list[StatedDesign]:
    """Write the files described above into the folder of a search. Return the designs, lowest orbit first."""
    stated = [state_design(search.config, altitude) for altitude in reversed(search.altitudes)]
    designs = [design for design in stated if design is not None]
    if not designs:
        return []
    with open(search.folder / "designs.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, list(asdict(designs[0])), lineterminator="\n")
        writer.writeheader()
        writer.writerows(asdict(design) for design in designs)

    (search.folder / "designs").mkdir(exist_ok=True)
    for design in designs:
        simulation = simulation_of_design(search.config, design, side)
        save_config(simulation, search.folder / "designs" / f"{design.orbit_height_km:g}km.toml")
    smallest = simulation_of_design(search.config, smallest_of(designs), side)
    save_config(smallest, search.folder / "smallest_design.toml")
    return designs


def smallest_of(designs: Iterable[StatedDesign]) -> StatedDesign | None:
    """Return the design with the fewest satellites, or None if there is none. Of several, the first."""
    return min(designs, key=lambda design: design.num_sats, default=None)


def read_stated_designs(folder: Path | str) -> list[StatedDesign]:
    """Read the designs.csv in the folder of a search, lowest orbit first; none if there is no such file."""
    path = Path(folder) / "designs.csv"
    if not path.is_file():
        return []
    with open(path, newline="", encoding="utf-8") as file:
        return [
            StatedDesign(
                orbit_height_km=float(row["orbit_height_km"]),
                kind=row["kind"],
                num_sats=int(row["num_sats"]),
                num_planes=int(row["num_planes"]),
                sats_per_plane=int(row["sats_per_plane"]),
                phasing=float(row["phasing"]),
                inclination_deg=row["inclination_deg"],
                margin_deg=float(row["margin_deg"]) if row["margin_deg"] else None,
                min_satellites_in_view=int(row.get("min_satellites_in_view", 1)),
                plane_spacing_deg=float(row["plane_spacing_deg"]) if row.get("plane_spacing_deg") else None,
            )
            for row in csv.DictReader(file)
        ]


def main(arguments: Sequence[str] | None = None) -> int:
    """Run `walkersim synthesize designs` with the arguments after those words."""
    parser = argparse.ArgumentParser(
        prog="walkersim synthesize designs",
        description="State the designs that a search found, with inclinations rounded so that they still "
        "cover, and write each as a configuration to simulate or view. Nothing is searched again.",
    )
    parser.add_argument(
        "folders", type=Path, nargs="+", metavar="DIR", help="folder of a search, finished or not"
    )
    parser.add_argument(
        "--smallest",
        type=Path,
        metavar="FILE",
        help="also write the smallest design of all these searches, as a configuration",
    )
    parser.add_argument(
        "--side",
        choices=get_args(Side),
        help="put the users of the simulations into the same strip south of the equator, or on both sides of "
        "it, where the constellation serves them just as well (default: the region of the search)",
    )
    options = parser.parse_args(arguments)
    try:
        for folder in options.folders:
            check_folder(folder, SEARCH)
        searches = [read_sweep(folder) for folder in options.folders]
        if options.side and any(search.config.backhaul for search in searches):
            raise ValueError("--side does not go with ground stations, which are not the same on both sides")
        designs_of = [write_designs(search, options.side) for search in searches]
        if options.smallest and any(designs_of):
            _write_smallest(options.smallest, searches, designs_of, options.side)
    except OtherContentError as error:
        print(
            f"walkersim synthesize designs: {error}. Give the folder of a search, which "
            "walkersim synthesize grid writes",
            file=sys.stderr,
        )
        return 1
    except (ValueError, OSError) as error:
        print(f"walkersim synthesize designs: {error}", file=sys.stderr)
        return 1
    for folder, designs in zip(options.folders, designs_of, strict=True):
        _print_designs(folder, designs)
    return 0


def _write_smallest(
    path: Path,
    searches: Sequence[SweepResult],
    designs_of: Sequence[Sequence[StatedDesign]],
    side: Side | None,
) -> None:
    """Write the smallest design of several searches. Of equally small ones, that of the first search."""
    smallest = smallest_of(design for designs in designs_of for design in designs)
    search = next(search for search, own in zip(searches, designs_of, strict=True) if smallest in own)
    simulation = simulation_of_design(search.config, smallest, side)
    write_atomically(path, lambda temporary: save_config(simulation, temporary))


def _spacing_text(design: StatedDesign) -> str:
    """Return ", planes 31.6 degrees apart" for a Star whose search chose the distance, or nothing."""
    if design.plane_spacing_deg is None or design.num_planes == 1:
        return ""
    return f", planes {full_angle(design.plane_spacing_deg)} degrees apart"


def _requirement_text(design: StatedDesign) -> str:
    """Return what a design does beyond ordinary coverage: ", at least 2 satellites in view", or nothing."""
    needed = design.min_satellites_in_view
    return "" if needed == 1 else f", {at_least_in_view(needed)}"


def _print_designs(folder: Path, designs: Sequence[StatedDesign]) -> None:
    if not designs:
        print(f"The search in {folder} found no design that covers the region.")
        return
    for design in designs:
        print(
            f"{design.orbit_height_km:g} km: {design.num_sats} satellites, Walker {design.kind.capitalize()} "
            f"{design.num_sats}/{design.num_planes}/{design.phasing:g} at {design.inclination_deg} degrees"
            f"{_spacing_text(design)}{_requirement_text(design)}"
        )
    print(f"Wrote {folder / 'designs.csv'} and the simulations in {folder / 'designs'}")
