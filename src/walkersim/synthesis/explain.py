"""The command `walkersim synthesize explain`: why one design does or does not cover the region.

    walkersim synthesize explain runs/regional_delta --orbit-height-km 1000 \\
        --planes 4 --sats-per-plane 13 --inclination-deg 76.5 --phasing 2 --draw gap.png

The design is judged again, so nothing but the folder's configuration is needed. After an exact search, the
answer is the worst place and time of all and the margin there. After a sampled search, it is the gap that the
search found, from the same start times; `--start-times 20` then also tries 20 start times and counts from how
many no gap is found. For a design at the edge of what covers the region this is a number between 0 and 20.

Of a search without a grid (`walkersim synthesize numerical`), any design can be explained, whether the search
met it or not. A Walker Star then needs the distance between its planes, as the table of the search prints it:

    walkersim synthesize explain runs/greenland --planes 4 --sats-per-plane 12 --inclination-deg 90 \\
        --plane-spacing-deg 46.49
"""

import argparse
import shlex
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from walkersim.angle_text import full_angle
from walkersim.config.simulation import ConstellationConfig, SimulationConfig, UserConfig
from walkersim.config.smallest_search import SmallestSearchConfig
from walkersim.config.synthesis import SynthesisConfig
from walkersim.config.toml_files import load_stored_config
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement
from walkersim.synthesis.candidates import candidate_grid, design_of, zone_of
from walkersim.synthesis.evaluation import SEEN_CLOSER, Rejection
from walkersim.synthesis.exact_gap import constellation_of_design, simulation_of_gap, steps_to
from walkersim.synthesis.explanation import count_start_times_passed, explain_design, explain_exactly
from walkersim.synthesis.gap_picture import check_picture_path, draw_gap
from walkersim.synthesis.height_option import add_orbit_height_option
from walkersim.synthesis.smallest.layouts import FreeStar
from walkersim.synthesis.smallest.result_files import zone_of as zone_of_smallest
from walkersim.synthesis.stages import draw_start_times, stages_of


def find_candidate(
    config: SynthesisConfig,
    num_planes: int,
    sats_per_plane: int,
    inclination_deg: float,
    phasing: float | None,
    plane_spacing_deg: float | None = None,
) -> np.void:
    """Return the element of `candidate_grid` with this architecture and the nearest inclination.

    The nearest inclination must be within one step of the grid. A delta needs its `phasing`; a star has none
    to choose, so it must be None. A star of a search that tried several distances between the planes needs
    `plane_spacing_deg`, and the nearest one is taken.
    """
    if config.seam_ratio is not None and plane_spacing_deg is None:
        raise ValueError("this search tried several distances between the planes: give --plane-spacing-deg")
    if config.kind == "delta" and phasing is None:
        raise ValueError(f"a Walker Delta needs its --phasing: a whole number from 0 to {num_planes - 1}")
    if config.kind == "star" and phasing is not None:
        raise ValueError("a Walker Star has no --phasing to choose: leave it out")
    grid = candidate_grid(config)
    is_same = (grid["num_planes"] == num_planes) & (grid["sats_per_plane"] == sats_per_plane)
    if config.kind == "delta":
        is_same &= grid["phasing"] == phasing
    same = grid[is_same]
    if config.seam_ratio is not None and len(same):
        distance = np.abs(same["seam_ratio"] - (180 / plane_spacing_deg - (num_planes - 1)))
        same = same[same["seam_ratio"] == same["seam_ratio"][distance.argmin()]]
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


def simulation_of(
    config: SynthesisConfig, orbit_height_m: float, candidate: np.void, rejection: Rejection
) -> SimulationConfig:
    """Return a simulation of a rejected design in which the gap on record shows.

    After an exact search it is that of `exact_gap.py`, with one user at the place of the gap, and so it is
    for a gap that the closer look found. After a sampled one it has the users of the stage that found the
    gap, from the same start time. If that stage looked at even steps, the simulation is the stage itself. If
    it looked at random moments, which a simulation cannot, it ends at the moment of the gap.
    """
    if config.verification == "exact":
        return simulation_of_gap(design_of(config, orbit_height_m, candidate), zone_of(config), rejection)
    if rejection.start_time == SEEN_CLOSER:
        seen = simulation_of_gap(design_of(config, orbit_height_m, candidate), zone_of(config), rejection)
        return replace(seen, propagator=config.propagator)
    stage = stages_of(config)[rejection.stage]
    start_times_utc = draw_start_times(config, int(candidate["index"]), rejection.start_time + 1)
    duration_s, sample_time_s = stage.duration_s, config.sample_time_s
    if config.moment_layout == "random":
        duration_s, sample_time_s = steps_to(rejection)
    return SimulationConfig(
        start_time_utc=start_times_utc[rejection.start_time],
        duration_s=duration_s,
        sample_time_s=sample_time_s,
        min_elevation_deg=config.min_elevation_deg,
        latitude_range_deg=config.latitude_range_deg,
        constellation=constellation_of(config, orbit_height_m, candidate),
        users=UserConfig(
            kind=config.user_layout, num_ues=stage.num_ues, longitude_range_deg=config.longitude_range_deg
        ),
        propagator=config.propagator,
        earth_frame=config.earth_frame,
        backhaul=config.backhaul,
    )


def constellation_of(
    config: SynthesisConfig, orbit_height_m: float, candidate: np.void
) -> ConstellationConfig:
    """Return a design of a grid search, for a simulation of your own."""
    return constellation_of_design(design_of(config, orbit_height_m, candidate), zone_of(config))


def main(arguments: Sequence[str] | None = None) -> int:
    """Run `walkersim synthesize explain` with the arguments after those words."""
    arguments = sys.argv[1:] if arguments is None else list(arguments)
    options = _parse_arguments(arguments)
    try:
        config = _config_of_search(options.folder)
        heights_km = _orbit_heights_km(config, options.orbit_height_km, options.draw)
        if options.start_times and getattr(config, "verification", "exact") == "exact":
            raise ValueError(
                "--start-times is for sampled searches; this one was exact, which holds for every start"
            )
        explain = _explainer(config, options)
        if options.draw:
            check_picture_path(options.draw)  # before the design is judged, which can take a while
    except (ValueError, OSError) as error:
        print(f"walkersim synthesize explain: {error}", file=sys.stderr)
        return 1

    for height_km in heights_km:
        explanation = explain(height_km * 1e3)
        print(explanation.text)
    if options.draw and explanation.gap is None:
        print("There is no gap to draw.")
    elif options.draw:
        command = shlex.join(["walkersim", "synthesize", "explain", *arguments])
        try:
            draw_gap(
                explanation.simulation,
                explanation.zone,
                explanation.gap,
                options.draw,
                command,
                explanation.text,
                config.min_satellites_in_view,
            )
        except OSError as error:
            print(f"walkersim synthesize explain: {error}", file=sys.stderr)
            return 1
        print(f"Wrote {options.draw}")
    return 0


@dataclass(frozen=True)
class _Explanation:
    """What is said about a design at one orbit height, and what a picture of its gap needs."""

    text: str
    gap: Rejection | None
    simulation: SimulationConfig | None
    zone: ZoneRequirement | None
    """None if the simulation has the users of a stage."""


def _explainer(
    config: SynthesisConfig | SmallestSearchConfig, options: argparse.Namespace
) -> Callable[[float], _Explanation]:
    """Return the function that judges the design of the options at an orbit height. A ValueError says what is
    missing in the options."""
    if isinstance(config, SmallestSearchConfig):
        zone = zone_of_smallest(config)

        def explain(orbit_height_m: float) -> _Explanation:
            design = _design_without_grid(options, orbit_height_m)
            text, gap = explain_exactly(design, zone)
            return _Explanation(text, gap, gap and simulation_of_gap(design, zone, gap), zone)

        _design_without_grid(options, 1e6)  # or the reason why there is none
        return explain

    if options.plane_spacing_deg is not None and config.seam_ratio is None:
        raise ValueError("--plane-spacing-deg is for a search without a grid; a grid search sets it itself")
    candidate = find_candidate(
        config,
        options.planes,
        options.sats_per_plane,
        options.inclination_deg,
        options.phasing,
        options.plane_spacing_deg,
    )

    def explain_candidate(orbit_height_m: float) -> _Explanation:
        text, gap = explain_design(config, orbit_height_m, candidate)
        if options.start_times:
            num_passed = count_start_times_passed(config, orbit_height_m, candidate, options.start_times)
            text += f"\nNo gap is found from {num_passed} of {options.start_times} start times."
        simulation = gap and simulation_of(config, orbit_height_m, candidate, gap)
        has_one_user = config.verification == "exact" or (gap and gap.start_time == SEEN_CLOSER)
        return _Explanation(text, gap, simulation, zone_of(config) if has_one_user else None)

    return explain_candidate


def _design_without_grid(options: argparse.Namespace, orbit_height_m: float) -> Design:
    """Return the design that the options describe: a Delta with its phasing, a Star with the distance between
    its planes."""
    planes, spacing_deg = options.planes, options.plane_spacing_deg
    if (options.phasing is None) == (spacing_deg is None):
        raise ValueError(
            "say which design it is: a Walker Delta with its --phasing, or a Walker Star with its "
            "--plane-spacing-deg"
        )
    numbers = (orbit_height_m, options.inclination_deg, planes, options.sats_per_plane)
    if spacing_deg is None:
        return Design("delta", *numbers, options.phasing)
    if not 0 < spacing_deg <= 180:
        raise ValueError(f"--plane-spacing-deg is {spacing_deg:g}, expected an angle above 0, up to 180")
    return FreeStar("star", *numbers, planes / 2, spacing_deg)


def _config_of_search(folder: Path) -> SynthesisConfig | SmallestSearchConfig:
    path = folder / "config.toml"
    config = load_stored_config(path) if path.is_file() else None
    if not isinstance(config, SynthesisConfig | SmallestSearchConfig):
        raise ValueError(
            f"{folder} is not the folder of a search. walkersim synthesize numerical writes one, with its "
            "config.toml"
        )
    return config


def _orbit_heights_km(
    config: SynthesisConfig | SmallestSearchConfig, chosen_km: list[float] | None, draw: Path | None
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
        "satellite, or with fewer than the search wants in view, or that it does not.",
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
        "--plane-spacing-deg",
        type=float,
        metavar="D",
        help="of a star after a search without a grid, or after one of a grid with several distances: the "
        "angle between neighbouring planes",
    )
    parser.add_argument(
        "--start-times",
        type=int,
        metavar="N",
        help="after a sampled search: also count from how many of N start times it passes",
    )
    parser.add_argument("--draw", type=Path, metavar="PNG", help="draw the gap in 3D")
    return parser.parse_args(arguments)
