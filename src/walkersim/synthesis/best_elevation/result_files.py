"""The folder of a search for the best elevation.

    config.toml            the configuration
    heights/1000km.json    one per finished orbit height: the designs of each kind, and what is proven
    designs.csv            the designs of the printed table, lowest orbit first: the elevation that each
                           guarantees, and then the columns of the main search's designs.csv
    designs/...toml        each of them as a configuration for `walkersim simulate` and `walkersim view`, in
                           which a user is served from the guaranteed elevation upwards
    best_design.toml       a copy of the one with the highest elevation of all; of several, the lowest orbit

The JSON files are the result. The others are made from them, again after each orbit height.
"""

import csv
import json
import math
from collections.abc import Iterable
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any

from walkersim.config.simulation import SimulationConfig
from walkersim.config.smallest_search import BestElevationConfig
from walkersim.config.toml_files import load_config, save_config
from walkersim.synthesis.best_elevation.search import ElevationAnswer, PlaneLimit, RatedDesign
from walkersim.synthesis.smallest.found_design import FoundDesign
from walkersim.synthesis.smallest.result_files import file_name, height_path
from walkersim.synthesis.smallest.result_files import simulation_of as simulation_at_elevation
from walkersim.synthesis.sweep_files import write_atomically


@dataclass(frozen=True)
class KindResult:
    """What is known of one kind of constellation at one orbit height."""

    kind: str
    answer: ElevationAnswer
    """With at most the number of satellites asked for."""
    fewest_at_horizon: int | None
    """With fewer satellites than this nothing covers, however low a satellite may stand; None if no number is
    enough. A bound: more may be needed."""
    search_time_s: float


@dataclass(frozen=True)
class HeightResult:
    """What a search found at one orbit height."""

    orbit_height_km: float
    kinds: tuple[KindResult, ...]
    uses_all: RatedDesign | None
    """The best design of all kinds with exactly the number of satellites asked for, None if there is none."""
    none_that_uses_all_reaches_deg: float
    """The other side of that."""
    uses_all_time_s: float
    """How long it took to look for that design, if the best one has fewer satellites."""
    made_with: dict[str, Any]
    """Commit, package versions and number of processors."""

    @property
    def designs(self) -> list[RatedDesign]:
        """The designs of all kinds of which none has as few planes and as high an elevation as another; the
        fewest planes first."""
        kept: list[RatedDesign] = []
        everything = [rated for kind in self.kinds for rated in kind.answer.designs]
        for rated in sorted(everything, key=lambda one: (one.design.num_planes, -one.min_elevation_deg)):
            if not kept or rated.min_elevation_deg > kept[-1].min_elevation_deg:
                kept.append(rated)
        return kept

    @property
    def best(self) -> RatedDesign | None:
        """The design with the highest elevation, or None if there is none."""
        return self.designs[-1] if self.designs else None

    def none_reaches_deg(self, num_planes: float = math.inf) -> float:
        """Return an elevation that no design of any kind reaches with up to `num_planes` planes."""
        return max(kind.answer.none_reaches_deg(num_planes) for kind in self.kinds)


@dataclass(frozen=True)
class BestElevationResult:
    """A search as read from its folder; unfinished if it has fewer heights than the configuration."""

    folder: Path
    config: BestElevationConfig
    heights: tuple[HeightResult, ...]
    """The finished orbit heights, lowest first."""

    @property
    def best(self) -> RatedDesign | None:
        """The design with the highest elevation of all orbit heights; of several, the lowest."""
        found = [height.best for height in self.heights if height.best is not None]
        return max(found, key=lambda rated: rated.min_elevation_deg, default=None)


def write_height(folder: Path, height: HeightResult) -> None:
    """Write the file that marks an orbit height as finished, and what follows from all of them."""
    text = json.dumps(asdict(height), indent=2, allow_nan=False) + "\n"
    write_atomically(
        height_path(folder, height.orbit_height_km), lambda path: path.write_text(text, encoding="utf-8")
    )
    write_designs(read_search(folder))


def read_search(folder: Path | str) -> BestElevationResult:
    """Read a search, finished or not."""
    folder = Path(folder)
    heights = [_read_height(path) for path in (folder / "heights").glob("*.json")]
    heights.sort(key=lambda height: height.orbit_height_km)
    return BestElevationResult(folder, load_config(folder / "config.toml"), tuple(heights))


def _read_height(path: Path) -> HeightResult:
    values = json.loads(path.read_text(encoding="utf-8"))
    kinds = []
    for kind in values["kinds"]:
        designs = tuple(_as_rated(rated) for rated in kind["answer"]["designs"])
        limits = tuple(PlaneLimit(**limit) for limit in kind["answer"]["limits"])
        kinds.append(KindResult(**kind | {"answer": ElevationAnswer(designs, limits)}))
    uses_all = values["uses_all"] and _as_rated(values["uses_all"])
    return HeightResult(**values | {"kinds": tuple(kinds), "uses_all": uses_all})


def _as_rated(values: dict[str, Any]) -> RatedDesign:
    return RatedDesign(values["min_elevation_deg"], FoundDesign(**values["design"]))


def write_designs(search: BestElevationResult) -> None:
    """Write designs.csv, the configurations in designs/, and best_design.toml."""
    if search.best is None:
        return
    rows = [rated for height in search.heights for rated in height.designs]
    write_atomically(search.folder / "designs.csv", lambda path: _write_table(path, rows))
    (search.folder / "designs").mkdir(exist_ok=True)
    for rated in rows:
        save_config(simulation_of(search.config, rated), search.folder / "designs" / file_name(rated.design))
    best = simulation_of(search.config, search.best)
    write_atomically(search.folder / "best_design.toml", lambda path: save_config(best, path))


def _write_table(path: Path, designs: Iterable[RatedDesign]) -> None:
    columns = ["min_elevation_deg", *(field.name for field in fields(FoundDesign))]
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(
            {"min_elevation_deg": rated.min_elevation_deg, **asdict(rated.design)} for rated in designs
        )


def simulation_of(config: BestElevationConfig, rated: RatedDesign) -> SimulationConfig:
    """Return a day with a design, seen by users all over the region who are served from its guaranteed
    elevation upwards."""
    return simulation_at_elevation(config.at_elevation(rated.min_elevation_deg), rated.design)
