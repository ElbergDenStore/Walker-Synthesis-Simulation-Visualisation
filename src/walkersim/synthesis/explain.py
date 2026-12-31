"""The command `walkersim synthesize explain`: why one design does or does not cover the region.

    walkersim synthesize explain runs/regional_delta --orbit-height-km 1000 \\
        --planes 4 --sats-per-plane 13 --inclination-deg 76.5 --phasing 2 --draw gap.png

The design is judged again, so nothing but the folder's configuration is needed. After an exact search, the
answer is the worst place and time of all and the margin there. After a sampled search, it is the gap that the
search found, from the same start times; `--start-times 20` then also tries 20 start times and counts from how
many no gap is found. For a design at the edge of what covers the region this is a number between 0 and 20.
"""

import argparse
import shlex
import sys
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from walkersim.angle_text import full_angle
from walkersim.config.simulation import ConstellationConfig, SimulationConfig, UserConfig
from walkersim.config.smallest_search import SmallestSearchConfig
from walkersim.config.synthesis import EvenlySpaced, SynthesisConfig
from walkersim.config.toml_files import load_config
from walkersim.geometry.plane_spacing import latitude_nearest_equator_deg
from walkersim.synthesis.candidates import candidate_grid
from walkersim.synthesis.evaluation import Rejection
from walkersim.synthesis.explanation import count_start_times_passed, explain_design
from walkersim.synthesis.height_option import add_orbit_height_option
from walkersim.synthesis.stages import draw_start_times, stages_of
from walkersim.users import Users, spiral_users

CAMERA_DISTANCE_M = 9_500e3
"""From the Earth's centre: near enough to see the footprints around a gap."""
NUM_USERS_AROUND_GAP = 800
"""About 240 km apart in the region from 55 to 84 degrees north."""


def find_candidate(
    config: SynthesisConfig,
    num_planes: int,
    sats_per_plane: int,
    inclination_deg: float,
    phasing: float | None,
) -> np.void:
    """Return the element of `candidate_grid` with this architecture and the nearest inclination.

    The nearest inclination must be within one step of the grid. A delta needs its `phasing`; a star has none
    to choose, so it must be None.
    """
    if config.kind == "delta" and phasing is None:
        raise ValueError(f"a Walker Delta needs its --phasing: a whole number from 0 to {num_planes - 1}")
    if config.kind == "star" and phasing is not None:
        raise ValueError("a Walker Star has no --phasing to choose: leave it out")
    grid = candidate_grid(config)
    is_same = (grid["num_planes"] == num_planes) & (grid["sats_per_plane"] == sats_per_plane)
    if config.kind == "delta":
        is_same &= grid["phasing"] == phasing
    same = grid[is_same]
    distance_deg = np.abs(same["inclination_deg"] - inclination_deg)
    spacing = config.inclination_deg
    step_deg = abs(spacing.last - spacing.first) / max(spacing.count - 1, 1)
    if len(same) == 0 or distance_deg.min() > step_deg + 1e-9:
        raise ValueError(f"the search did not include this design. It tried {_describe_ranges(config)}")
    return same[distance_deg.argmin()]


def _describe_ranges(config: SynthesisConfig) -> str:
    planes, sats, inclination = config.num_planes_range, config.sats_per_plane_range, config.inclination_deg
    phasing = ", phasing 0 to planes - 1" if config.kind == "delta" else ""
    return (
        f"{planes[0]} to {planes[1]} planes, {sats[0]} to {sats[1]} satellites per plane, inclinations "
        f"{full_angle(inclination.first)} to {full_angle(inclination.last)} degrees{phasing}"
    )


def draw_gap(
    config: SynthesisConfig,
    orbit_height_m: float,
    candidate: np.void,
    rejection: Rejection,
    path: Path,
    command: str,
    explanation: str,
) -> None:
    """Draw the constellation at the moment of a gap, seen from above it.

    `explanation` goes into the JSON file beside the picture.

    After a sampled search the users are those of the stage that found the gap. After an exact one, one user
    stands at the place found, and others around it show what is covered.
    """
    # The viewer needs PyVista, which takes a second to import.
    from walkersim.plotting.viewer import render_constellation
    from walkersim.plotting.viewer_scene import Camera, ViewOptions

    simulation = simulation_of(config, orbit_height_m, candidate, rejection)
    users = None
    if config.verification == "exact":
        around = spiral_users(config.latitude_range_deg, config.longitude_range_deg, NUM_USERS_AROUND_GAP)
        users = Users(
            np.append(around.latitude_deg, rejection.latitude_deg),
            np.append(around.longitude_deg, rejection.longitude_deg),
        )
        explanation += (
            f"\nThe last user stands at that place. The {NUM_USERS_AROUND_GAP} others are spread over the "
            "region to show what is covered; the search did not use them."
        )
    render_constellation(
        simulation,
        path,
        command=command,
        options=ViewOptions(time_s=rejection.seconds_since_start, users="covered"),
        camera=Camera(
            latitude_deg=rejection.latitude_deg,
            longitude_deg=rejection.longitude_deg,
            distance_m=CAMERA_DISTANCE_M,
        ),
        users=users,
        notes=explanation,
    )


def simulation_of(
    config: SynthesisConfig, orbit_height_m: float, candidate: np.void, rejection: Rejection
) -> SimulationConfig:
    """Return a simulation of a rejected design in which the gap on record shows.

    After a sampled search it is the stage that found the gap: the same users, from the same start time. An
    exact search has no users. Its gap is one place at one time, which evenly spread users would mostly miss.
    So the simulation has a single user, at that place, and two time steps: the start and the time of the gap.
    """
    if config.verification == "exact":
        start_time_utc = config.start_time_utc
        # A configuration takes no step below 1 ms. A gap before that is then met to within half of it, in
        # which a satellite moves by 4 m.
        duration_s = max(rejection.seconds_since_start, 1e-3)
        sample_time_s = duration_s
        latitude_range_deg = (rejection.latitude_deg, rejection.latitude_deg)
        # One random place in a region that is a single point is that point.
        users = UserConfig(
            kind="random", num_ues=1, longitude_range_deg=(rejection.longitude_deg, rejection.longitude_deg)
        )
    else:
        stage = stages_of(config)[rejection.stage]
        start_times_utc = draw_start_times(config, int(candidate["index"]), rejection.start_time + 1)
        start_time_utc = start_times_utc[rejection.start_time]
        duration_s, sample_time_s = stage.duration_s, config.sample_time_s
        latitude_range_deg = config.latitude_range_deg
        users = UserConfig(
            kind=config.user_layout, num_ues=stage.num_ues, longitude_range_deg=config.longitude_range_deg
        )
    return SimulationConfig(
        start_time_utc=start_time_utc,
        duration_s=duration_s,
        sample_time_s=sample_time_s,
        min_elevation_deg=config.min_elevation_deg,
        latitude_range_deg=latitude_range_deg,
        constellation=constellation_of(config, orbit_height_m, candidate),
        users=users,
        propagator=config.propagator,
        earth_frame=config.earth_frame,
        backhaul=config.backhaul,
    )


def constellation_of(
    config: SynthesisConfig, orbit_height_m: float, candidate: np.void
) -> ConstellationConfig:
    """Return a design of a search, for a simulation of your own."""
    is_star = config.kind == "star"
    return ConstellationConfig(
        kind=config.kind,
        orbit_height_m=orbit_height_m,
        inclination_deg=float(candidate["inclination_deg"]),
        num_planes=int(candidate["num_planes"]),
        sats_per_plane=int(candidate["sats_per_plane"]),
        phasing=None if is_star else float(candidate["phasing"]),
        # Said here, so that the planes stay where they are when the simulation has another region.
        seam_latitude_deg=latitude_nearest_equator_deg(config.latitude_range_deg) if is_star else None,
    )


def main(arguments: Sequence[str] | None = None) -> int:
    """Run `walkersim synthesize explain` with the arguments after those words."""
    arguments = sys.argv[1:] if arguments is None else list(arguments)
    options = _parse_arguments(arguments)
    try:
        config = _config_of_search(options)
        heights_km = _orbit_heights_km(config, options.orbit_height_km, options.draw)
        if options.start_times and config.verification == "exact":
            raise ValueError(
                "--start-times is for sampled searches; this one was exact, which holds for every start"
            )
        if options.draw and config.min_satellites_in_view > 1:
            raise ValueError(
                "--draw shows who has no satellite at all, not who has fewer than "
                f"{config.min_satellites_in_view}. Leave it out for the place and time in words"
            )
        candidate = find_candidate(
            config, options.planes, options.sats_per_plane, options.inclination_deg, options.phasing
        )
        if options.draw:
            # Before the design is judged, which can take a while. Matplotlib is imported only to draw.
            from walkersim.plotting.save import check_figure_path

            check_figure_path(options.draw)
    except (ValueError, OSError) as error:
        print(f"walkersim synthesize explain: {error}", file=sys.stderr)
        return 1

    for height_km in heights_km:
        text, rejection = explain_design(config, height_km * 1e3, candidate)
        print(text)
        if options.start_times:
            num_passed = count_start_times_passed(config, height_km * 1e3, candidate, options.start_times)
            print(f"No gap is found from {num_passed} of {options.start_times} start times.")
    if options.draw and rejection is None:
        print("There is no gap to draw.")
    elif options.draw:
        command = shlex.join(["walkersim", "synthesize", "explain", *arguments])
        try:
            draw_gap(config, heights_km[0] * 1e3, candidate, rejection, options.draw, command, text)
        except OSError as error:
            print(f"walkersim synthesize explain: {error}", file=sys.stderr)
            return 1
        print(f"Wrote {options.draw}")
    return 0


def _config_of_search(options: argparse.Namespace) -> SynthesisConfig:
    """Return the grid search in the folder. For a search without a grid it is a grid of the one design."""
    path = options.folder / "config.toml"
    config = load_config(path) if path.is_file() else None
    if isinstance(config, SmallestSearchConfig):
        return _grid_of_one_design(config, options)
    if not isinstance(config, SynthesisConfig):
        raise ValueError(
            f"{options.folder} is not the folder of a search. walkersim synthesize numerical writes "
            "one, with its config.toml"
        )
    return config


def _grid_of_one_design(config: SmallestSearchConfig, options: argparse.Namespace) -> SynthesisConfig:
    if options.phasing is None:
        raise ValueError(
            "of a search without a grid, only a Walker Delta can be explained; it needs its --phasing"
        )
    return SynthesisConfig(
        kind="delta",
        verification="exact",
        orbit_heights_km=config.orbit_heights_km,
        latitude_range_deg=config.latitude_range_deg,
        min_elevation_deg=config.min_elevation_deg,
        min_satellites_in_view=config.min_satellites_in_view,
        num_planes_range=(options.planes, options.planes),
        sats_per_plane_range=(options.sats_per_plane, options.sats_per_plane),
        inclination_deg=EvenlySpaced(first=options.inclination_deg, last=options.inclination_deg, count=1),
        target_num_candidates=1,
    )


def _orbit_heights_km(
    config: SynthesisConfig, chosen_km: list[float] | None, draw: Path | None
) -> list[float]:
    """Return the heights to explain: the chosen ones, or the only one of the search."""
    heights_km = chosen_km or config.orbit_height_values_km()
    if chosen_km is None and len(heights_km) > 1:
        raise ValueError("the search has several orbit heights: say which with --orbit-height-km")
    if draw is not None and len(heights_km) > 1:
        raise ValueError("--draw shows one gap: give one --orbit-height-km with it")
    return heights_km


def _parse_arguments(arguments: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="walkersim synthesize explain",
        description="Judge one design of a search again and say where and when it leaves a user without a "
        "satellite, or that it does not.",
    )
    parser.add_argument("folder", type=Path, metavar="FOLDER", help="folder of the search (its config.toml)")
    add_orbit_height_option(parser, "needed if the search has several")
    parser.add_argument("--planes", type=int, required=True, metavar="P")
    parser.add_argument("--sats-per-plane", type=int, required=True, metavar="S")
    parser.add_argument(
        "--inclination-deg",
        type=float,
        required=True,
        metavar="I",
        help="after a grid search, the nearest one is taken",
    )
    parser.add_argument(
        "--phasing", type=float, metavar="F", help="Walker's F, 0 to P - 1; a delta needs it, a star has none"
    )
    parser.add_argument(
        "--start-times",
        type=int,
        metavar="N",
        help="after a sampled search: also count from how many of N start times it passes",
    )
    parser.add_argument("--draw", type=Path, metavar="PNG", help="draw the gap in 3D")
    return parser.parse_args(arguments)
