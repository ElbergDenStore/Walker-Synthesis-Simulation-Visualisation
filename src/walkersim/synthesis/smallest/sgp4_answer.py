"""What the test with SGP4 has found, beside what is proven for perfect circles, and its file.

`sgp4_test.py` makes the answer. Nothing in it is proven of orbits with SGP4: "fewer", for example, says that
a smaller design passed a test. What is proven is what the exact check says of circles (`OnCircles`) and the
size of the smallest design for them. The command and the website each have their own sentences and ask here.
"""

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np

from walkersim.config.synthesis import MomentLayout
from walkersim.config.toml_files import SAMPLED_BEFORE
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.exact_check import Design, mean_motion_rad_s
from walkersim.synthesis.smallest.layouts import FreeStar
from walkersim.synthesis.smallest.result_files import COMMAND, stored_values
from walkersim.synthesis.sweep_files import write_atomically

FOLDER = "sgp4"
ANSWER, DESIGN = f"{FOLDER}/answer.json", f"{FOLDER}/design.toml"
"""In the folder of the search: the answer, and the design as a simulation with SGP4."""

Comparison = Literal["as many", "more", "fewer", "none"]
"""How many satellites it takes with SGP4, compared with the smallest design that is proven for circles.
"none" if no design of the grid passed."""

SHORTEST_PERIOD_WITH_SUN_AND_MOON_min = 225.0
"""From this period on, 5900 km up, SGP4 is another model, SDP4 (`sgp4init` in third_party/sgp4/SGP4.cpp):
with the Sun and the Moon, and what the Earth's pull at different longitudes does to orbits of half a day
and a day."""


def has_sun_and_moon(orbit_height_km: float) -> bool:
    """Return whether SGP4 includes the pull of the Sun and the Moon at an orbit height."""
    radius_m = EARTH_RADIUS_EQUATOR_m + orbit_height_km * 1e3
    return 2 * np.pi / mean_motion_rad_s(radius_m) / 60 >= SHORTEST_PERIOD_WITH_SUN_AND_MOON_min


@dataclass(frozen=True)
class OnCircles:
    """What the exact check says of the design found with SGP4 if its satellites fly on perfect circles."""

    outcome: Literal["covers", "has a gap", "undecided"]
    margin_deg: float
    """The lowest margin: a proven bound if it covers, and below 0 if it has a gap."""
    latitude_deg: float
    """Of the place with this margin, in the band that was searched."""
    best_elevation_deg: float
    """How high the highest satellite stands there at the worst moment."""


@dataclass(frozen=True)
class GridTested:
    """What was tested of one kind of constellation."""

    kind: str
    sizes: tuple[int, int]
    """The fewest and the most satellites. The search ended at the first size that passed, and of this size at
    the fewest planes that did."""
    most_planes: int
    inclination_range_deg: tuple[float, float]
    num_designs: int


@dataclass(frozen=True)
class DesignFound:
    """The design with the fewest satellites in which the test found no gap."""

    kind: str
    num_planes: int
    sats_per_plane: int
    phasing: float
    inclination_deg: float
    plane_spacing_deg: float | None
    """Between the planes of a Star. None for a Delta."""
    orbit_height_km: float

    @property
    def num_sats(self) -> int:
        """Satellites in the whole constellation."""
        return self.num_planes * self.sats_per_plane

    def design(self) -> Design:
        """Return the design for the exact check."""
        numbers = (self.kind, self.orbit_height_km * 1e3, self.inclination_deg, self.num_planes)
        numbers += (self.sats_per_plane, self.phasing)
        return Design(*numbers) if self.kind == "delta" else FreeStar(*numbers, self.plane_spacing_deg)


@dataclass(frozen=True)
class Sgp4Answer:
    """What the test with SGP4 has found, beside what is proven for circles."""

    orbit_height_km: float
    """That of the smallest proven design."""
    latitude_range_deg: tuple[float, float]
    """Where the places were at which it was tested."""
    proven_num_sats: int
    """Satellites of the smallest design that the search for circles found."""
    proven_kind: str
    proven_num_planes: int
    is_proven_smallest: bool
    """Whether every smaller design that it searched for has a gap on circles."""
    grids: tuple[GridTested, ...]
    kinds_not_tested: tuple[str, ...]
    """Kinds of the search without a grid: nothing of them is proven to cover there, or on circles they need
    so many more satellites that their grid would begin at `design` or above."""
    num_places: int
    num_start_times: int
    num_moments: int
    """From all start times together, for the design that is reported."""
    moment_layout: MomentLayout
    """Whether they were random moments or at even steps."""
    num_days: float
    """How long it was followed from each start time."""
    lowest_elevation_deg: float | None
    """How high the highest satellite stands at the lowest point that the closer look at the design found
    (`synthesis/closer_look.py`)."""
    design: DesignFound | None
    on_circles: OnCircles | None

    @property
    def moments_in_words(self) -> str:
        """The number of moments and how they were spread."""
        number = f"{self.num_moments:,}"
        return (
            f"{number} random moments"
            if self.moment_layout == "random"
            else f"{number} evenly spaced moments"
        )

    @property
    def compared_with_proof(self) -> Comparison:
        """Whether the design has as many satellites as the smallest proven one."""
        if self.design is None:
            return "none"
        difference = self.design.num_sats - self.proven_num_sats
        return "as many" if difference == 0 else "more" if difference > 0 else "fewer"

    @property
    def leaves_out_proven(self) -> bool:
        """Whether the smallest proven design has more planes than any design of its kind that was tested."""
        return any(
            grid.kind == self.proven_kind and grid.most_planes < self.proven_num_planes for grid in self.grids
        )

    @property
    def nothing_smaller_was_tested(self) -> bool:
        """Whether the design has the fewest satellites of its grid, so that fewer may pass too."""
        return self.design is not None and any(
            grid.kind == self.design.kind and grid.sizes[0] >= self.design.num_sats for grid in self.grids
        )

    @property
    def is_over_the_south(self) -> bool:
        """Whether the places were all south of the equator, where the satellites mostly fly higher than on
        circles. North of it they fly lower."""
        return self.latitude_range_deg[1] <= 0


def write_sgp4_answer(folder: Path, answer: Sgp4Answer) -> None:
    """Write the answer into the folder of its search."""
    text = json.dumps(asdict(answer), indent=2, allow_nan=False) + "\n"
    write_atomically(folder / ANSWER, lambda path: path.write_text(text, encoding="utf-8"))


def read_sgp4_answer(folder: Path | str) -> Sgp4Answer | None:
    """Read the answer in the folder of a search. None if there is none (yet)."""
    path = Path(folder) / ANSWER
    if not path.is_file():
        return None
    older = {"moment_layout": SAMPLED_BEFORE["moment_layout"]}  # an answer without it is from before
    values = _stored(Sgp4Answer, older | json.loads(path.read_text(encoding="utf-8")), path)
    values["latitude_range_deg"] = tuple(values["latitude_range_deg"])
    values["grids"] = tuple(_grid_tested(grid, path) for grid in values["grids"])
    values["kinds_not_tested"] = tuple(values["kinds_not_tested"])
    if values["design"] is not None:
        values["design"] = DesignFound(**_stored(DesignFound, values["design"], path))
        values["on_circles"] = OnCircles(**_stored(OnCircles, values["on_circles"], path))
    return Sgp4Answer(**values)


def _grid_tested(values: dict[str, Any], path: Path) -> GridTested:
    lists = {name: tuple(values[name]) for name in ("sizes", "inclination_range_deg")}
    return GridTested(**_stored(GridTested, values, path) | lists)


def _stored(result: type, values: dict[str, Any], path: Path) -> dict[str, Any]:
    return stored_values(result, values, path, COMMAND)
