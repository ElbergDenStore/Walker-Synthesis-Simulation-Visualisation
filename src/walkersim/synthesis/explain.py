"""Why one design does or does not cover the region: `walkersim synthesize explain`.

    walkersim synthesize explain runs/regional_delta --orbit-height-km 1000 \\
        --planes 4 --sats-per-plane 13 --inclination-deg 76.5 --phasing 2 --draw gap.png

The design is simulated again as the search did it, with the same start times, so nothing but the folder's
configuration is needed. `--start-times 20` also tries 20 start times and counts from how many no gap is
found. For a design at the edge of what covers the region this is a number between 0 and 20.
"""

import argparse
import shlex
import sys
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

import numpy as np

from walkersim.config.backhaul import describe_backhaul, service_requirement
from walkersim.config.simulation import ConstellationConfig, SimulationConfig, UserConfig
from walkersim.config.synthesis import SynthesisConfig
from walkersim.config.toml_files import load_config
from walkersim.synthesis.candidates import candidate_grid
from walkersim.synthesis.evaluation import Rejection, evaluate_candidate, evaluate_from
from walkersim.synthesis.height_option import add_orbit_height_option
from walkersim.synthesis.search_log import count_text
from walkersim.synthesis.stages import Stage, draw_start_times, stage_samples, stages_of
from walkersim.synthesis.sweep_files import SAMPLED_EVIDENCE

CAMERA_DISTANCE_M = 9_500e3
"""From the Earth's centre: near enough to see the footprints around a gap."""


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
    step_deg = (spacing.last - spacing.first) / max(spacing.count - 1, 1)
    if len(same) == 0 or distance_deg.min() > step_deg + 1e-9:
        raise ValueError(f"the search did not include this design. It tried {_describe_ranges(config)}")
    return same[distance_deg.argmin()]


def _describe_ranges(config: SynthesisConfig) -> str:
    planes, sats, inclination = config.num_planes_range, config.sats_per_plane_range, config.inclination_deg
    phasing = ", phasing 0 to planes - 1" if config.kind == "delta" else ""
    return (
        f"{planes[0]} to {planes[1]} planes, {sats[0]} to {sats[1]} satellites per plane, inclinations "
        f"{inclination.first:g} to {inclination.last:g} degrees{phasing}"
    )


def explain_design(
    config: SynthesisConfig, orbit_height_m: float, candidate: np.void
) -> tuple[str, Rejection | None]:
    """Simulate one design as the search does. Return the outcome in words, and the gap if it has one."""
    stages = stages_of(config)
    evaluation = evaluate_candidate(config, orbit_height_m, stages, candidate, num_threads=None)
    name = describe_design(config, orbit_height_m, candidate)
    rejection = evaluation.rejection
    if rejection is not None:
        return f"{name}\n{describe_rejection(config, stages, rejection)}", rejection

    found, meaning = "No gap found among the sampled users", SAMPLED_EVIDENCE
    if not all(stage.allows_no_gap for stage in stages):
        found = "The worst-covered user met the coverage threshold of every stage"
        meaning = "Such a threshold allows gaps."
    text = f"{name}\n{found}: {sum(evaluation.num_samples):,} samples (users times time steps) "
    text += f"over {count_text(config.num_start_times, 'start time')}. {meaning}"
    if config.backhaul is not None:
        text += f"\nThe requirement was {service_requirement(config.backhaul)}: "
        text += f"{describe_backhaul(config.backhaul)}."
    return text, None


def count_start_times_passed(
    config: SynthesisConfig, orbit_height_m: float, candidate: np.void, num_start_times: int
) -> int:
    """Return from how many start times the design passes every stage; the search used the first of them."""
    start_times_utc = draw_start_times(config, int(candidate["index"]), num_start_times)
    stages = stages_of(config)
    evaluations = [
        evaluate_from(config, orbit_height_m, stages, candidate, [start_time_utc], num_threads=None)
        for start_time_utc in start_times_utc
    ]
    return sum(evaluation.rejection is None for evaluation in evaluations)


def describe_design(config: SynthesisConfig, orbit_height_m: float, candidate: np.void) -> str:
    """Return the name of a design, for example "Walker Delta 4 x 14 = 56 satellites, ..."."""
    phasing = f"phasing {candidate['phasing']:g}, " if config.kind == "delta" else ""
    return (
        f"Walker {config.kind.capitalize()} {candidate['num_planes']} x {candidate['sats_per_plane']} = "
        f"{candidate['num_sats']} satellites, {phasing}"
        f"inclination {candidate['inclination_deg']:.2f} degrees, at {orbit_height_m / 1e3:g} km"
    )


def describe_rejection(config: SynthesisConfig, stages: Sequence[Stage], rejection: Rejection) -> str:
    """Return the reason of a rejection in plain words."""
    stage = stages[rejection.stage]
    reason = "" if stage.allows_no_gap else f" The coverage was below {stage.min_coverage_pct:g} %."
    return (
        f"Fails.{reason} On {rejection.time_utc:%Y-%m-%d at %H:%M:%S} UTC a user at latitude "
        f"{rejection.latitude_deg:.2f}, longitude {rejection.longitude_deg:.2f} had "
        f"{_describe_view(config, rejection)}.\n"
        f"Found in stage {rejection.stage + 1} of {len(stages)} ({stage.name}: {stage.num_ues} users over "
        f"{stage.duration_s / 3600:.0f} h), from start time {rejection.start_time + 1} of "
        f"{config.num_start_times}, after {rejection.num_samples:,} samples (users times time steps)."
    )


def _describe_view(config: SynthesisConfig, rejection: Rejection) -> str:
    """Return which requirement failed: a satellite that is high enough, or one that is connected."""
    best_deg, limit_deg = rejection.best_elevation_deg, config.min_elevation_deg
    if rejection.num_in_view == 0:
        return (
            f"no satellite: the highest stood at {best_deg:.4f} degrees, {limit_deg - best_deg:.2g} below "
            f"the limit of {limit_deg:g}"
        )
    failure = {
        "ground_station_in_view": "none of them in view of a ground station",
        "ground_station_through_links": "none of them connected to a ground station",
    }[service_requirement(config.backhaul)]
    return (
        f"no satellite that could serve: {rejection.num_in_view} stood at or above the limit of "
        f"{limit_deg:g} degrees, the highest at {best_deg:.4f}, but {failure} "
        f"({describe_backhaul(config.backhaul)})"
    )


def draw_gap(
    config: SynthesisConfig,
    orbit_height_m: float,
    candidate: np.void,
    rejection: Rejection,
    path: Path,
    command: str,
) -> None:
    """Draw the constellation at the moment of the gap, with the users of the stage that found it."""
    # The viewer needs PyVista, which takes a second to import.
    from walkersim.plotting.viewer import render_constellation
    from walkersim.plotting.viewer_scene import Camera, ViewOptions

    stage = stages_of(config)[rejection.stage]
    start_time_utc = draw_start_times(config, int(candidate["index"]), config.num_start_times)[
        rejection.start_time
    ]
    render_constellation(
        simulation_of(config, orbit_height_m, candidate, stage, start_time_utc),
        path,
        command=command,
        options=ViewOptions(time_s=(rejection.time_utc - start_time_utc).total_seconds(), users="covered"),
        camera=Camera(
            latitude_deg=rejection.latitude_deg,
            longitude_deg=rejection.longitude_deg,
            distance_m=CAMERA_DISTANCE_M,
        ),
        users=stage_samples(config, stage)[0],
        notes=describe_rejection(config, stages_of(config), rejection),
    )


def simulation_of(
    config: SynthesisConfig, orbit_height_m: float, candidate: np.void, stage: Stage, start_time_utc: datetime
) -> SimulationConfig:
    """Return the simulation of one design in one stage, for example to run it with a link."""
    return SimulationConfig(
        start_time_utc=start_time_utc,
        duration_s=stage.duration_s,
        sample_time_s=config.sample_time_s,
        min_elevation_deg=config.min_elevation_deg,
        latitude_range_deg=config.latitude_range_deg,
        constellation=ConstellationConfig(
            kind=config.kind,
            orbit_height_m=orbit_height_m,
            inclination_deg=float(candidate["inclination_deg"]),
            num_planes=int(candidate["num_planes"]),
            sats_per_plane=int(candidate["sats_per_plane"]),
            phasing=float(candidate["phasing"]) if config.kind == "delta" else None,
        ),
        users=UserConfig(
            kind="equal_area", longitude_range_deg=config.longitude_range_deg, num_ues=stage.num_ues
        ),
        propagator=config.propagator,
        earth_frame=stage.earth_frame,
        include_stop_time=stage.include_stop_time,
        backhaul=config.backhaul,
    )


def main(arguments: Sequence[str] | None = None) -> int:
    """Run `walkersim synthesize explain` with the arguments after those words."""
    arguments = sys.argv[1:] if arguments is None else list(arguments)
    options = _parse_arguments(arguments)
    try:
        config = _config_of_search(options.folder)
        heights_km = _orbit_heights_km(config, options.orbit_height_km, options.draw)
        candidate = find_candidate(
            config, options.planes, options.sats_per_plane, options.inclination_deg, options.phasing
        )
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
        draw_gap(config, heights_km[0] * 1e3, candidate, rejection, options.draw, command)
        print(f"Wrote {options.draw}")
    return 0


def _config_of_search(folder: Path) -> SynthesisConfig:
    path = folder / "config.toml"
    config = load_config(path) if path.is_file() else None
    if not isinstance(config, SynthesisConfig):
        raise ValueError(
            f"{folder} is not the folder of a search. walkersim synthesize numerical writes one, with its "
            "config.toml"
        )
    return config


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
        description="Simulate one design of a search again and say where and when it leaves a user without a "
        "satellite, or that it does not.",
    )
    parser.add_argument("folder", type=Path, metavar="FOLDER", help="folder of the search (its config.toml)")
    add_orbit_height_option(parser, "needed if the search has several")
    parser.add_argument("--planes", type=int, required=True, metavar="P")
    parser.add_argument("--sats-per-plane", type=int, required=True, metavar="S")
    parser.add_argument(
        "--inclination-deg", type=float, required=True, metavar="I", help="the nearest one searched is taken"
    )
    parser.add_argument(
        "--phasing", type=float, metavar="F", help="Walker's F, 0 to P - 1; a delta needs it, a star has none"
    )
    parser.add_argument(
        "--start-times", type=int, metavar="N", help="also count from how many of N start times it passes"
    )
    parser.add_argument("--draw", type=Path, metavar="PNG", help="draw the gap in 3D")
    return parser.parse_args(arguments)
