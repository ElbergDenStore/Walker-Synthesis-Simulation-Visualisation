"""The files of an altitude sweep, and what can be computed from them.

A sweep writes one folder:

    config.toml                  the configuration
    altitudes/1000km.json        one per finished orbit height: designs, stage counts and times, and per
                                 number of satellites how many candidates were rejected, how soon and where
    altitudes/1000km.h5          every candidate simulated at that height, and why it was rejected (optional,
                                 `rejections.write_candidate_table`)
    optimal_constellations.csv   the smallest constellations, one row per orbit height and design kind
    summary.json                 seed, software, times and the totals over all orbit heights

The last two follow from the others and are written again after each orbit height. `walkersim synthesize
table` writes them again without a search, for example after a change of the rule that picks one design per
orbit height. The JSON file of an orbit height is written last, so an orbit height is finished exactly if that
file exists.
"""

import argparse
import csv
import io
import json
import os
import sys
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from walkersim.config.backhaul import service_requirement
from walkersim.config.result_folder import SEARCH, OtherContentError, check_folder
from walkersim.config.synthesis import SynthesisConfig
from walkersim.config.toml_files import load_stored_config
from walkersim.synthesis.analytical import sweep_walker_star
from walkersim.synthesis.evaluation import margin_text
from walkersim.synthesis.passing_designs import PassingDesign, representative_design
from walkersim.synthesis.rejections import SizeSummary, size_from_json

SAMPLED_EVIDENCE = (
    "This is evidence, not proof: users were tested at sampled places and times, and a gap between them goes "
    "unnoticed."
)
"""Said wherever a design is reported in which a sampled search found no gap."""


@dataclass(frozen=True)
class StageCount:
    """How many candidates one stage tested, how many passed, and the samples and time that took. A search
    that decides exactly has one stage, `exact`."""

    name: str
    num_entered: int
    num_passed: int
    num_samples: int
    """A sample is one place at one time. Summed over all candidates and start times."""
    evaluation_time_s: float

    @property
    def mean_num_samples(self) -> float | None:
        """Mean samples per candidate, or None if there was none."""
        return self.num_samples / self.num_entered if self.num_entered else None

    @property
    def mean_evaluation_time_s(self) -> float | None:
        """Mean time per candidate, or None if there was none."""
        return self.evaluation_time_s / self.num_entered if self.num_entered else None


@dataclass(frozen=True)
class AltitudeResult:
    """The outcome of the search at one orbit height."""

    orbit_height_km: float
    full_grid_size: int
    reduced_grid_size: int
    """Candidates that no greater orbit height had ruled out, see `sweep.candidates_left`."""
    stages: tuple[StageCount, ...]
    sizes: tuple[SizeSummary, ...]
    """Per number of satellites searched, fewest first: the rejected candidates in a few numbers."""
    wall_time_s: float
    passing: tuple[PassingDesign, ...]
    """All passing designs of the smallest size that has any; empty if nothing in the grid passes."""
    num_passed_in_total: int
    """Passing designs of all sizes evaluated; more than `passing` only if the target needed several sizes."""
    made_with: dict[str, Any]
    """Commit, package versions and number of threads."""
    undecided_indices: tuple[int, ...] = ()
    """Place in the full grid of each candidate for which the exact check found neither a proof nor a gap. If
    one of them is smaller than the passing designs, a smaller design may exist."""

    @property
    def selected(self) -> PassingDesign | None:
        """The design that stands for this orbit height, or None if nothing passes."""
        return representative_design(self.passing) if self.passing else None


@dataclass(frozen=True)
class SweepResult:
    """A sweep as read from its folder; unfinished if it has fewer altitudes than the configuration."""

    folder: Path
    config: SynthesisConfig
    altitudes: tuple[AltitudeResult, ...]
    """The finished orbit heights, highest first."""


@dataclass(frozen=True)
class FilterPerformance:
    """The numbers of the paper's multi-stage filtering table, summed over the orbit heights of a sweep."""

    num_altitudes: int
    full_grid_size: int
    reduced_grid_size: int
    stages: tuple[StageCount, ...]
    wall_time_s: float
    num_valid_designs: int
    num_undecided: int = 0
    """Candidates for which the exact check found neither a proof nor a gap."""


def altitude_path(folder: Path, orbit_height_km: float, suffix: str = ".json") -> Path:
    """Return the file of one orbit height."""
    return folder / "altitudes" / f"{orbit_height_km:g}km{suffix}"


def write_atomically(path: Path, write: Callable[[Path], object]) -> None:
    """Let `write` fill a temporary file, then rename it, so that `path` never holds half a file."""
    temporary = path.with_name(path.name + ".partial")
    write(temporary)
    os.replace(temporary, path)


def write_altitude(folder: Path, altitude: AltitudeResult) -> None:
    """Write the JSON file that marks an orbit height as finished, with one line per number of satellites."""
    size_lines = ",\n    ".join(json.dumps(asdict(size), allow_nan=False) for size in altitude.sizes)
    text = json.dumps({**asdict(altitude), "sizes": []}, indent=2, allow_nan=False)
    text = text.replace('"sizes": []', f'"sizes": [\n    {size_lines}\n  ]') + "\n"
    path = altitude_path(folder, altitude.orbit_height_km)
    write_atomically(path, lambda temporary: temporary.write_text(text, encoding="utf-8"))


def read_altitude(path: Path) -> AltitudeResult:
    """Read what `write_altitude` wrote."""
    values = json.loads(path.read_text(encoding="utf-8"))
    values["stages"] = tuple(StageCount(**stage) for stage in values["stages"])
    values["sizes"] = tuple(size_from_json(size) for size in values["sizes"])
    values["undecided_indices"] = tuple(values.get("undecided_indices", ()))
    values["passing"] = tuple(PassingDesign(**design) for design in values["passing"])
    return AltitudeResult(**values)


def read_sweep(folder: Path | str) -> SweepResult:
    """Read a sweep, finished or not."""
    folder = Path(folder)
    altitudes = [read_altitude(path) for path in (folder / "altitudes").glob("*.json")]
    altitudes.sort(key=lambda altitude: -altitude.orbit_height_km)
    return SweepResult(folder, load_stored_config(folder / "config.toml"), tuple(altitudes))


def filter_performance(folder: Path | str) -> FilterPerformance:
    """Add up what the filter stages did at all finished orbit heights of a sweep.

    The mean time of a stage is taken over all candidates that reached it.
    """
    altitudes = read_sweep(folder).altitudes
    stages = tuple(
        StageCount(
            name=per_altitude[0].name,
            num_entered=sum(stage.num_entered for stage in per_altitude),
            num_passed=sum(stage.num_passed for stage in per_altitude),
            num_samples=sum(stage.num_samples for stage in per_altitude),
            evaluation_time_s=sum(stage.evaluation_time_s for stage in per_altitude),
        )
        for per_altitude in zip(*(altitude.stages for altitude in altitudes), strict=True)
    )
    return FilterPerformance(
        num_altitudes=len(altitudes),
        full_grid_size=sum(altitude.full_grid_size for altitude in altitudes),
        reduced_grid_size=sum(altitude.reduced_grid_size for altitude in altitudes),
        stages=stages,
        wall_time_s=sum(altitude.wall_time_s for altitude in altitudes),
        num_valid_designs=sum(altitude.num_passed_in_total for altitude in altitudes),
        num_undecided=sum(len(altitude.undecided_indices) for altitude in altitudes),
    )


def write_overview(folder: Path) -> None:
    """Write optimal_constellations.csv and summary.json from the files of the finished orbit heights."""
    sweep = read_sweep(folder)
    table = _optimal_constellations(sweep)
    write_atomically(folder / "optimal_constellations.csv", lambda path: path.write_text(table, "utf-8"))

    is_sampled = sweep.config.verification == "sampled"
    software = [altitude.made_with for altitude in sweep.altitudes]
    summary = {
        "kind": sweep.config.kind,
        "verification": sweep.config.verification,
        "seed": sweep.config.seed if is_sampled else None,
        "num_altitudes_in_config": len(sweep.config.orbit_height_values_km()),
        "filter_performance": asdict(filter_performance(folder)),
        # One entry, unless the sweep was resumed with other software or another number of threads.
        "made_with": [entry for i, entry in enumerate(software) if entry not in software[:i]],
    }
    if is_sampled:
        summary["evidence"] = SAMPLED_EVIDENCE
    # A summary without this entry is of a search in which every satellite could serve.
    if sweep.config.backhaul is not None:
        summary["service_requirement"] = service_requirement(sweep.config.backhaul)
    _write_json(folder / "summary.json", summary)


def _optimal_constellations(sweep: SweepResult) -> str:
    """Return the table of the smallest constellations, lowest orbit first.

    The first seven columns are those of data/optimal_constellations.csv. `constellation_type` is
    `walker_star_analytical` for the street-of-coverage formula, and `walker_delta` or
    `walker_star_numerical` for the result of the search, of which `representative_design` picks one.
    `margin_deg` is its proven margin, empty in a sampled search and for the formula. The last three columns
    describe all designs of that size that passed, whatever their planes and phasing: their
    number, and their lowest and highest inclination.
    """
    file = io.StringIO()
    writer = csv.writer(file, lineterminator="\n")
    writer.writerow(
        "orbit_height_km constellation_type num_planes sats_per_plane num_sats inclination_deg phasing "
        "margin_deg num_passing min_passing_inclination_deg max_passing_inclination_deg".split()
    )
    numerical_type = "walker_delta" if sweep.config.kind == "delta" else "walker_star_numerical"
    for altitude in reversed(sweep.altitudes):
        star = _analytical_star(sweep.config, altitude.orbit_height_km)
        if star is not None:
            writer.writerow(
                [f"{altitude.orbit_height_km:g}", "walker_star_analytical", *_columns(star), *[""] * 4]
            )
        if altitude.selected is not None:
            inclinations_deg = [design.inclination_deg for design in altitude.passing]
            writer.writerow(
                [
                    f"{altitude.orbit_height_km:g}",
                    numerical_type,
                    *_columns(altitude.selected),
                    margin_text(altitude.selected.margin_deg),
                    len(inclinations_deg),
                    min(inclinations_deg),
                    max(inclinations_deg),
                ]
            )
    return file.getvalue()


@lru_cache(maxsize=1024)
def _analytical_star(config: SynthesisConfig, orbit_height_km: float) -> Any:
    """Return the polar Star of the street-of-coverage formula, or None where the formula does not apply.

    It needs a region north of the equator, and knows nothing about ground stations or about more than one
    satellite in view. The result is kept, because the overview is written again after every orbit height.
    """
    southern_edge_deg = config.latitude_range_deg[0]
    if southern_edge_deg < 0 or config.backhaul is not None or config.min_satellites_in_view > 1:
        return None
    return sweep_walker_star([orbit_height_km * 1e3], southern_edge_deg, config.min_elevation_deg).designs[0]


def _columns(design: Any) -> list[float]:
    """Return the columns that describe one design."""
    return [
        design.num_planes,
        design.sats_per_plane,
        design.num_sats,
        design.inclination_deg,
        design.phasing,
    ]


def _write_json(path: Path, values: dict[str, Any]) -> None:
    text = json.dumps(values, indent=2, allow_nan=False) + "\n"
    write_atomically(path, lambda temporary: temporary.write_text(text, encoding="utf-8"))


def main(arguments: Sequence[str] | None = None) -> int:
    """Run `walkersim synthesize table` with the arguments after those words."""
    parser = argparse.ArgumentParser(
        prog="walkersim synthesize table",
        description="Write optimal_constellations.csv and summary.json of a sweep again, from its files per "
        "orbit height. Nothing is searched again.",
    )
    parser.add_argument("folder", type=Path, metavar="DIR", help="folder of a sweep, finished or not")
    folder = parser.parse_args(arguments).folder
    try:
        check_folder(folder, SEARCH)
        if not any((folder / "altitudes").glob("*.json")):
            raise ValueError(f"{folder} holds no finished orbit height")
        write_overview(folder)
    except OtherContentError as error:
        print(
            f"walkersim synthesize table: {error}. Give the folder of a search, which "
            "walkersim synthesize grid writes",
            file=sys.stderr,
        )
        return 1
    except (ValueError, OSError) as error:
        print(f"walkersim synthesize table: {error}", file=sys.stderr)
        return 1
    print(f"Wrote {folder / 'optimal_constellations.csv'} and {folder / 'summary.json'}")
    return 0
