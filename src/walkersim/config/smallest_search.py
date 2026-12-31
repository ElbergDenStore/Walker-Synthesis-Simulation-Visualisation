"""Configuration of the main search: the fewest satellites that cover a region, and what fewer planes cost.

The search goes through every Walker constellation, from the fewest satellites upwards: every number of
planes, every phasing, every inclination. So a configuration says what is wanted and nothing about how to
search. It has two limits that a person may set for a reason of their own, and neither is set unless the file
says so:

- `max_num_planes`, because each plane takes a launch of its own;
- `inclination_range_deg`, because a launch site reaches only some inclinations.

A proof takes circular orbits about the Earth's own axis and a band of latitudes at all longitudes. For
anything else there is the grid search (`SynthesisConfig`, `walkersim synthesize grid`), which can also
simulate chosen users and times.
"""

from dataclasses import dataclass
from typing import Annotated, Literal

from walkersim.config.checks import (
    check,
    check_choices,
    check_gaps_stay_at_lower_heights,
    check_inclination_is_in_degrees,
    check_min_satellites_in_view,
    check_region,
)
from walkersim.config.plausible import ORBIT_HEIGHT, check_ranges
from walkersim.config.simulation import ConstellationKind
from walkersim.config.synthesis import EvenlySpaced

EVERY_INCLINATION_deg = (0.0, 90.0)
"""The mirror image of a Walker Delta at the inclination i is one at 180 - i, and it covers the same
latitudes. So these stand for all inclinations."""
STAR_INCLINATION_deg = 90.0


@dataclass(frozen=True, kw_only=True)
class SmallestSearchConfig:
    """A search for the smallest constellations at one or more orbit heights."""

    kind: Literal["delta", "star", "both"]
    """`star` stands for polar orbits whose neighbouring planes are shifted by half a satellite spacing, with
    any distance between the planes."""
    orbit_heights_km: Annotated[EvenlySpaced | tuple[float, ...], ORBIT_HEIGHT]
    """In a TOML file `{ first = 500, last = 1200, count = 8 }`, or a list such as `[550, 1200]`."""
    latitude_range_deg: tuple[float, float]
    """Region to cover, south to north, at all longitudes."""
    min_elevation_deg: float
    min_satellites_in_view: int = 1
    """How many satellites every place must have at or above `min_elevation_deg`, at all times."""
    max_num_planes: int | None = None
    """None: as many as it takes."""
    inclination_range_deg: tuple[float, float] = EVERY_INCLINATION_deg
    """Lowest and highest inclination of a Walker Delta."""

    def __post_init__(self) -> None:
        check_choices(self)
        check_region(self)
        check_min_satellites_in_view(self)
        check_ranges(self)
        heights_km = self.orbit_heights_km
        if isinstance(heights_km, EvenlySpaced):
            heights_km = (heights_km.first, heights_km.last)
        check(self, "orbit_heights_km", len(heights_km) > 0, "at least one orbit height")
        check_gaps_stay_at_lower_heights(self, heights_km)
        if self.max_num_planes is not None:
            check(self, "max_num_planes", self.max_num_planes >= 1, "at least 1")
        lowest_deg, highest_deg = self.inclination_range_deg
        is_range = 0 <= lowest_deg <= highest_deg <= 180
        check(self, "inclination_range_deg", is_range, "[lowest, highest] within 0 to 180")
        if self.kind == "star":
            is_open = self.inclination_range_deg == EVERY_INCLINATION_deg
            check(self, "inclination_range_deg", is_open, "none, because a Walker Star here is polar")
        else:
            check_inclination_is_in_degrees(self, highest_deg, max(heights_km) * 1e3)

    @property
    def kinds(self) -> tuple[ConstellationKind, ...]:
        """The kinds of constellation to search."""
        return ("delta", "star") if self.kind == "both" else (self.kind,)

    @property
    def has_inclination_limit(self) -> bool:
        """Whether a person limited the inclinations of the Deltas."""
        return self.inclination_range_deg != EVERY_INCLINATION_deg

    def orbit_height_values_km(self) -> list[float]:
        """Return the orbit heights to search, in the order of the configuration."""
        heights_km = self.orbit_heights_km
        return heights_km.values().tolist() if isinstance(heights_km, EvenlySpaced) else list(heights_km)
