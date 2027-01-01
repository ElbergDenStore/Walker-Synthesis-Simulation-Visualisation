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
from collections.abc import Iterable
from dataclasses import asdict, fields
from pathlib import Path
from typing import Any

from walkersim.config.simulation import SimulationConfig
from walkersim.config.smallest_search import BestElevationConfig
from walkersim.config.toml_files import load_config, save_config
from walkersim.synthesis.best_elevation.search import ElevationAnswer, PlaneLimit, RatedDesign
from walkersim.synthesis.best_elevation.search_result import BestElevationResult, HeightResult, KindResult
from walkersim.synthesis.sides import Side
from walkersim.synthesis.smallest.found_design import FoundDesign
from walkersim.synthesis.smallest.result_files import file_name, height_path, stored_values
from walkersim.synthesis.smallest.result_files import simulation_of as simulation_at_elevation
from walkersim.synthesis.sweep_files import write_atomically

COMMAND = "walkersim synthesize best-elevation"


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
    height = stored_values(HeightResult, json.loads(path.read_text(encoding="utf-8")), path, COMMAND)
    kinds = []
    for stored in height["kinds"]:
        kind = stored_values(KindResult, stored, path, COMMAND)
        answer = stored_values(ElevationAnswer, kind["answer"], path, COMMAND)
        answer["designs"] = tuple(_as_rated(rated) for rated in answer["designs"])
        answer["limits"] = tuple(PlaneLimit(**limit) for limit in answer["limits"])
        kinds.append(KindResult(**kind | {"answer": ElevationAnswer(**answer)}))
    uses_all = height["uses_all"] and _as_rated(height["uses_all"])
    return HeightResult(**height | {"kinds": tuple(kinds), "uses_all": uses_all})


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
