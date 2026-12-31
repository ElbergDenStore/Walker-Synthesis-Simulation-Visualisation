"""Verdicts for every design that was selected: the paper's 71, and all passing designs of the stored sweeps.

Each design is judged in the axes it was searched in: the paper's in the axes of the year 2000, all others
about the Earth's own axis.

`selected_designs` collects them; `check_designs` writes one row per design with the exact margin in both
choices of axes and the size of the gaps. `check_designs_strictly` adds the sampled check for some of them.
"""

import csv
import logging
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from functools import partial
from pathlib import Path

from walkersim.certification.exact_search import design_columns, write_rows
from walkersim.certification.gap_size import measure_gaps
from walkersim.certification.strict_check import check_strictly
from walkersim.exact_coverage.exact_check import (
    EARTH_AXIS_FRAME,
    PAPER_FRAME,
    Design,
    ZoneRequirement,
    check_exactly,
    is_confirmed_by_simulation,
)
from walkersim.synthesis.sweep_files import read_sweep

logger = logging.getLogger(__name__)

TABLE_HEIGHTS_km = (500, 700, 1000, 1200)
"""The orbit heights of the paper's comparison table."""
NUM_STARTS_AT_TABLE_HEIGHTS = 3
EXACT_SEARCH_DESIGNS = Path("certificate") / "exact_delta_earth_axis_designs.csv"


@dataclass(frozen=True)
class SelectedDesign:
    """A design and where it was selected."""

    source: str
    """`paper`, the folder name of the sweep, or `exact_search`."""
    is_shown: bool
    """Whether it is the one design shown for its orbit height; the paper lists no others."""
    design: Design

    @property
    def earth_frame(self) -> str:
        """The axes in which the design was searched."""
        return PAPER_FRAME if self.source == "paper" else EARTH_AXIS_FRAME


def selected_designs(data_folder: Path) -> list[SelectedDesign]:
    """Return the paper's Deltas, all passing designs of both stored sweeps, and the exact search's best.

    Of the smallest covering designs that the exact search found, the one with the largest margin is listed.
    """
    selected = [
        SelectedDesign("paper", True, design)
        for design in _read_designs(data_folder / "paper_delta_sweep.csv", "walker_delta", "delta")
    ]
    for name, constellation_type, kind in (
        ("regional_delta", "walker_delta", "delta"),
        ("star", "walker_star_numerical", "star"),
    ):
        folder = data_folder / "sweeps" / name
        shown = set(_read_designs(folder / "optimal_constellations.csv", constellation_type, kind))
        for altitude in reversed(read_sweep(folder).altitudes):
            for passing in altitude.passing:
                design = Design(
                    kind,
                    altitude.orbit_height_km * 1e3,
                    passing.inclination_deg,
                    passing.num_planes,
                    passing.sats_per_plane,
                    passing.phasing,
                )
                selected.append(SelectedDesign(name, design in shown, design))
    return selected + _best_of_exact_search(data_folder / EXACT_SEARCH_DESIGNS)


def _best_of_exact_search(path: Path) -> list[SelectedDesign]:
    best: dict[str, dict] = {}
    for row in read_rows(path):
        height = row["orbit_height_km"]
        if height not in best or float(row["lowest_margin_deg"]) > float(best[height]["lowest_margin_deg"]):
            best[height] = row
    return [
        SelectedDesign("exact_search", True, _design_in_row(row, "delta")) for row in reversed(best.values())
    ]


def check_designs(
    selected: Iterable[SelectedDesign], zone: ZoneRequirement, path: Path, num_processes: int
) -> None:
    """Write the exact verdict of each design."""
    with ProcessPoolExecutor(num_processes) as processes:
        write_rows(path, list(processes.map(partial(_exact_row, zone), selected, chunksize=8)))


def _exact_row(zone: ZoneRequirement, selected: SelectedDesign) -> dict:
    """Return the columns of one design; all but the last two belong to the axes it was searched in."""
    zone = replace(zone, earth_frame=selected.earth_frame)
    other_frame = PAPER_FRAME if selected.earth_frame == EARTH_AXIS_FRAME else EARTH_AXIS_FRAME
    verdict = check_exactly(selected.design, zone)
    in_other_axes = check_exactly(selected.design, replace(zone, earth_frame=other_frame))
    gaps = measure_gaps(selected.design, zone)
    return {
        "source": selected.source,
        "is_shown": selected.is_shown,
        **design_columns(selected.design),
        "earth_frame": zone.earth_frame,
        "verdict": verdict_text(verdict.is_covered_for_a_year, verdict.is_covered),
        "lowest_margin_deg": f"{verdict.lowest_margin_deg:.4f}",
        "worst_latitude_deg": f"{verdict.latitude_deg:.4f}",
        "worst_longitude_deg": f"{verdict.longitude_deg:.4f}",
        "worst_seconds_after_start": f"{verdict.seconds_since_start:.3f}",
        "gap_confirmed_by_simulation": verdict.has_gap
        and is_confirmed_by_simulation(selected.design, zone, verdict),
        "gap_area_time_share": f"{gaps.area_time_share:.3g}",
        "gap_area_share": f"{gaps.area_share:.3g}",
        "gap_time_share": f"{gaps.time_share:.3g}",
        "verdict_in_other_axes": verdict_text(in_other_axes.is_covered_for_a_year, in_other_axes.is_covered),
        "lowest_margin_in_other_axes_deg": f"{in_other_axes.lowest_margin_deg:.4f}",
    }


def verdict_text(is_covered_for_a_year: bool, is_covered: bool) -> str:
    """Return the verdict as written in the files."""
    if is_covered_for_a_year:
        return "covers"
    return "covers at start date only" if is_covered else "gap"


def check_designs_strictly(
    selected: Iterable[SelectedDesign], zone: ZoneRequirement, path: Path, num_threads: int
) -> None:
    """Run the sampled strict check and add one row per simulation to the file; rows that exist are kept.

    At the table heights every shown design is simulated from several start times with the paper's step, and
    once with the short step. At the other heights the paper's designs are simulated once.
    """
    rows = read_rows(path)
    done = {_run_key(row) for row in rows}
    for one, grid_name, start_number in _strict_runs(list(selected)):
        run = {
            "kind": one.design.kind,
            **design_columns(one.design),
            "earth_frame": one.earth_frame,
            "time_grid": grid_name,
            "start_number": start_number,
        }
        if _run_key(run) in done:
            continue
        result = check_strictly(
            one.design, replace(zone, earth_frame=one.earth_frame), grid_name, start_number, num_threads
        )
        rows.append(run | asdict(result))
        done.add(_run_key(run))
        write_rows(path, rows)
        logger.info("%s: %d uncovered samples", run, result.num_uncovered_samples)


def _strict_runs(selected: list[SelectedDesign]) -> list[tuple[SelectedDesign, str, int]]:
    """Return design, time grid and number of the start time of every strict simulation, in order."""
    shown = [one for one in selected if one.is_shown and one.design.orbit_height_m / 1e3 in TABLE_HEIGHTS_km]
    elsewhere = [one for one in selected if one.source == "paper" and one not in shown]
    return [
        *((one, "paper_step", number) for one in shown for number in range(NUM_STARTS_AT_TABLE_HEIGHTS)),
        *((one, "short_step", 0) for one in shown),
        *((one, "paper_step", 0) for one in elsewhere),
    ]


def _run_key(row: dict) -> tuple[str, ...]:
    """Return what identifies one simulation: the design, the time grid and the start time."""
    design = ("kind", "orbit_height_km", "num_planes", "sats_per_plane", "phasing", "inclination_deg")
    names = (*design, "earth_frame", "time_grid", "start_number")
    return tuple(str(row[name]) for name in names)


def read_rows(path: Path) -> list[dict]:
    """Return the rows of a CSV file, without lines that start with #; none if there is no file."""
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(line for line in file if not line.startswith("#")))


def _read_designs(path: Path, constellation_type: str, kind: str) -> list[Design]:
    """Return the designs of one type from a table of constellations, lowest orbit first."""
    return [
        _design_in_row(row, kind)
        for row in read_rows(path)
        if row["constellation_type"] == constellation_type
    ]


def _design_in_row(row: dict, kind: str) -> Design:
    return Design(
        kind,
        float(row["orbit_height_km"]) * 1e3,
        float(row["inclination_deg"]),
        int(row["num_planes"]),
        int(row["sats_per_plane"]),
        float(row["phasing"]),
    )
