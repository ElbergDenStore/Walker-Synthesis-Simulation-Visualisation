"""The folder of a search for the smallest constellations.

    config.toml             the configuration
    heights/1000km.json     one per finished orbit height: the designs of each kind, and how the search went
    answer.json             the fewest satellites found so far, and in `answer_is` whether that is the
                            smallest number, the smallest so far, or one below which something is undecided
    designs.csv             the designs of every kind and height, lowest orbit first. `fewest_of_its_kind` is
                            "proven", or "undecided" if a smaller one of its kind with as few planes may exist
    designs/...toml         each design that no other beats in both satellites and planes, as a configuration
                            for `walkersim simulate` and `walkersim view`: 1000km_delta_4x14.toml has 4
                            planes of 14
    smallest_design.toml    a copy of the one with the fewest satellites of all; of several, the lowest orbit

The files in heights/ are the result. The others are made from them, again after each orbit height.
"""

import csv
import json
import math
from collections.abc import Sequence
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any

from walkersim.config.simulation import SimulationConfig, UserConfig
from walkersim.config.smallest_search import SmallestSearchConfig
from walkersim.config.toml_files import load_config, save_config
from walkersim.exact_coverage.exact_check import ZoneRequirement
from walkersim.geometry.northern_image import northern_image_deg
from walkersim.synthesis.smallest.found_design import FoundDesign, UndecidedLayout, unbeaten
from walkersim.synthesis.sweep_files import write_atomically

NUM_USERS = 600
"""In the simulation of a design: enough for a map without empty areas."""
DURATION_S = 86_400.0
"""One day, in which every place meets very nearly every arrangement of the satellites."""
SAMPLE_TIME_S = 60.0

THE_SMALLEST = "the smallest"
"""Every constellation searched for with fewer satellites is proven to have a gap."""
FEWER_UNDECIDED = "enough, fewer undecided"
"""The search is over. The number is enough, but for some smaller layout it could not be decided."""
SMALLEST_SO_FAR = "smallest so far"
"""The number is enough, but not all smaller constellations have been searched."""
NONE_FOUND = "none found"
"""The search is over, and nothing covers as far as it went."""
NONE_FOUND_SOME_UNDECIDED = "none found, some undecided"
"""The search is over without a design, but some layout that could not be decided may cover."""
NONE_SO_FAR = "none so far"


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
    """Numbers of planes, fewer than those of the smallest design, that were given up at an undecided layout.
    Larger layouts with as many planes were not searched."""
    num_layouts: int
    """How many were settled at this height; the others had been at a greater one, or are below the bound."""
    search_time_s: float
    undecided_layouts: tuple[UndecidedLayout, ...] = ()
    """All that could not be decided: those counted in `num_undecided`, and then the one at which each of the
    `undecided_planes` was given up."""
    complete_up_to: int | None = 0
    """Any constellation of this kind that covers with up to so many satellites is matched by one of `designs`
    that needs no more satellites and no more planes, but for the undecided. None: with any number of
    satellites. 0: nothing is known."""

    def never_covers_with(self, num_planes: int) -> bool:
        """Return whether so many planes are proven to leave a gap however many satellites they hold."""
        return self.lower_bound is None or num_planes in self.planes_that_never_cover

    def is_proven_fewest(self, design: FoundDesign) -> bool:
        """Return whether no constellation of this kind with as few planes covers with fewer satellites than
        one of `designs`."""
        return not any(layout.could_replace(design) for layout in self.undecided_layouts)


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
    def complete_up_to(self) -> float:
        """The size up to which every kind was searched; infinite if none was left out at any size."""
        limits = [kind.complete_up_to for kind in self.kinds]
        return min((limit for limit in limits if limit is not None), default=math.inf)

    @property
    def designs(self) -> list[FoundDesign]:
        """The choice: the designs of all kinds that no other beats in both satellites and planes, the fewest
        satellites first.

        Each has the fewest satellites of all kinds for its number of planes or fewer, but for what is
        `undecided`. So the choice ends at `complete_up_to`: a larger design of one kind may be beaten by one
        of the other that was not searched for.
        """
        choice = unbeaten(design for kind in self.kinds for design in kind.designs)
        return [*choice[:1], *(design for design in choice[1:] if design.num_sats <= self.complete_up_to)]

    @property
    def undecided(self) -> list[tuple[str, UndecidedLayout]]:
        """The kind and the numbers of every undecided layout that would belong to the choice if it covers,
        the smallest first."""
        return sorted(
            (
                (kind.kind, layout)
                for kind in self.kinds
                for layout in kind.undecided_layouts
                if not any(layout.is_beaten_by(design) for design in self.designs)
            ),
            key=lambda pair: (pair[1].num_sats, pair[1].num_planes),
        )

    @property
    def smallest(self) -> FoundDesign | None:
        """The design with the fewest satellites, or None if nothing covers."""
        return self.designs[0] if self.designs else None

    @property
    def answer_is(self) -> str:
        """What `smallest` is: `THE_SMALLEST` or another of the constants above."""
        return _what_the_answer_is(self.smallest, [self], is_over=True)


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

    @property
    def answer_is(self) -> str:
        """What `smallest` is, among all orbit heights of the configuration: `THE_SMALLEST` or another of the
        constants above."""
        is_over = {height.orbit_height_km for height in self.heights} >= set(
            self.config.orbit_height_values_km()
        )
        return _what_the_answer_is(self.smallest, self.heights, is_over)


def _what_the_answer_is(smallest: FoundDesign | None, heights: Sequence[HeightResult], is_over: bool) -> str:
    """Return what may be said of the smallest design at some orbit heights. `is_over`: no height is left."""
    undecided = [layout for height in heights for _, layout in height.undecided]
    if smallest is None and is_over:
        return NONE_FOUND_SOME_UNDECIDED if undecided else NONE_FOUND
    if smallest is None:
        return NONE_SO_FAR
    if not is_over or any(height.complete_up_to < smallest.num_sats - 1 for height in heights):
        return SMALLEST_SO_FAR
    if any(layout.num_sats < smallest.num_sats for layout in undecided):
        return FEWER_UNDECIDED
    return THE_SMALLEST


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
        kind["undecided_layouts"] = tuple(UndecidedLayout(**one) for one in kind.get("undecided_layouts", ()))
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
    """Write answer.json, designs.csv, the configurations in designs/, and smallest_design.toml."""
    _write_answer(search)
    kinds = [kind for height in search.heights for kind in height.kinds if kind.designs]
    if not kinds:
        return
    write_atomically(search.folder / "designs.csv", lambda path: write_table(path, kinds))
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


def _write_answer(search: SmallestSearchResult) -> None:
    """Write the smallest design found and what it is, for a page or a script that shows one number."""
    answer = {"answer_is": search.answer_is} | (asdict(search.smallest) if search.smallest else {})
    text = json.dumps(answer, indent=2, allow_nan=False) + "\n"
    write_atomically(search.folder / "answer.json", lambda path: path.write_text(text, encoding="utf-8"))


def write_table(path: Path, kinds: Sequence[KindResult]) -> None:
    """Write one line per design. The angles are complete, and the design covers with exactly these."""
    names = [*(field.name for field in fields(FoundDesign)), "fewest_of_its_kind"]
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, names, lineterminator="\n")
        writer.writeheader()
        for kind in kinds:
            for design in kind.designs:
                is_proven = kind.is_proven_fewest(design)
                writer.writerow(asdict(design) | {names[-1]: "proven" if is_proven else "undecided"})


def simulation_of(config: SmallestSearchConfig, design: FoundDesign) -> SimulationConfig:
    """Return a day with a design, seen by users all over the region of the search."""
    return SimulationConfig(
        start_time_utc=ZoneRequirement.start_time_utc,
        duration_s=DURATION_S,
        sample_time_s=SAMPLE_TIME_S,
        min_elevation_deg=config.min_elevation_deg,
        latitude_range_deg=config.latitude_range_deg,
        constellation=design.constellation(),
        users=UserConfig(kind="spiral", num_ues=NUM_USERS, longitude_range_deg=(-180.0, 180.0)),
    )
