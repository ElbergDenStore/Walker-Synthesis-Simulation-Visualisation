"""The folder of a search for the smallest constellations.

    config.toml             the configuration
    heights/1000km.json     one per orbit height: the designs of each kind, and how the search went
    designs.csv             all these designs in one table, lowest orbit first
    designs/...toml         each design that no other beats in both satellites and planes, as a configuration
                            for `walkersim simulate` and `walkersim view`: 1000km_delta_4x14.toml has 4
                            planes of 14
    smallest_design.toml    a copy of the one with the fewest satellites of all; of several, the lowest orbit

The JSON files are the result, and the others are made from them. The file of an orbit height is there as soon
as its search begins and is written again while it runs (`progress.py`), so whoever reads the folder of a
running or a stopped search learns what is proven so far.
"""

import csv
import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any

from walkersim.config.simulation import SimulationConfig, UserConfig
from walkersim.config.smallest_search import SmallestSearchConfig
from walkersim.config.toml_files import load_config, save_config
from walkersim.exact_coverage.exact_check import ZoneRequirement
from walkersim.geometry.northern_image import northern_image_deg
from walkersim.synthesis.sides import Side, region_on_side
from walkersim.synthesis.smallest.found_design import FoundDesign, unbeaten
from walkersim.synthesis.sweep_files import write_atomically

NUM_USERS = 600
"""In the simulation of a design: enough for a map without empty areas."""
DURATION_S = 86_400.0
"""One day, in which every place meets very nearly every arrangement of the satellites."""
SAMPLE_TIME_S = 60.0


@dataclass(frozen=True)
class KindResult:
    """What is known of one kind of constellation at one orbit height."""

    kind: str
    designs: tuple[FoundDesign, ...]
    """The fewest satellites first, each with fewer planes than the one before. Empty if nothing covers."""
    lower_bound: int | None
    """Fewer satellites are never enough, by a closed argument (`size_bound.py`). None if no number is."""
    searched_to: int
    """Every size up to here is settled, above the smallest design for fewer planes only."""
    planes_that_never_cover: tuple[int, ...]
    """So many planes leave a gap however many satellites they hold."""
    num_undecided: int
    """Layouts smaller than the smallest design for which neither a covering design nor a gap at every choice
    of angles could be shown. So a smaller design may exist."""
    undecided_planes: tuple[int, ...]
    """Numbers of planes, fewer than those of the last design, that were given up at such a layout."""
    num_layouts: int
    """How many were settled at this height; the others had been at a greater one, or are below the bound."""
    search_time_s: float
    is_finished: bool = True
    """False while it is searched, and if the search was stopped. `designs` and `searched_to` then say what is
    proven so far: the first design is the smallest one all the same, but some with fewer planes may be
    missing. Without a design, `searched_to` satellites or fewer are not enough."""


def not_searched_yet(kind: str) -> KindResult:
    """Return the result of a kind before its search begins: nothing is known."""
    return KindResult(kind, (), 1, 0, (), 0, (), 0, 0.0, is_finished=False)


@dataclass(frozen=True)
class HeightResult:
    """What a search found at one orbit height."""

    orbit_height_km: float
    kinds: tuple[KindResult, ...]
    has_best_margins: bool
    """False as long as the designs are the first ones that cover, with whatever margin."""
    made_with: dict[str, Any]
    """Commit, package versions and number of processors."""

    @property
    def designs(self) -> list[FoundDesign]:
        """The designs of all kinds that no other beats in both satellites and planes, the fewest satellites
        first."""
        return unbeaten(design for kind in self.kinds for design in kind.designs)

    @property
    def smallest(self) -> FoundDesign | None:
        """The design with the fewest satellites, or None if nothing covers."""
        return self.designs[0] if self.designs else None

    @property
    def is_finished(self) -> bool:
        """Whether every kind was searched to its end."""
        return all(kind.is_finished for kind in self.kinds)

    @property
    def may_improve(self) -> bool:
        """Whether a smaller design than `smallest` may still be found, or could be if the search went on.

        The first design of a kind is its smallest: sizes are settled in their order. So only a kind without a
        design can change the answer, as long as it has not come to the size of the smallest one.
        """
        if self.smallest is None:
            return not self.is_finished
        return any(
            not kind.is_finished and not kind.designs and kind.searched_to < self.smallest.num_sats - 1
            for kind in self.kinds
        )


@dataclass(frozen=True)
class SmallestSearchResult:
    """A search as read from its folder, whether it is over or not."""

    folder: Path
    config: SmallestSearchConfig
    heights: tuple[HeightResult, ...]
    """The orbit heights whose search has begun, lowest first."""

    @property
    def is_finished(self) -> bool:
        """Whether every orbit height was searched to its end. Better margins may still be looked for."""
        return self.num_heights_finished == len(set(self.config.orbit_height_values_km()))

    @property
    def num_heights_finished(self) -> int:
        """How many orbit heights were searched to their end."""
        return sum(height.is_finished for height in self.heights)

    @property
    def smallest(self) -> FoundDesign | None:
        """The design with the fewest satellites of all heights; of several, the lowest."""
        found = [height.smallest for height in self.heights if height.smallest is not None]
        return min(found, key=lambda design: design.num_sats, default=None)


def zone_of(config: SmallestSearchConfig) -> ZoneRequirement:
    """Return the region of a configuration for the exact check: its image in the north, which the same
    constellations cover (`walkersim/geometry/northern_image.py`).

    For a band across the equator that is half the work. It also settles designs at the very edge of coverage
    for which the exact check would otherwise give up.
    """
    return ZoneRequirement(
        northern_image_deg(config.latitude_range_deg),
        config.min_elevation_deg,
        min_satellites_in_view=config.min_satellites_in_view,
    )


def height_path(folder: Path, orbit_height_km: float) -> Path:
    """Return the file of one orbit height."""
    return folder / "heights" / f"{orbit_height_km:g}km.json"


def write_height(folder: Path, height: HeightResult) -> None:
    """Write the file of an orbit height."""
    text = json.dumps(asdict(height), indent=2, allow_nan=False) + "\n"
    write_atomically(
        height_path(folder, height.orbit_height_km), lambda path: path.write_text(text, encoding="utf-8")
    )


def read_height(path: Path) -> HeightResult:
    """Read what `write_height` wrote."""
    values = json.loads(path.read_text(encoding="utf-8"))
    kinds = []
    for kind in values["kinds"]:
        kind["designs"] = tuple(FoundDesign(**design) for design in kind["designs"])
        for name in ("planes_that_never_cover", "undecided_planes"):
            kind[name] = tuple(kind[name])
        kinds.append(KindResult(**kind))
    return HeightResult(**values | {"kinds": tuple(kinds)})


def read_search(folder: Path | str) -> SmallestSearchResult:
    """Read a search, finished or not."""
    folder = Path(folder)
    heights = [read_height(path) for path in (folder / "heights").glob("*.json")]
    heights.sort(key=lambda height: height.orbit_height_km)
    return SmallestSearchResult(folder, load_config(folder / "config.toml"), tuple(heights))


def write_designs(search: SmallestSearchResult, side: Side | None = None) -> None:
    """Write designs.csv, the configurations in designs/, and smallest_design.toml. With a `side` of the
    equator, the users of the simulations stand there."""
    rows = [design for height in search.heights for kind in height.kinds for design in kind.designs]
    if not rows:
        return
    write_atomically(search.folder / "designs.csv", lambda path: write_table(path, rows))
    folder = search.folder / "designs"
    folder.mkdir(exist_ok=True)
    names = set()
    for height in search.heights:
        for design in height.designs:
            save_config(simulation_of(search.config, design, side), folder / file_name(design))
            names.add(file_name(design))
    for path in folder.glob("*km_*.toml"):  # the better margin may be that of the other kind
        if path.name not in names:
            path.unlink()
    smallest = simulation_of(search.config, search.smallest, side)
    write_atomically(search.folder / "smallest_design.toml", lambda path: save_config(smallest, path))


def file_name(design: FoundDesign) -> str:
    """Return the name of the configuration of a design in the folder designs/."""
    return f"{design.orbit_height_km:g}km_{design.kind}_{design.num_planes}x{design.sats_per_plane}.toml"


def write_table(path: Path, designs: Sequence[FoundDesign]) -> None:
    """Write one line per design. The angles are complete, and the design covers with exactly these."""
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, [field.name for field in fields(FoundDesign)], lineterminator="\n")
        writer.writeheader()
        writer.writerows(asdict(design) for design in designs)


def simulation_of(
    config: SmallestSearchConfig, design: FoundDesign, side: Side | None = None
) -> SimulationConfig:
    """Return a day with a design, seen by users all over the region of the search, or of the same region on
    another `side` of the equator."""
    latitude_range_deg, without_users = region_on_side(config.latitude_range_deg, side)
    return SimulationConfig(
        start_time_utc=ZoneRequirement.start_time_utc,
        duration_s=DURATION_S,
        sample_time_s=SAMPLE_TIME_S,
        min_elevation_deg=config.min_elevation_deg,
        latitude_range_deg=latitude_range_deg,
        constellation=design.constellation(),
        users=UserConfig(
            kind="spiral",
            num_ues=NUM_USERS,
            longitude_range_deg=(-180.0, 180.0),
            excluded_boxes=without_users,
        ),
    )
