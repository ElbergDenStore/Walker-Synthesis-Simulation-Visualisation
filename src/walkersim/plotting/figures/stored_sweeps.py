"""The altitude sweeps stored in the repository, and what a figure records about the sweep it shows.

A figure of the Walker Deltas reads a table of designs (`--sweep CSV`). By default that is the sweep of this
program. The sweep behind the published paper, made with MATLAB, is `data/paper_delta_sweep.csv`.

The folder `data/` is part of the repository, but not of an installed package, which therefore needs
`--sweep`.
"""

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from walkersim.plotting.figures.designs import WalkerDesign, read_designs

REPOSITORY = Path(__file__).parents[4]
DELTA_SWEEP_FOLDER = REPOSITORY / "data/sweeps/regional_delta"
STAR_SWEEP_FOLDER = REPOSITORY / "data/sweeps/star"
DELTA_SWEEP = DELTA_SWEEP_FOLDER / "optimal_constellations.csv"
PAPER_SWEEP = REPOSITORY / "data/paper_delta_sweep.csv"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the option that names another table of Walker Deltas."""
    parser.add_argument(
        "--sweep",
        type=Path,
        default=DELTA_SWEEP,
        metavar="CSV",
        help="Walker Deltas of an altitude sweep for the region of the preset regional_delta; the published "
        "paper's are in data/paper_delta_sweep.csv",
    )


@dataclass(frozen=True)
class SweepOrigin:
    """How a sweep was made, for the sidecar of a figure."""

    path: str
    """Relative to the repository if the sweep is stored there."""
    seed: int | None
    commit: str | None
    """The version of this program that searched; several, separated by commas, if the sweep was resumed."""
    made_by: str

    def sentence(self) -> str:
        """Return the origin as a sentence, for notes."""
        return f"{self.path}, {self.made_by} (seed: {self.seed}, commit: {self.commit})"


def sweep_origin(path: Path) -> SweepOrigin:
    """Return the origin of a sweep, given as its folder or as the table in it."""
    resolved = path.resolve()
    in_repository = resolved.is_relative_to(REPOSITORY)
    shown_path = resolved.relative_to(REPOSITORY).as_posix() if in_repository else str(path)
    if resolved == PAPER_SWEEP:
        return SweepOrigin(
            shown_path, None, None, "the MATLAB sweep of 2026-05-22 behind the published paper, not seeded"
        )

    summary_path = (path if path.is_dir() else path.parent) / "summary.json"
    if not summary_path.is_file():
        return SweepOrigin(shown_path, None, None, "a table without a record of how it was made")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    commits = dict.fromkeys(_commit(entry["git"]) for entry in summary["made_with"])
    return SweepOrigin(shown_path, summary["seed"], ", ".join(commits), "a sweep of this program")


def read_deltas(sweep: Path) -> list[WalkerDesign]:
    """Return the Walker Deltas of a sweep, lowest orbit first."""
    if not sweep.is_file():
        raise SystemExit(f"--sweep {sweep}: there is no such file. {_WHERE_SWEEPS_ARE}")
    return read_designs(sweep, "walker_delta")


def check_sweep_folder(folder: Path) -> None:
    """Stop with a message if `folder` is not the folder of a sweep."""
    if not (folder / "optimal_constellations.csv").is_file():
        raise SystemExit(f"--sweep {folder}: this is not the folder of a sweep. {_WHERE_SWEEPS_ARE}")


def option_unless_default(sweep: Path, default: Path) -> Path | None:
    """Return `sweep` for the command line in the sidecar, or None if it need not be given."""
    return None if sweep == default else sweep


_WHERE_SWEEPS_ARE = (
    "The stored sweeps are in data/sweeps/ of the repository, not in an installed package; "
    "`walkersim synthesize numerical` makes a new one."
)


def _commit(git: dict[str, Any]) -> str:
    return f"{git['commit']}{' with uncommitted changes' if git['dirty'] else ''}"
