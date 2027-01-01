"""The folder of a search for the best elevation.

    config.toml            the configuration
    heights/1000km.json    one per orbit height: the designs of each kind, and what is proven
    designs.csv            the designs of the printed table, lowest orbit first: the elevation that each
                           guarantees, and then the columns of the main search's designs.csv
    designs/...toml        each of them as a configuration for `walkersim simulate` and `walkersim view`, in
                           which a user is served from the guaranteed elevation upwards
    best_design.toml       a copy of the one with the highest elevation of all; of several, the lowest orbit

The JSON files are the result, and the others are made from them. The file of an orbit height is there as soon
as its search begins and is written again while it runs (`progress.py`), so whoever reads the folder of a
running or a stopped search learns what is proven so far.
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
from walkersim.synthesis.best_elevation.search import (
    ElevationAnswer,
    PlaneLimit,
    RatedDesign,
    one_step_above,
)
from walkersim.synthesis.sides import Side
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

    @property
    def is_finished(self) -> bool:
        """False while it is searched, and if the search was stopped: see `ElevationAnswer.planes_settled`."""
        return self.answer.is_finished


def not_searched_yet(kind: str, lowest_deg: float, fewest_at_horizon: int | None) -> KindResult:
    """Return the result of a kind before its search begins at the elevation `lowest_deg`."""
    nothing = ElevationAnswer((), (PlaneLimit(0, lowest_deg),), planes_settled=0)
    return KindResult(kind, nothing, fewest_at_horizon, 0.0)


@dataclass(frozen=True)
class HeightResult:
    """What a search found at one orbit height."""

    orbit_height_km: float
    kinds: tuple[KindResult, ...]
    uses_all: RatedDesign | None
    """The best design of all kinds with exactly the number of satellites asked for, None if there is none.
    It is looked for last, so nothing is known of it before the search is finished."""
    none_that_uses_all_reaches_deg: float
    """The other side of that. Without such a design, 0 if it is proven that there is none, and more if for
    some it could not be decided."""
    uses_all_time_s: float
    """How long it took to look for that design, if the best one has fewer satellites."""
    made_with: dict[str, Any]
    """Commit, package versions and number of processors."""
    is_finished: bool = True
    """False while it is searched, and if the search was stopped. All designs are proven all the same."""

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

    @property
    def planes_settled(self) -> int | None:
        """Every layout of every kind with so many planes or fewer is settled; None if all are."""
        settled = [kind.answer.planes_settled for kind in self.kinds if not kind.is_finished]
        return min(settled, default=None)

    @property
    def is_answered(self) -> bool:
        """Whether every kind was searched to its end. Then `best` is the answer, and at most what exactly all
        satellites do is still open."""
        return self.planes_settled is None

    @property
    def open_limits(self) -> list[PlaneLimit]:
        """The numbers of planes for which the two sides of the answer are more than a step apart, because a
        question could not be decided: there, none reaches the elevation given, and the best design with as
        many planes or fewer stays more than a step below it. So a number of planes is here too if an
        undecided layout raised the limit and no design with so many planes was found."""
        found: list[tuple[RatedDesign, PlaneLimit]] = []
        for num_planes in sorted({limit.num_planes for kind in self.kinds for limit in kind.answer.limits}):
            designs = [rated for rated in self.designs if rated.design.num_planes <= num_planes]
            if not designs or not self.is_settled(num_planes):
                continue
            limit_deg = self.none_reaches_deg(num_planes)
            is_known = found and (found[-1][0], found[-1][1].elevation_deg) == (designs[-1], limit_deg)
            if limit_deg > one_step_above(designs[-1].min_elevation_deg) and not is_known:
                found.append((designs[-1], PlaneLimit(num_planes, limit_deg)))
        return [limit for _, limit in found]

    def is_settled(self, num_planes: int) -> bool:
        """Return whether every layout of every kind with so many planes or fewer is settled."""
        return self.planes_settled is None or num_planes <= self.planes_settled

    def none_reaches_deg(self, num_planes: float = math.inf) -> float:
        """Return an elevation that no design of any kind reaches with up to `num_planes` planes. It is 90
        degrees where not all of them are settled, because the search is not finished."""
        return max(kind.answer.none_reaches_deg(num_planes) for kind in self.kinds)


@dataclass(frozen=True)
class BestElevationResult:
    """A search as read from its folder, whether it is over or not."""

    folder: Path
    config: BestElevationConfig
    heights: tuple[HeightResult, ...]
    """The orbit heights whose search has begun, lowest first."""

    @property
    def is_finished(self) -> bool:
        """Whether every orbit height was searched to its end."""
        return self.num_heights_finished == len(set(self.config.orbit_height_values_km()))

    @property
    def is_answered(self) -> bool:
        """Whether `best` is the answer, although what exactly all satellites do may still be open."""
        has_every_height = len(self.heights) == len(set(self.config.orbit_height_values_km()))
        return has_every_height and all(height.is_answered for height in self.heights)

    @property
    def num_heights_finished(self) -> int:
        """How many orbit heights were searched to their end."""
        return sum(height.is_finished for height in self.heights)

    @property
    def best(self) -> RatedDesign | None:
        """The design with the highest elevation of all orbit heights; of several, the lowest."""
        found = [height.best for height in self.heights if height.best is not None]
        return max(found, key=lambda rated: rated.min_elevation_deg, default=None)


def write_height(folder: Path, height: HeightResult) -> None:
    """Write the file of an orbit height."""
    text = json.dumps(asdict(height), indent=2, allow_nan=False) + "\n"
    write_atomically(
        height_path(folder, height.orbit_height_km), lambda path: path.write_text(text, encoding="utf-8")
    )


def read_search(folder: Path | str) -> BestElevationResult:
    """Read a search, finished or not."""
    folder = Path(folder)
    heights = [read_height(path) for path in (folder / "heights").glob("*.json")]
    heights.sort(key=lambda height: height.orbit_height_km)
    return BestElevationResult(folder, load_config(folder / "config.toml"), tuple(heights))


def read_height(path: Path) -> HeightResult:
    """Read what `write_height` wrote."""
    values = json.loads(path.read_text(encoding="utf-8"))
    kinds = []
    for kind in values["kinds"]:
        designs = tuple(_as_rated(rated) for rated in kind["answer"]["designs"])
        limits = tuple(PlaneLimit(**limit) for limit in kind["answer"]["limits"])
        answer = ElevationAnswer(designs, limits, kind["answer"].get("planes_settled"))
        kinds.append(KindResult(**kind | {"answer": answer}))
    uses_all = values["uses_all"] and _as_rated(values["uses_all"])
    return HeightResult(**values | {"kinds": tuple(kinds), "uses_all": uses_all})


def _as_rated(values: dict[str, Any]) -> RatedDesign:
    return RatedDesign(values["min_elevation_deg"], FoundDesign(**values["design"]))


def write_designs(search: BestElevationResult, side: Side | None = None) -> None:
    """Write designs.csv, the configurations in designs/, and best_design.toml. With a `side` of the equator,
    the users of the simulations stand there."""
    if search.best is None:
        return
    rows = [rated for height in search.heights for rated in height.designs]
    write_atomically(search.folder / "designs.csv", lambda path: _write_table(path, rows))
    folder = search.folder / "designs"
    folder.mkdir(exist_ok=True)
    for rated in rows:
        save_config(simulation_of(search.config, rated, side), folder / file_name(rated.design))
    names = {file_name(rated.design) for rated in rows}
    for path in folder.glob("*km_*.toml"):  # while a search runs, a better design takes the place of another
        if path.name not in names:
            path.unlink()
    best = simulation_of(search.config, search.best, side)
    write_atomically(search.folder / "best_design.toml", lambda path: save_config(best, path))


def _write_table(path: Path, designs: Iterable[RatedDesign]) -> None:
    columns = ["min_elevation_deg", *(field.name for field in fields(FoundDesign))]
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(
            {"min_elevation_deg": rated.min_elevation_deg, **asdict(rated.design)} for rated in designs
        )


def simulation_of(
    config: BestElevationConfig, rated: RatedDesign, side: Side | None = None
) -> SimulationConfig:
    """Return a day with a design, seen by users all over the region, or the same region on another `side` of
    the equator, who are served from its guaranteed elevation upwards."""
    return simulation_at_elevation(config.at_elevation(rated.min_elevation_deg), rated.design, side)
