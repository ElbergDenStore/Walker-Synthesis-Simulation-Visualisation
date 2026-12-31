"""One table of satellite counts per orbit height: the paper's, the sampled sweep's and the exact ones.

The sampled sweeps are no longer in `data/sweeps/`, where the exact search took their place. They are in the
git history; the message of `SampledSweepMissing` says how to get them.
"""

import json
from pathlib import Path

from walkersim.certification.exact_search import write_rows
from walkersim.certification.selected_designs import read_rows

PAPER_AXES = "year_2000_axes"
EARTH_AXIS = "earth_axis"
"""How the files of the exact search are named, see data/certificate/README.md."""


LAST_COMMIT_WITH_SAMPLED_SWEEPS = "a1999882"


class SampledSweepMissing(ValueError):
    """The folder holds exact sweeps, whose counts must not appear as those of the sampled ones."""


def write_corrected_counts(data_folder: Path, path: Path) -> None:
    """Join the stored tables by orbit height, lowest first. The sweeps in the folder must be sampled ones."""
    _check_that_the_sweeps_are_sampled(data_folder / "sweeps")
    certificate = data_folder / "certificate"
    exact = {
        (kind, axes): _counts(certificate / f"exact_{kind}_{axes}.csv", "smallest_num_sats")
        for kind in ("delta", "star")
        for axes in (PAPER_AXES, EARTH_AXIS)
    }
    paper_file = data_folder / "paper_delta_sweep.csv"
    paper_star = _counts(paper_file, "num_sats", "walker_star_analytical")
    paper_delta = _counts(paper_file, "num_sats", "walker_delta")
    sweeps = data_folder / "sweeps"
    delta = _counts(sweeps / "regional_delta" / "optimal_constellations.csv", "num_sats", "walker_delta")
    star = _counts(sweeps / "star" / "optimal_constellations.csv", "num_sats", "walker_star_numerical")
    checked = read_rows(certificate / "designs.csv")
    paper_design = {float(row["orbit_height_km"]): row for row in checked if row["source"] == "paper"}
    best_design = {float(row["orbit_height_km"]): row for row in checked if row["source"] == "exact_search"}

    rows = []
    for height_km, count in paper_delta.items():
        best = best_design[height_km]
        rows.append(
            {
                "orbit_height_km": f"{height_km:g}",
                "delta_paper": count,
                "delta_sampled_sweep": delta[height_km],
                "delta_exact_earth_axis": exact["delta", EARTH_AXIS][height_km],
                "delta_exact_year_2000_axes": exact["delta", PAPER_AXES][height_km],
                "paper_design_verdict": paper_design[height_km]["verdict"],
                "paper_design_margin_deg": paper_design[height_km]["lowest_margin_deg"],
                "best_design": f"{best['num_planes']} x {best['sats_per_plane']}, F = {best['phasing']}, "
                f"{float(best['inclination_deg']):.2f} deg",
                "best_design_margin_deg": best["lowest_margin_deg"],
                "star_formula_paper": paper_star[height_km],
                "star_sampled_sweep": star[height_km],
                "star_exact_earth_axis": exact["star", EARTH_AXIS][height_km],
                "star_exact_year_2000_axes": exact["star", PAPER_AXES][height_km],
            }
        )
    write_rows(path, rows)


def _check_that_the_sweeps_are_sampled(folder: Path) -> None:
    for name in ("regional_delta", "star"):
        summary = json.loads((folder / name / "summary.json").read_text(encoding="utf-8"))
        # A summary without this entry is older than the exact search.
        if summary.get("verification", "sampled") != "sampled":
            raise SampledSweepMissing(
                f"{folder / name} was decided exactly, and this table compares with the sampled sweeps. They "
                f"are in commit {LAST_COMMIT_WITH_SAMPLED_SWEEPS}: git worktree add ../sampled "
                f"{LAST_COMMIT_WITH_SAMPLED_SWEEPS}, then --data ../sampled/data"
            )


def _counts(path: Path, column: str, constellation_type: str | None = None) -> dict[float, int]:
    """Return the number of satellites per orbit height."""
    return {
        float(row["orbit_height_km"]): int(row[column])
        for row in read_rows(path)
        if constellation_type in (None, row.get("constellation_type"))
    }
