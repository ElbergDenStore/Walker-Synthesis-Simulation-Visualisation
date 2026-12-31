"""The command `walkersim synthesize nearest-miss`: the smaller design that comes closest to covering.

    walkersim synthesize nearest-miss runs/regional_delta --orbit-height-km 1000 --fewer-than 56 --output miss
    walkersim synthesize nearest-miss runs/delta runs/star --orbit-height-km 1000 --fewer-than 112

It answers "why not fewer?". Every design has a worst moment: the place and time at which its highest
satellite stands lowest. The nearest miss is the design with fewer satellites whose worst moment is the least
bad. The files of a search cannot say which that is: they hold some gap of each design, not its worst one.

With `--output`, the folder gets

    nearest_miss.json    the design, its worst place and time, how low the highest satellite stood, and how
                         long somebody there waits for the next one
    Gap.png              that moment, seen from above the place
"""

import argparse
import heapq
import json
import shlex
import sys
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from walkersim import _core
from walkersim.config import SynthesisConfig
from walkersim.config.toml_files import load_config
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.coverage import simulate_service
from walkersim.exact_coverage.exact_check import Design, ExactVerdict, check_exactly, find_gap
from walkersim.geometry.satellite_view import earth_central_angle_deg
from walkersim.plotting.viewer_scene import Camera, FIELD_OF_VIEW_deg, ViewOptions
from walkersim.propagation import earth_frame_at, kepler_propagator
from walkersim.synthesis.candidates import candidate_grid, design_of, zone_of
from walkersim.synthesis.evaluation import Rejection
from walkersim.synthesis.explain import simulation_of
from walkersim.synthesis.explanation import explain_design
from walkersim.synthesis.layout_evaluation import layouts_of
from walkersim.users import Users, spiral_users

TOLERANCE_deg = 0.05
"""How well the worst moments are known when designs are compared: about 5 km on the ground."""
FIRST_LOOKS = 3
"""Places at which every layout is looked at before the worst moments are worked out."""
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
    best_elevation_deg: float
    """How high the highest satellite stood there. It should have been at `min_elevation_deg`."""
    min_elevation_deg: float
    gap_radius_km: float
    """Of the largest circle around that place in which nobody had a satellite."""
    wait_s: int | None
    """How long somebody at that place is without a satellite; None if it is an hour or more."""


class _Layout:
    """Designs that differ in their inclination only, and what is known of how bad their worst moments are."""

    def __init__(self, config: SynthesisConfig, orbit_height_m: float, candidates: np.ndarray) -> None:
        self.config, self.orbit_height_m, self.candidates = config, orbit_height_m, candidates
        self.at_most_deg = np.full(len(candidates), np.inf)
        """`[candidate]` The highest satellite stands no higher than this at the worst moment."""

    @property
    def promise_deg(self) -> float:
        """The most that can be hoped for from any design that has not been worked out yet."""
        return float(self.at_most_deg.max())

    def most_promising(self) -> np.void:
        """Return the design that may have the least bad worst moment."""
        return self.candidates[int(self.at_most_deg.argmax())]

    def look_at(self, design: Design, moment: ExactVerdict) -> None:
        """Learn from one place and time what it means for all inclinations of the layout."""
        elevations_deg = _core.best_elevations_deg(
            design.orbits(zone_of(self.config)),
            np.radians(self.candidates["inclination_deg"]),
            earth_frame_at(self.config.start_time_utc, self.config.earth_frame),
            moment.latitude_deg,
            moment.longitude_deg,
            moment.seconds_since_start,
        )
        self.at_most_deg = np.minimum(self.at_most_deg, elevations_deg)

    def cross_out(self, candidate: np.void) -> None:
        """Take a design off the list, because its worst moment is known."""
        self.at_most_deg[self.candidates["index"] == candidate["index"]] = -np.inf


def find_nearest_miss(
    config: SynthesisConfig, orbit_height_m: float, fewer_than: int
) -> tuple[np.void, ExactVerdict]:
    """Return the design with fewer than `fewer_than` satellites whose worst moment is the least bad.

    One look at any place and time tells how high a design's highest satellite stands at most at its worst
    moment. So the designs are taken in the order of what they still promise, and each is worked out exactly.
    When nothing left promises more than the best one found, that one is it. This takes a second or a few,
    because of many thousands of designs only some dozens have to be worked out.
    """
    if config.verification != "exact":
        raise ValueError('the nearest miss is known only for a search with verification = "exact"')
    grid = candidate_grid(config)
    grid = grid[(grid["num_sats"] < fewer_than) & (grid["num_sats"] >= config.min_num_sats)]
    if len(grid) == 0:
        raise ValueError(f"the search has no design with fewer than {fewer_than} satellites")
    layouts = [_Layout(config, orbit_height_m, candidates) for candidates in layouts_of(config, grid)]
    zone = zone_of(config)
    for layout in layouts:
        for _ in range(FIRST_LOOKS):
            design = design_of(config, orbit_height_m, layout.most_promising())
            layout.look_at(design, find_gap(design, zone, TOLERANCE_deg))

    best, best_verdict = None, None
    queue = [(-layout.promise_deg, number) for number, layout in enumerate(layouts)]
    heapq.heapify(queue)
    while queue and (best_verdict is None or -queue[0][0] > best_verdict.best_elevation_deg):
        _, number = heapq.heappop(queue)
        layout = layouts[number]
        candidate = layout.most_promising()
        design = design_of(config, orbit_height_m, candidate)
        verdict = check_exactly(design, zone, TOLERANCE_deg)
        is_miss = verdict.has_gap
        if is_miss and (best_verdict is None or verdict.best_elevation_deg > best_verdict.best_elevation_deg):
            best, best_verdict = candidate, verdict
        layout.look_at(design, verdict)
        layout.cross_out(candidate)
        if np.isfinite(layout.promise_deg):
            heapq.heappush(queue, (-layout.promise_deg, number))
    if best is None:
        raise ValueError(f"every design with fewer than {fewer_than} satellites covers the region")
    return best, best_verdict


def nearest_miss_of(
    configs: Sequence[SynthesisConfig], orbit_height_m: float, fewer_than: int
) -> tuple[SynthesisConfig, np.void]:
    """Return the nearest miss of several searches of one region, and the search that it belongs to."""
    found, problems = [], []
    for config in configs:
        try:
            candidate, verdict = find_nearest_miss(config, orbit_height_m, fewer_than)
            found.append((verdict.best_elevation_deg, config, candidate))
        except ValueError as problem:  # one of them may have no design that is so small
            problems.append(str(problem))
    if not found:
        raise ValueError("; ".join(problems))
    _, config, candidate = max(found, key=lambda one: one[0])
    return config, candidate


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
        best_elevation_deg=stood_deg,
        min_elevation_deg=limit_deg,
        gap_radius_km=float(radius_deg * KM_PER_DEGREE),
        wait_s=_wait_s(config, orbit_height_m, candidate, gap),
    )


def _wait_s(config: SynthesisConfig, orbit_height_m: float, candidate: np.void, gap: Rejection) -> int | None:
    """Return for how many seconds nobody at the place of a gap has a satellite; None from an hour on."""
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
    covered_before, covered_after = (seconds[(num_visible > 0) & side] for side in (seconds < 0, seconds > 0))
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
