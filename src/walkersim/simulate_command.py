"""The command `walkersim simulate`: run one simulation and write its run folder."""

import argparse
import sys
from pathlib import Path

from walkersim.config import SimulationConfig, load_config, load_preset
from walkersim.config.backhaul import describe_backhaul, service_requirement
from walkersim.results import check_holds_no_run, save_run
from walkersim.simulate import simulate


def build_parser() -> argparse.ArgumentParser:
    """Return the argument parser of the command."""
    parser = argparse.ArgumentParser(
        prog="walkersim simulate",
        description="Simulate one constellation: coverage and, if configured, the downlink.",
    )
    parser.add_argument("config", help="a .toml file, or the name of a preset such as default_walker_star")
    parser.add_argument("--output", type=Path, help="the run folder (default: runs/<name of the config>)")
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
        config = _load(options.config)
        folder = options.output or Path("runs") / Path(options.config).stem
        # Before the simulation, so that a long one is not lost.
        if not options.overwrite:
            check_holds_no_run(folder)
        result = simulate(
            config,
            store_service=options.store_service,
            num_threads=options.threads,
            device=options.device,
        )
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
    print(f"written to {folder}")
    return 0


def _load(name_or_path: str) -> SimulationConfig:
    """Load a TOML file or, without the ending .toml, a preset."""
    config = load_config(name_or_path) if name_or_path.endswith(".toml") else load_preset(name_or_path)
    if not isinstance(config, SimulationConfig):
        raise ValueError(f"{name_or_path} describes a search, not a simulation: use walkersim synthesize")
    return config


if __name__ == "__main__":
    sys.exit(main())
