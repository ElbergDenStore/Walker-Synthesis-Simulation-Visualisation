"""The stored result of one grid search, small enough to keep in the repository, for the figures to read.

    result = gridsearch(config, orbit_height_m=1000e3, num_threads=3)
    write_gridsearch(result, "data/gridsearch/my_search", num_threads=3)

The folder holds:

    config.toml            the configuration of the search
    passing_designs.csv    the designs that passed, with their proven margin or, from a sampled search, their
                           coverage in each stage
    tiers.csv              for each satellite count: candidates evaluated, and passed per stage
    sizes.json             for each satellite count: how soon and where rejected candidates had a gap
    summary.json           orbit height, stage counts, times, and how the result was made

The candidates that failed are not stored one by one. The search evaluates every candidate up to the last
satellite count in `tiers.csv`, so `read_gridsearch` can list them again from the configuration.
"""

import csv
import json
import os
import platform
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from walkersim.config import save_config
from walkersim.config.result_folder import GRIDSEARCH, GRIDSEARCH_FILE, check_folder
from walkersim.config.synthesis import SynthesisConfig
from walkersim.config.toml_files import load_stored_config
from walkersim.provenance import git_state, package_versions
from walkersim.synthesis.candidates import candidate_grid
from walkersim.synthesis.gridsearch_result import GridsearchResult


@dataclass(frozen=True, eq=False)
class StoredGridsearch:
    """What the figures need to know about a grid search."""

    config: SynthesisConfig
    orbit_height_m: float
    evaluated: np.ndarray
    """Every candidate that was tested, `[candidate]` of `CANDIDATE_DTYPE`, the smallest first."""
    passing: np.ndarray
    """Those that passed every stage, in the same form and order."""


def write_gridsearch(result: GridsearchResult, folder: Path | str, num_threads: int) -> None:
    """Write the folder described above. Call it right after the search: it records the current commit.

    An older grid search in the folder is replaced; a folder that holds anything else is a FileExistsError.
    """
    git = git_state()  # before the new files count as changes
    folder = Path(folder)
    check_folder(folder, GRIDSEARCH)
    folder.mkdir(parents=True, exist_ok=True)
    save_config(result.config, folder / "config.toml")
    result.passing_to_csv(folder / "passing_designs.csv")
    _write_tiers(result, folder / GRIDSEARCH_FILE)
    sizes = [asdict(size) for size in result.sizes]
    (folder / "sizes.json").write_text(json.dumps(sizes, indent=2) + "\n", encoding="utf-8")
    summary = {
        "orbit_height_m": result.orbit_height_m,
        "verification": result.config.verification,
        "seed": result.config.seed if result.config.verification == "sampled" else None,
        "full_grid_size": result.full_grid_size,
        "reduced_grid_size": result.reduced_grid_size,
        "num_evaluated": len(result.candidates),
        "num_passing": len(result.passing),
        "num_undecided": len(result.undecided_indices),
        "stages": [
            {
                "name": name,
                "num_entered": int(num_entered),
                "num_passed": int(num_passed),
                "num_samples": int(num_samples),
                "total_evaluation_time_s": round(float(time_s), 1),
            }
            for name, num_entered, num_passed, num_samples, time_s in zip(
                result.stage_names,
                result.num_entered,
                result.num_passed,
                result.num_samples.sum(axis=0),
                np.nansum(result.evaluation_time_s, axis=0),
                strict=True,
            )
        ],
        "wall_time_s": round(result.wall_time_s, 1),
        "num_threads": num_threads,
        "machine": {"platform": platform.platform(), "num_processors": os.cpu_count()},
        "git": git,
        "versions": package_versions(),
    }
    (folder / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


def read_gridsearch(folder: Path | str) -> StoredGridsearch:
    """Read what `write_gridsearch` wrote."""
    folder = Path(folder)
    config = load_stored_config(folder / "config.toml")
    summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
    tier_sizes = [int(row["num_sats"]) for row in _read_rows(folder / GRIDSEARCH_FILE)]

    grid = candidate_grid(config)
    # A candidate's index is its row in the full grid.
    passing_index = [int(row["index"]) for row in _read_rows(folder / "passing_designs.csv")]
    return StoredGridsearch(
        config=config,
        orbit_height_m=summary["orbit_height_m"],
        evaluated=grid[np.isin(grid["num_sats"], tier_sizes)],
        passing=grid[passing_index],
    )


def _write_tiers(result: GridsearchResult, path: Path) -> None:
    """Write one line per satellite count."""
    num_sats = result.candidates["num_sats"]
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["num_sats", "num_evaluated", *[f"passed_{name}" for name in result.stage_names]])
        for size in np.unique(num_sats):
            passed_in_tier = result.passed[num_sats == size]
            writer.writerow([size, len(passed_in_tier), *passed_in_tier.sum(axis=0)])


def _read_rows(path: Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))
