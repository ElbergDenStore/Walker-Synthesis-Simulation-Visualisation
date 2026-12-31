"""The command `walkersim synthesize nearest-miss`: the smaller design that comes closest to covering.

    walkersim synthesize nearest-miss runs/regional_delta --orbit-height-km 1000 --fewer-than 56 --output miss
    walkersim synthesize nearest-miss runs/delta runs/star --orbit-height-km 1000 --fewer-than 112

It answers "why not fewer?". Every design has a worst moment: the place and time at which its highest
satellite stands lowest, or the k-th highest, if the search wants k satellites in view. The nearest miss is
the design with fewer satellites whose worst moment is the least bad. nearest_miss_search.py finds it.

With `--output`, the folder gets

    nearest_miss.json    the design, its worst place and time, how low that satellite stood, and how long
                         somebody there waits until there are enough again
    Gap.png              that moment, seen from above the place
"""

import argparse
import json
import shlex
import sys
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from walkersim.config import SynthesisConfig
from walkersim.config.toml_files import load_config
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.coverage import simulate_service
from walkersim.geometry.satellite_view import earth_central_angle_deg
from walkersim.plotting.nearest_miss_search import nearest_miss_of
from walkersim.plotting.plain_words import rank_in_words
from walkersim.plotting.viewer_scene import Camera, FIELD_OF_VIEW_deg, ViewOptions
from walkersim.propagation import kepler_propagator
from walkersim.synthesis.candidates import design_of, zone_of
from walkersim.synthesis.evaluation import Rejection
from walkersim.synthesis.explain import simulation_of
from walkersim.synthesis.explanation import explain_design
from walkersim.users import Users, spiral_users

KM_PER_DEGREE = np.radians(1) * EARTH_RADIUS_EQUATOR_m / 1e3
LONGEST_WAIT_s = 3600
NUM_USERS_AROUND_GAP = 1500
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


def describe_miss(
    config: SynthesisConfig, orbit_height_m: float, candidate: np.void, gap: Rejection
) -> NearestMiss:
    """Return a design with its worst gap in numbers."""
    limit_deg, stood_deg = config.min_elevation_deg, gap.best_elevation_deg
    # From the place of the gap, the edge of the nearest footprint is as far as the satellite is too far away.
    radius_deg = earth_central_angle_deg(orbit_height_m, stood_deg) - earth_central_angle_deg(
        orbit_height_m, limit_deg
    )
    layout = {name: candidate[name].item() for name in candidate.dtype.names if name != "index"}
    return NearestMiss(
        kind=config.kind,
        orbit_height_km=orbit_height_m / 1e3,
        **layout,
        time_utc=f"{gap.time_utc:%Y-%m-%d %H:%M:%S}",
        latitude_deg=gap.latitude_deg,
        longitude_deg=gap.longitude_deg,
        min_satellites_in_view=config.min_satellites_in_view,
        elevation_is_of=f"the {rank_in_words(config.min_satellites_in_view)} satellite",
        best_elevation_deg=stood_deg,
        min_elevation_deg=limit_deg,
        gap_radius_km=float(radius_deg * KM_PER_DEGREE),
        wait_s=_wait_s(config, orbit_height_m, candidate, gap),
    )


def _wait_s(config: SynthesisConfig, orbit_height_m: float, candidate: np.void, gap: Rejection) -> int | None:
    """Return for how many seconds somebody at the place of a gap has fewer satellites than are needed; None
    from an hour on."""
    design, zone = design_of(config, orbit_height_m, candidate), zone_of(config)
    middle_s = (gap.time_utc - config.start_time_utc).total_seconds()
    seconds = np.arange(-LONGEST_WAIT_s, LONGEST_WAIT_s + 1)
    num_visible = simulate_service(
        kepler_propagator(design.orbits(zone), zone.start_time_utc, zone.earth_frame),
        np.array([gap.latitude_deg]),
        np.array([gap.longitude_deg]),
        middle_s + seconds,
        config.min_elevation_deg,
        num_threads=1,
    ).num_visible[0]
    is_covered = num_visible >= config.min_satellites_in_view
    covered_before, covered_after = (seconds[is_covered & side] for side in (seconds < 0, seconds > 0))
    if len(covered_before) == 0 or len(covered_after) == 0:
        return None
    wait_s = int(covered_after[0] - covered_before[-1] - 1)
    return max(wait_s, 1) if wait_s < LONGEST_WAIT_s else None


def draw_miss(
    config: SynthesisConfig,
    orbit_height_m: float,
    candidate: np.void,
    gap: Rejection,
    path: Path,
    *,
    command: str,
    notes: str,
    is_plain: bool,
) -> None:
    """Draw a design at its worst moment, from so far above the gap that the satellites around it show."""
    from walkersim.plotting.viewer import render_constellation  # takes a second, and only for the picture

    around = spiral_users(config.latitude_range_deg, config.longitude_range_deg, NUM_USERS_AROUND_GAP)
    simulation = simulation_of(config, orbit_height_m, candidate, gap)
    shown_rad = FOOTPRINTS_SHOWN * np.radians(
        earth_central_angle_deg(orbit_height_m, config.min_elevation_deg)
    )
    half_view_rad = np.radians(FIELD_OF_VIEW_deg / 2)
    ground_m = EARTH_RADIUS_EQUATOR_m * np.array([np.cos(shown_rad), np.sin(shown_rad)])
    render_constellation(
        simulation,
        path,
        command=command,
        options=ViewOptions(
            time_s=(gap.time_utc - simulation.start_time_utc).total_seconds(),
            users="covered",
            min_satellites_in_view=config.min_satellites_in_view,
            mark_center="The gap" if is_plain else "Worst Gap",
            plain_words=is_plain,
        ),
        camera=Camera(
            latitude_deg=gap.latitude_deg,
            longitude_deg=gap.longitude_deg,
            distance_m=float(ground_m[0] + ground_m[1] / np.tan(half_view_rad)),
        ),
        users=Users(
            np.append(around.latitude_deg, gap.latitude_deg),
            np.append(around.longitude_deg, gap.longitude_deg),
        ),
        notes=f"{notes}\nThe last user stands at that place, the others are spread over the region.",
    )


def main(arguments: Sequence[str] | None = None) -> int:
    """Run `walkersim synthesize nearest-miss` with the arguments after those words."""
    arguments = sys.argv[1:] if arguments is None else list(arguments)
    options = _parser().parse_args(arguments)
    try:
        configs = [load_config(folder / "config.toml") for folder in options.folders]
        if not all(isinstance(config, SynthesisConfig) for config in configs):
            raise ValueError("give the folders of searches, not of simulations")
        if len({(config.latitude_range_deg, config.min_elevation_deg) for config in configs}) > 1:
            raise ValueError("the searches are not of the same region")
        if len({config.min_satellites_in_view for config in configs}) > 1:
            raise ValueError("the searches do not want the same number of satellites in view")
        orbit_height_m = options.orbit_height_km * 1e3
        config, candidate = nearest_miss_of(configs, orbit_height_m, options.fewer_than)
        text, gap = explain_design(config, orbit_height_m, candidate)
        if gap is None:  # so shallow that the simulation cannot confirm it
            raise ValueError(f"the nearest miss is too close to tell from a design that covers. {text}")
    except (ValueError, OSError) as error:
        print(f"walkersim synthesize nearest-miss: {error}", file=sys.stderr)
        return 1
    print(f"Of the designs with fewer than {options.fewer_than} satellites, this one comes closest.\n{text}")
    if options.output is None:
        return 0

    options.output.mkdir(parents=True, exist_ok=True)
    miss = describe_miss(config, orbit_height_m, candidate, gap)
    numbers = options.output / "nearest_miss.json"
    numbers.write_text(json.dumps(asdict(miss), indent=2) + "\n", encoding="utf-8")
    command = shlex.join(["walkersim", "synthesize", "nearest-miss", *arguments])
    picture = options.output / "Gap.png"
    draw_miss(
        config, orbit_height_m, candidate, gap, picture, command=command, notes=text, is_plain=options.plain
    )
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
