"""`walkersim certify`: the checks behind docs/certificate.md, one sub-command each.

walkersim certify search regional_delta --output data/certificate/exact_delta_earth_axis
"""

import argparse
import logging
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from walkersim.certification.brute_force import compare
from walkersim.certification.corrected_counts import write_corrected_counts
from walkersim.certification.exact_search import search_exactly, write_rows
from walkersim.certification.gap_experiments import (
    paper_zone,
    run_masks,
    run_raised_limits,
    run_selected_with_gaps,
)
from walkersim.certification.rejected import reexamine_rejected
from walkersim.certification.selected_designs import (
    TABLE_HEIGHTS_km,
    check_designs,
    check_designs_strictly,
    selected_designs,
)
from walkersim.config.presets import load_preset
from walkersim.config.synthesis import SynthesisConfig
from walkersim.exact_coverage.exact_check import EARTH_AXIS_FRAME, PAPER_FRAME


def main(argv: Sequence[str] | None = None) -> int:
    """Run `walkersim certify` with the arguments after that word."""
    options = _parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    options.run(options)
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="walkersim certify", description=__doc__.splitlines()[0])
    checks = parser.add_subparsers(required=True, metavar="CHECK")

    search = checks.add_parser("search", help="smallest covering design per orbit height, decided exactly")
    search.add_argument("preset", help="regional_delta or star")
    search.add_argument(
        "--frame",
        choices=[PAPER_FRAME, EARTH_AXIS_FRAME],
        default=EARTH_AXIS_FRAME,
        help="see exact_check.py",
    )
    search.set_defaults(run=_search)

    designs = checks.add_parser("designs", help="exact verdict for the paper's designs and the stored sweeps")
    designs.set_defaults(run=_designs)

    strict = checks.add_parser("strict", help="sampled check with f_A = f_T = 1e-4; continues if stopped")
    strict.set_defaults(run=_strict)

    masks = checks.add_parser("masks", help="planted caps against the user grids of the stages")
    masks.set_defaults(run=lambda options: run_masks(_delta_search(), options.output))

    raised = checks.add_parser("planted-gaps", help="gaps of known size in covering designs")
    raised.set_defaults(
        run=lambda options: run_raised_limits(_delta_search(), options.output, options.threads)
    )

    accepted = checks.add_parser(
        "false-acceptance", help="selected designs with gaps, from other start times"
    )
    accepted.set_defaults(
        run=lambda options: run_selected_with_gaps(
            _delta_search(), options.data, options.output, options.threads
        )
    )

    rejected = checks.add_parser("rejected", help="rejected smaller designs from other start times")
    rejected.set_defaults(run=_rejected)

    counts = checks.add_parser("counts", help="table of all satellite counts, from the files of the checks")
    counts.set_defaults(run=lambda options: write_corrected_counts(options.data, options.output))

    brute = checks.add_parser("brute-force", help="the worst-point search against dense grids of users")
    brute.set_defaults(run=lambda options: compare(300, 0, options.output))

    for check in (designs, strict, accepted, counts):
        check.add_argument("--data", type=Path, default=Path("data"), help="folder with the stored results")
    for check in checks.choices.values():
        check.add_argument("--output", type=Path, required=True, metavar="FILE", help="CSV file to write")
        check.add_argument("--threads", type=int, default=3, metavar="N", help="default: %(default)s")
    return parser


def _delta_search() -> SynthesisConfig:
    """Return the sampled search whose claims are examined, with the published paper's rows of users."""
    return replace(load_preset("regional_delta"), verification="sampled", user_layout="rings")


def _search(options: argparse.Namespace) -> None:
    search_exactly(load_preset(options.preset), options.frame, options.output, options.threads)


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
        rows.append(reexamine_rejected(_delta_search(), height_km * 1e3, 300, 20, options.threads))
        write_rows(options.output, rows)
        logging.info("%s", rows[-1])


if __name__ == "__main__":
    raise SystemExit(main())
