"""The folder of a search for the smallest constellations.

    config.toml             the configuration heights/1000km.json     one per finished orbit height: the
    designs of each kind, and how the search went designs.csv             all these designs in one table,
    lowest orbit first designs/...toml         each design that no other beats in both satellites and planes,
    as a configuration for
                            `walkersim simulate` and `walkersim view`: 1000km_delta_4x14.toml has 4 planes of
                            14
    smallest_design.toml    a copy of the one with the fewest satellites of all; of several, the lowest orbit

The JSON files are the result. The others are made from them, again after each orbit height.
"""

import csv
import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any

from walkersim.config.simulation import ConstellationConfig, SimulationConfig, UserConfig
from walkersim.config.smallest_search import SmallestSearchConfig
from walkersim.config.toml_files import load_config, save_config
from walkersim.exact_coverage.exact_check import ZoneRequirement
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


@dataclass(frozen=True)
class SmallestSearchResult:
    """A search as read from its folder; unfinished if it has fewer heights than the configuration."""

    folder: Path
    config: SmallestSearchConfig
    heights: tuple[HeightResult, ...]
    """The finished orbit heights, lowest first."""

    @property
    def smallest(self) -> FoundDesign | None:
        """The design with the fewest satellites of all heights; of several, the lowest."""
        found = [height.smallest for height in self.heights if height.smallest is not None]
        return min(found, key=lambda design: design.num_sats, default=None)


def zone_of(config: SmallestSearchConfig) -> ZoneRequirement:
    """Return the region of a configuration for the exact check.

    A band across the equator stands for both hemispheres, so its half with the farther edge is enough: half
    an orbit later every satellite is exactly opposite to where it was, and a place that is covered at all
    times has an opposite place that is, too. That is half the work, and it settles designs at the very edge
    of coverage for which the exact check would otherwise give up.
    """
    south_deg, north_deg = config.latitude_range_deg
    if south_deg < 0 < north_deg:
        south_deg, north_deg = 0.0, max(-south_deg, north_deg)
    return ZoneRequirement((south_deg, north_deg), config.min_elevation_deg)


def height_path(folder: Path, orbit_height_km: float) -> Path:
    """Return the file of one orbit height."""
    return folder / "heights" / f"{orbit_height_km:g}km.json"


def write_height(folder: Path, height: HeightResult) -> None:
    """Write the file that marks an orbit height as finished, and what follows from all of them."""
    text = json.dumps(asdict(height), indent=2, allow_nan=False) + "\n"
    write_atomically(
        height_path(folder, height.orbit_height_km), lambda path: path.write_text(text, encoding="utf-8")
    )
    write_designs(read_search(folder))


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


def write_designs(search: SmallestSearchResult) -> None:
    """Write designs.csv, the configurations in designs/, and smallest_design.toml."""
    rows = [design for height in search.heights for kind in height.kinds for design in kind.designs]
    if not rows:
        return
    write_atomically(search.folder / "designs.csv", lambda path: write_table(path, rows))
    folder = search.folder / "designs"
    folder.mkdir(exist_ok=True)
    names = set()
    for height in search.heights:
        for design in height.designs:
            save_config(simulation_of(search.config, design), folder / file_name(design))
            names.add(file_name(design))
    for path in folder.glob("*km_*.toml"):  # the better margin may be that of the other kind
        if path.name not in names:
            path.unlink()
    smallest = simulation_of(search.config, search.smallest)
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


def simulation_of(config: SmallestSearchConfig, design: FoundDesign) -> SimulationConfig:
    """Return a day with a design, seen by users all over the region of the search."""
    return day_over_region(
        design.constellation(), config.latitude_range_deg, (-180.0, 180.0), config.min_elevation_deg
    )


def day_over_region(
    constellation: ConstellationConfig,
    latitude_range_deg: tuple[float, float],
    longitude_range_deg: tuple[float, float],
    min_elevation_deg: float,
    **settings: Any,
) -> SimulationConfig:
    """Return a day with a constellation, seen by users all over a region. `settings` are further fields of
    `SimulationConfig`."""
    return SimulationConfig(
        duration_s=DURATION_S,
        sample_time_s=SAMPLE_TIME_S,
        min_elevation_deg=min_elevation_deg,
        latitude_range_deg=latitude_range_deg,
        constellation=constellation,
        users=UserConfig(kind="spiral", num_ues=NUM_USERS, longitude_range_deg=longitude_range_deg),
        **{"start_time_utc": ZoneRequirement.start_time_utc} | settings,
    )
