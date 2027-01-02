"""The command `walkersim simulate`: run one simulation and write its run folder."""

import argparse
import sys
from pathlib import Path

from walkersim.angle_text import full_angle, latitude_text
from walkersim.config import SimulationConfig, load_config_or_preset, preset_names
from walkersim.config.backhaul import describe_backhaul, service_requirement
from walkersim.config.result_folder import OtherContentError
from walkersim.coverage import Coverage
from walkersim.geometry.plane_spacing import latitude_nearest_equator_deg
from walkersim.geometry.satellite_view import highest_served_latitude_deg
from walkersim.results import check_run_folder, save_run
from walkersim.simulate import simulate


def build_parser() -> argparse.ArgumentParser:
    """Return the argument parser of the command."""
    parser = argparse.ArgumentParser(
        prog="walkersim simulate",
        description="Simulate one constellation: coverage and, if configured, the downlink.",
    )
    presets = ", ".join(preset_names(SimulationConfig))
    parser.add_argument("config", help=f"a .toml file, or a preset: {presets}")
    parser.add_argument(
        "--output", type=Path, metavar="DIR", help="the run folder (default: runs/<name of the config>)"
    )
    parser.add_argument("--threads", type=int, help="number of threads (default: all processors)")
    parser.add_argument(
        "--device", default="cpu", help="cpu (default), or gpu to count satellites on a GPU (docs/gpu.md)"
    )
    parser.add_argument(
        "--store-service",
        action="store_true",
        help="without a link: also store which satellite serves each user at each time",
    )
    parser.add_argument(
        "--overwrite", action="store_true", help="replace the files of a run already in the folder"
    )
    return parser


def main(arguments: list[str] | None = None) -> int:
    """Run the command on `arguments` (default: the command line) and return its exit code."""
    options = build_parser().parse_args(arguments)
    try:
        config = load_config_or_preset(options.config, SimulationConfig)
        folder = options.output or Path("runs") / Path(options.config).stem
        # Before the simulation, so that a long one is not lost.
        check_run_folder(folder, options.overwrite)
        result = simulate(
            config,
            store_service=options.store_service,
            num_threads=options.threads,
            device=options.device,
        )
    except OtherContentError as error:
        print(f"walkersim simulate: {error}. Add --output DIR to write to another folder", file=sys.stderr)
        return 1
    except (ValueError, LookupError, OSError) as error:
        print(f"walkersim simulate: {error}", file=sys.stderr)
        return 1

    save_run(result, config, folder, overwrite=options.overwrite)
    print(
        f"{config.constellation.num_sats} satellites, {len(result.users)} users, {len(result.times_s)} times"
    )
    print(f"service requirement: {service_requirement(config.backhaul)}")
    if config.backhaul is not None:
        print(f"  {describe_backhaul(config.backhaul)}")
    for name, value in result.summary.items():
        print(f"  {name:<32}{value:.6g}")
    print(f"Wrote {folder}. Draw its figures with: walkersim figure run {folder}")
    if warning := warning_if_nobody_is_covered(config, result.coverage):
        print(warning, file=sys.stderr)
    return 0


def warning_if_nobody_is_covered(config: SimulationConfig, coverage: Coverage) -> str | None:
    """Return a warning with the likely reason if no user ever had a satellite, otherwise None."""
    if coverage.coverage_probability_pct.max() > 0:
        return None
    orbit = config.constellation
    reach_deg = highest_served_latitude_deg(
        orbit.orbit_height_m, orbit.inclination_deg, config.min_elevation_deg
    )
    nearest_deg = latitude_nearest_equator_deg(config.latitude_range_deg)
    if reach_deg < nearest_deg:
        reason = (
            f"at an inclination of {full_angle(orbit.inclination_deg)} degrees and a height of "
            f"{orbit.orbit_height_m / 1e3:g} km, satellites serve latitudes up to {reach_deg:.1f} degrees, "
            f"and the region starts at {latitude_text(nearest_deg)}"
        )
    elif config.backhaul is not None:
        reason = "check the ground stations and links in [backhaul], and the constellation"
    else:
        reason = (
            f"check the number of satellites ({orbit.num_sats}), min_elevation_deg "
            f"({config.min_elevation_deg:g}) and duration_s ({config.duration_s:g})"
        )
    return f"Warning: no user ever had a satellite; {reason}."


if __name__ == "__main__":
    sys.exit(main())
