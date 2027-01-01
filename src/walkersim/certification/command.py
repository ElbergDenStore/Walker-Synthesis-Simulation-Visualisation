"""`walkersim certify`: the checks behind docs/certificate.md, one sub-command each.

walkersim certify search regional_delta --output data/certificate/exact_delta_earth_axis
"""

import argparse
import logging
import sys
from collections.abc import Callable, Sequence
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

from walkersim.certification.brute_force import compare
from walkersim.certification.corrected_counts import write_corrected_counts
from walkersim.certification.every_layout import search_every_layout
from walkersim.certification.exact_search import search_exactly, write_rows
from walkersim.certification.gap_experiments import (
    paper_zone,
    run_masks,
    run_raised_limits,
    run_selected_with_gaps,
)
from walkersim.certification.output_file import claim_output
from walkersim.certification.rejected import reexamine_rejected
from walkersim.certification.selected_designs import (
    TABLE_HEIGHTS_km,
    check_designs,
    check_designs_strictly,
    selected_designs,
)
from walkersim.certification.star_baseline import write_baseline
from walkersim.config.presets import load_config_or_preset, load_preset
from walkersim.config.synthesis import SynthesisConfig
from walkersim.exact_coverage.exact_check import EARTH_AXIS_FRAME, PAPER_FRAME
from walkersim.synthesis.smallest.layouts import STAR_FAMILIES

NOT_SETTINGS = ("run", "output", "threads")
"""Options that do not change a result."""


def main(argv: Sequence[str] | None = None) -> int:
    """Run `walkersim certify` with the arguments after that word."""
    options = _parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    try:
        claim_output(options.output, _settings(options))
        options.run(options)
    except (ArithmeticError, ValueError, OSError) as error:
        print(f"walkersim certify: {error}", file=sys.stderr)
        return 1
    return 0


def _settings(options: argparse.Namespace) -> dict[str, Any]:
    """Return everything that decides what a check writes; a configuration by its content, not its name."""
    settings = {name: value for name, value in vars(options).items() if name not in NOT_SETTINGS}
    if "config" in settings:
        settings["config"] = asdict(load_config_or_preset(options.config, SynthesisConfig))
    return settings


def _delta_search() -> SynthesisConfig:
    """Return the sampled search whose claims are examined, with the published paper's rows of users."""
    return replace(
        load_preset("regional_delta"),
        verification="sampled",
        user_layout="equal_area",
        moment_layout="even",
        closer_look=False,
    )


def _search(options: argparse.Namespace) -> None:
    search_exactly(load_preset(options.preset), options.frame, options.output, options.threads)


def _every_layout(options: argparse.Namespace) -> None:
    config = load_config_or_preset(options.config, SynthesisConfig)
    search_every_layout(config, options.output, options.threads, options.within_ranges, options.star)


def _designs(options: argparse.Namespace) -> None:
    check_designs(
        selected_designs(options.data), paper_zone(_delta_search()), options.output, options.threads
    )


def _strict(options: argparse.Namespace) -> None:
    check_designs_strictly(
        selected_designs(options.data), paper_zone(_delta_search()), options.output, options.threads
    )


def _rejected(options: argparse.Namespace) -> None:
    rows = []
    for height_km in reversed(TABLE_HEIGHTS_km):
        rows.append(
            reexamine_rejected(
                _delta_search(),
                height_km * 1e3,
                num_from_first_stage=300,
                num_starts=20,
                num_processes=options.threads,
            )
        )
        write_rows(options.output, rows)
        logging.info("%s", rows[-1])


CHECKS: dict[str, tuple[str, Callable[[argparse.Namespace], None]]] = {
    "search": ("smallest covering design per orbit height, decided exactly", _search),
    "every-layout": (
        "smallest constellation of any planes, phasing, inclination and spacing; continues if stopped",
        _every_layout,
    ),
    "designs": ("exact verdict for the paper's designs and the stored sweeps", _designs),
    "strict": ("sampled check with f_A = f_T = 1e-4; continues if stopped", _strict),
    "masks": (
        "planted caps against the user grids of the stages",
        lambda o: run_masks(_delta_search(), o.output),
    ),
    "planted-gaps": (
        "gaps of known size in covering designs",
        lambda o: run_raised_limits(_delta_search(), o.output, o.threads),
    ),
    "false-acceptance": (
        "selected designs with gaps, from other start times",
        lambda o: run_selected_with_gaps(_delta_search(), o.data, o.output, o.threads),
    ),
    "rejected": ("rejected smaller designs from other start times", _rejected),
    "counts": (
        "table of all satellite counts, from the files of the checks",
        lambda o: write_corrected_counts(o.data, o.output),
    ),
    "brute-force": (
        "the worst-point search against dense grids of users",
        lambda o: compare(num_cases=300, seed=0, path=o.output),
    ),
    "baseline": (
        "the Walker Star of each plane-spacing rule beside the smallest half-stagger Star (docs/baseline.md)",
        lambda o: write_baseline(o.output, o.threads),
    ),
}
"""What each check does, in a line and in code."""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="walkersim certify", description=__doc__.splitlines()[0])
    subparsers = parser.add_subparsers(required=True, metavar="CHECK")
    checks = {}
    for name, (summary, run) in CHECKS.items():
        checks[name] = subparsers.add_parser(name, help=summary, description=summary)
        checks[name].set_defaults(run=run, check=name)
        checks[name].add_argument(
            "--output", type=Path, required=True, metavar="FILE", help="CSV file to write"
        )
        checks[name].add_argument("--threads", type=int, default=3, metavar="N", help="default: %(default)s")

    checks["search"].add_argument("preset", help="regional_delta or star")
    checks["search"].add_argument(
        "--frame",
        choices=[PAPER_FRAME, EARTH_AXIS_FRAME],
        default=EARTH_AXIS_FRAME,
        help="axes in which the orbits are given: those of the year 2000, or the Earth's own (default)",
    )
    checks["every-layout"].add_argument(
        "config", help="the kind, region, minimum elevation and orbit heights: a .toml file or a preset"
    )
    checks["every-layout"].add_argument(
        "--within-ranges",
        action="store_true",
        help="keep to the configuration's ranges of planes, satellites per plane and inclinations",
    )
    checks["every-layout"].add_argument(
        "--star",
        choices=list(STAR_FAMILIES),
        default="half-stagger",
        help="which angles of a Walker Star are open besides the plane spacing: none (default), the shift "
        "between planes, or that and the inclination from 80 to 100 degrees",
    )
    for name in ("designs", "strict", "false-acceptance", "counts"):
        checks[name].add_argument(
            "--data", type=Path, default=Path("data"), metavar="DIR", help="folder with the stored results"
        )
    return parser
