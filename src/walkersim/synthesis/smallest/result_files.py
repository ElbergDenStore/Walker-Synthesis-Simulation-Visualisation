"""The folder of a search for the smallest constellations.

    config.toml             the configuration
    heights/1000km.json     one per orbit height: the designs of each kind, and how the search went
    answer.json             the smallest design found so far, and in `answer_is` whether it is the smallest,
                            the smallest so far, or one below which something is undecided
    designs.csv             the designs of every kind and height, lowest orbit first. `fewest_of_its_kind` is
                            "proven", or "undecided" if a smaller one of its kind with as few planes may exist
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
from dataclasses import asdict, fields
from pathlib import Path
from typing import Any

from walkersim.config.simulation import SimulationConfig, UserConfig
from walkersim.config.smallest_search import SmallestSearchConfig
from walkersim.config.toml_files import load_config, save_config
from walkersim.exact_coverage.exact_check import ZoneRequirement
from walkersim.geometry.northern_image import northern_image_deg
from walkersim.synthesis.sides import Side, region_on_side
from walkersim.synthesis.smallest.found_design import FoundDesign, UndecidedLayout
from walkersim.synthesis.smallest.search_result import HeightResult, KindResult, SmallestSearchResult
from walkersim.synthesis.smallest.search_result import not_searched_yet as not_searched_yet
from walkersim.synthesis.sweep_files import write_atomically

NUM_USERS = 600
"""In the simulation of a design: enough for a map without empty areas."""
DURATION_S = 86_400.0
"""One day, in which every place meets very nearly every arrangement of the satellites."""
SAMPLE_TIME_S = 60.0
COMMAND = "walkersim synthesize numerical"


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
    height = stored_values(HeightResult, json.loads(path.read_text(encoding="utf-8")), path, COMMAND)
    kinds = []
    for stored in height["kinds"]:
        kind = stored_values(KindResult, stored, path, COMMAND)
        kind["designs"] = tuple(FoundDesign(**design) for design in kind["designs"])
        kind["undecided_layouts"] = tuple(UndecidedLayout(**layout) for layout in kind["undecided_layouts"])
        kind["planes_that_never_cover"] = tuple(kind["planes_that_never_cover"])
        kinds.append(KindResult(**kind))
    return HeightResult(**height | {"kinds": tuple(kinds)})


def stored_values(result: type, values: dict[str, Any], path: Path, command: str) -> dict[str, Any]:
    """Return the values of a dataclass of a result as they are stored in `path`, every one of its fields.

    A field that is missing is an error: without it, something undecided or unfinished would be read as
    proven. What older versions stored besides is left out. `command` makes the result again.
    """
    names = [field.name for field in fields(result)]
    missing = [name for name in names if name not in values]
    if missing:
        raise ValueError(
            f"{path} does not say {' and '.join(missing)}, so it is not known what its search has proven. "
            f"Make the result again: {command} ... --no-resume"
        )
    return {name: values[name] for name in names}


def read_search(folder: Path | str) -> SmallestSearchResult:
    """Read a search, finished or not."""
    folder = Path(folder)
    heights = [read_height(path) for path in (folder / "heights").glob("*.json")]
    heights.sort(key=lambda height: height.orbit_height_km)
    return SmallestSearchResult(folder, load_config(folder / "config.toml"), tuple(heights))


def write_designs(search: SmallestSearchResult, side: Side | None = None) -> None:
    """Write answer.json, designs.csv, the configurations in designs/, and smallest_design.toml. With a
    `side` of the equator, the users of the simulations stand there."""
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
