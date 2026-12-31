"""The command `walkersim synthesize nearest-miss`: the smaller design that comes closest to covering.

    walkersim synthesize nearest-miss runs/regional_delta --orbit-height-km 1000 --fewer-than 56 --output miss
    walkersim synthesize nearest-miss runs/delta runs/star --orbit-height-km 1000 --fewer-than 112

It answers "why not fewer?". Every design has a worst moment: the place and time at which its highest
satellite stands lowest, or the k-th highest, if the search wants k satellites in view. The nearest miss is
the design with fewer satellites whose worst moment is the least bad. After a grid search,
nearest_miss_search.py finds it among the designs of the grid; after a search without a grid
(`walkersim synthesize numerical`), it is the design with fewer satellites that guarantees the highest
elevation, among all there are (synthesis/best_elevation/search.py).

With `--output`, the folder gets

    nearest_miss.json    the design, its worst place and time, how low that satellite stood, and how long
                         somebody there waits until there are enough again
    Gap.png              that moment, seen from above the place
"""

import argparse
import json
import math
import shlex
import sys
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np

from walkersim.config import SmallestSearchConfig, SynthesisConfig
from walkersim.config.toml_files import load_config
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.coverage import simulate_service
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement
from walkersim.geometry.satellite_view import earth_central_angle_deg
from walkersim.plotting.nearest_miss_search import nearest_miss_of
from walkersim.plotting.plain_words import rank_in_words
from walkersim.plotting.viewer_scene import Camera, FIELD_OF_VIEW_deg, ViewOptions
from walkersim.propagation import kepler_propagator
from walkersim.synthesis.best_elevation.search import best_elevations
from walkersim.synthesis.candidates import design_of, zone_of
from walkersim.synthesis.evaluation import Rejection
from walkersim.synthesis.exact_gap import simulation_of_gap, users_around_gap
from walkersim.synthesis.explanation import explain_exactly
from walkersim.synthesis.smallest.command import family_of
from walkersim.synthesis.smallest.layouts import Family
from walkersim.synthesis.smallest.result_files import zone_of as zone_of_smallest

KM_PER_DEGREE = np.radians(1) * EARTH_RADIUS_EQUATOR_m / 1e3
LONGEST_WAIT_s = 3600
FIRST_LOWERING_deg = 1.0
"""How far below the wanted elevation the first look goes. Each further one goes twice as far."""
NUM_USERS_AROUND_GAP = 1500
Miss = tuple[Design, ZoneRequirement]
"""A design, and what it should cover and does not."""
FOOTPRINTS_SHOWN = 1.7
"""How far the picture reaches from the gap, in radii of a footprint."""


@dataclass(frozen=True)
class NearestMiss:
    """A design that is nearly enough, at its worst moment."""

    kind: str
    orbit_height_km: float
    num_sats: int
    num_planes: int
    sats_per_plane: int
    phasing: float
    inclination_deg: float
    time_utc: str
    latitude_deg: float
    longitude_deg: float
    min_satellites_in_view: int
    """How many satellites the search wants in view of every place at once."""
    elevation_is_of: str
    """The satellite that decides, for example "the second highest satellite" if two are needed."""
    best_elevation_deg: float
    """How high that satellite stood there. It should have been at `min_elevation_deg`."""
    min_elevation_deg: float
    gap_radius_km: float
    """Of the largest circle around that place in which nobody had as many satellites as are needed."""
    wait_s: int | None
    """How long somebody at that place has fewer than are needed; None if it is an hour or more."""


def describe_miss(design: Design, zone: ZoneRequirement, gap: Rejection) -> NearestMiss:
    """Return a design with its worst gap in numbers."""
    limit_deg, stood_deg = zone.min_elevation_deg, gap.best_elevation_deg
    # From the place of the gap, the edge of the nearest footprint is as far as the satellite is too far away.
    radius_deg = earth_central_angle_deg(design.orbit_height_m, stood_deg) - earth_central_angle_deg(
        design.orbit_height_m, limit_deg
    )
    return NearestMiss(
        kind=design.kind,
        orbit_height_km=design.orbit_height_m / 1e3,
        num_sats=design.num_planes * design.sats_per_plane,
        num_planes=design.num_planes,
        sats_per_plane=design.sats_per_plane,
        phasing=design.phasing,
        inclination_deg=design.inclination_deg,
        time_utc=f"{gap.time_utc:%Y-%m-%d %H:%M:%S}",
        latitude_deg=gap.latitude_deg,
        longitude_deg=gap.longitude_deg,
        min_satellites_in_view=zone.min_satellites_in_view,
        elevation_is_of=f"the {rank_in_words(zone.min_satellites_in_view)} satellite",
        best_elevation_deg=stood_deg,
        min_elevation_deg=limit_deg,
        gap_radius_km=float(radius_deg * KM_PER_DEGREE),
        wait_s=_wait_s(design, zone, gap),
    )


def _wait_s(design: Design, zone: ZoneRequirement, gap: Rejection) -> int | None:
    """Return for how many seconds somebody at the place of a gap has fewer satellites than are needed; None
    from an hour on."""
    seconds = np.arange(-LONGEST_WAIT_s, LONGEST_WAIT_s + 1)
    num_visible = simulate_service(
        kepler_propagator(design.orbits(zone), zone.start_time_utc, zone.earth_frame),
        np.array([gap.latitude_deg]),
        np.array([gap.longitude_deg]),
        gap.seconds_since_start + seconds,
        zone.min_elevation_deg,
        num_threads=1,
    ).num_visible[0]
    is_covered = num_visible >= zone.min_satellites_in_view
    covered_before, covered_after = (seconds[is_covered & side] for side in (seconds < 0, seconds > 0))
    if len(covered_before) == 0 or len(covered_after) == 0:
        return None
    wait_s = int(covered_after[0] - covered_before[-1] - 1)
    return max(wait_s, 1) if wait_s < LONGEST_WAIT_s else None


def draw_miss(
    design: Design,
    zone: ZoneRequirement,
    gap: Rejection,
    path: Path,
    *,
    command: str,
    notes: str,
    is_plain: bool,
) -> None:
    """Draw a design at its worst moment, from so far above the gap that the satellites around it show."""
    from walkersim.plotting.viewer import render_constellation  # takes a second, and only for the picture

    shown_rad = FOOTPRINTS_SHOWN * np.radians(
        earth_central_angle_deg(design.orbit_height_m, zone.min_elevation_deg)
    )
    half_view_rad = np.radians(FIELD_OF_VIEW_deg / 2)
    ground_m = EARTH_RADIUS_EQUATOR_m * np.array([np.cos(shown_rad), np.sin(shown_rad)])
    render_constellation(
        simulation_of_gap(design, zone, gap),
        path,
        command=command,
        options=ViewOptions(
            time_s=gap.seconds_since_start,
            users="covered",
            min_satellites_in_view=zone.min_satellites_in_view,
            mark_center="The gap" if is_plain else "Worst Gap",
            plain_words=is_plain,
        ),
        camera=Camera(
            latitude_deg=gap.latitude_deg,
            longitude_deg=gap.longitude_deg,
            distance_m=float(ground_m[0] + ground_m[1] / np.tan(half_view_rad)),
        ),
        users=users_around_gap(zone, gap, NUM_USERS_AROUND_GAP),
        notes=f"{notes}\nThe last user stands at that place, the others are spread over the region.",
    )


def closest_design(
    zone: ZoneRequirement, orbit_height_m: float, families: Sequence[Family], fewer_than: int
) -> Design:
    """Return the design of these families with fewer than `fewer_than` satellites that guarantees the highest
    elevation. It is looked for a little below the wanted one first, and then lower and lower."""
    lowering_deg = FIRST_LOWERING_deg
    limit_deg = zone.min_elevation_deg
    while limit_deg > 0 and fewer_than > 1:
        limit_deg = max(math.floor(100 * (zone.min_elevation_deg - lowering_deg)) / 100, 0.0)
        lowered = replace(zone, min_elevation_deg=limit_deg)
        answers = [best_elevations(lowered, orbit_height_m, one, fewer_than - 1) for one in families]
        if found := [answer.best for answer in answers if answer.best is not None]:
            best = max(found, key=lambda rated: rated.min_elevation_deg)
            return best.design.design()
        lowering_deg *= 2
    raise ValueError(f"no design with fewer than {fewer_than} satellites comes near to covering")


def nearest_miss_in(folders: Sequence[Path], orbit_height_m: float, fewer_than: int) -> Miss:
    """Return the nearest miss of the searches in these folders, and the region that it misses."""
    configs = [load_config(folder / "config.toml") for folder in folders]
    if len(configs) == 1 and isinstance(configs[0], SmallestSearchConfig):
        (config,) = configs
        zone = zone_of_smallest(config)
        families = [family_of(config, kind) for kind in config.kinds]
        return closest_design(zone, orbit_height_m, families, fewer_than), zone
    if not all(isinstance(config, SynthesisConfig) for config in configs):
        raise ValueError("give the folder of one search, or those of several grid searches")
    if len({(config.latitude_range_deg, config.min_elevation_deg) for config in configs}) > 1:
        raise ValueError("the searches are not of the same region")
    if len({config.min_satellites_in_view for config in configs}) > 1:
        raise ValueError("the searches do not want the same number of satellites in view")
    config, candidate = nearest_miss_of(configs, orbit_height_m, fewer_than)
    return design_of(config, orbit_height_m, candidate), zone_of(config)


def main(arguments: Sequence[str] | None = None) -> int:
    """Run `walkersim synthesize nearest-miss` with the arguments after those words."""
    arguments = sys.argv[1:] if arguments is None else list(arguments)
    options = _parser().parse_args(arguments)
    try:
        design, zone = nearest_miss_in(options.folders, options.orbit_height_km * 1e3, options.fewer_than)
        text, gap = explain_exactly(design, zone)
        if gap is None:  # so shallow that the simulation cannot confirm it
            raise ValueError(f"the nearest miss is too close to tell from a design that covers. {text}")
    except (ValueError, OSError) as error:
        print(f"walkersim synthesize nearest-miss: {error}", file=sys.stderr)
        return 1
    print(f"Of the designs with fewer than {options.fewer_than} satellites, this one comes closest.\n{text}")
    if options.output is None:
        return 0

    options.output.mkdir(parents=True, exist_ok=True)
    miss = describe_miss(design, zone, gap)
    numbers = options.output / "nearest_miss.json"
    numbers.write_text(json.dumps(asdict(miss), indent=2) + "\n", encoding="utf-8")
    command = shlex.join(["walkersim", "synthesize", "nearest-miss", *arguments])
    picture = options.output / "Gap.png"
    draw_miss(design, zone, gap, picture, command=command, notes=text, is_plain=options.plain)
    print(f"Wrote {numbers} and {picture}")
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="walkersim synthesize nearest-miss",
        description="Find the design with fewer satellites that comes closest to covering the region of a "
        "search, and say where and when it leaves a gap.",
    )
    parser.add_argument(
        "folders", type=Path, nargs="+", metavar="FOLDER", help="folder of a search (its config.toml)"
    )
    parser.add_argument("--orbit-height-km", type=float, required=True, metavar="KM")
    parser.add_argument(
        "--fewer-than",
        type=int,
        required=True,
        metavar="N",
        help="satellites of the smallest design that covers",
    )
    parser.add_argument("--output", type=Path, metavar="DIR", help="also write the numbers and a picture")
    parser.add_argument(
        "--plain", action="store_true", help="title and legend for people who do not work with satellites"
    )
    return parser
