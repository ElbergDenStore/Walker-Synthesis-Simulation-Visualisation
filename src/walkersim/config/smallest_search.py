"""Configurations of the two searches without a grid, for the two sides of one question:

- `SmallestSearchConfig`: how few satellites always keep one above a chosen elevation over a region, and what
  do fewer planes cost?
- `BestElevationConfig`: how high can a chosen number of satellites always keep one?

Each search goes through every Walker constellation: every number of planes, every phasing, every inclination.
So a configuration says what is wanted and nothing about how to search. It has two limits that a person may
set for a reason of their own, and neither is set unless the file says so:

- `max_num_planes`, because each plane takes a launch of its own;
- `inclination_range_deg`, because a launch site reaches only some inclinations.

A proof takes circular orbits about the Earth's own axis and a band of latitudes at all longitudes. For
anything else there is the grid search (`SynthesisConfig`, `walkersim synthesize grid`), which can also
simulate chosen users and times.
"""

from dataclasses import dataclass, fields
from typing import Annotated, Literal

from walkersim.config.checks import (
    check,
    check_choices,
    check_gaps_stay_at_lower_heights,
    check_inclination_is_in_degrees,
    check_latitudes,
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

LARGEST_NUM_SATS = 10_000
"""Of a search for the best elevation. The time grows with the square of the number (docs/performance.md)."""


@dataclass(frozen=True, kw_only=True)
class ZoneSearchConfig:
    """What the two searches have in common: the region, the orbit heights and the constellations allowed."""

    kind: Literal["delta", "star", "both"]
    """`star` stands for polar orbits whose neighbouring planes are shifted by half a satellite spacing, with
    any distance between the planes."""
    orbit_heights_km: Annotated[EvenlySpaced | tuple[float, ...], ORBIT_HEIGHT]
    """In a TOML file `{ first = 500, last = 1200, count = 8 }`, or a list such as `[550, 1200]`."""
    latitude_range_deg: tuple[float, float]
    """Region to cover, south to north, at all longitudes."""
    min_satellites_in_view: int = 1
    """How many satellites every place must have at or above the minimum elevation, at all times."""
    max_num_planes: int | None = None
    """None: as many as it takes."""
    inclination_range_deg: tuple[float, float] = EVERY_INCLINATION_deg
    """Lowest and highest inclination of a Walker Delta."""

    def __post_init__(self) -> None:
        check_choices(self)
        check_latitudes(self)
        check_min_satellites_in_view(self)
        check_ranges(self)
        num_heights = 1 if isinstance(self.orbit_heights_km, EvenlySpaced) else len(self.orbit_heights_km)
        check(self, "orbit_heights_km", num_heights > 0, "at least one orbit height")
        if self.max_num_planes is not None:
            check(self, "max_num_planes", self.max_num_planes >= 1, "at least 1")
        lowest_deg, highest_deg = self.inclination_range_deg
        is_range = 0 <= lowest_deg <= highest_deg <= 180
        check(self, "inclination_range_deg", is_range, "[lowest, highest] within 0 to 180")
        if self.kind == "star":
            is_open = self.inclination_range_deg == EVERY_INCLINATION_deg
            check(self, "inclination_range_deg", is_open, "none, because a Walker Star here is polar")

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


@dataclass(frozen=True, kw_only=True)
class SmallestSearchConfig(ZoneSearchConfig):
    """A search for the smallest constellations at one or more orbit heights."""

    min_elevation_deg: float
    test_with_sgp4: bool = False
    """Whether constellations around the proven ones are then also flown with SGP4, the usual model of real
    satellites, at the orbit height of the smallest. They are tested at many places and moments, which is
    evidence and not proof. Not with more than one satellite in view."""

    def __post_init__(self) -> None:
        super().__post_init__()
        is_possible = not self.test_with_sgp4 or self.min_satellites_in_view == 1
        expected = (
            "false with min_satellites_in_view above 1: a test only looks for places without any satellite"
        )
        check(self, "test_with_sgp4", is_possible, expected)
        check_region(self)
        heights_km = self.orbit_heights_km
        if isinstance(heights_km, EvenlySpaced):  # its ends are enough here, however many lie between them
            heights_km = (heights_km.first, heights_km.last)
        check_gaps_stay_at_lower_heights(self, heights_km)
        if self.kind != "star":
            check_inclination_is_in_degrees(self, self.inclination_range_deg[1], max(heights_km) * 1e3)


@dataclass(frozen=True, kw_only=True)
class BestElevationConfig(ZoneSearchConfig):
    """A search for the constellations that keep a satellite highest above the horizon, at one or more orbit
    heights."""

    num_sats: int
    """How many satellites there are at most."""

    def __post_init__(self) -> None:
        super().__post_init__()
        is_valid = 1 <= self.num_sats <= LARGEST_NUM_SATS
        check(self, "num_sats", is_valid, f"a whole number from 1 to {LARGEST_NUM_SATS}")
        self.at_elevation(0.0)  # which refuses an inclination in radians

    def at_elevation(self, min_elevation_deg: float) -> SmallestSearchConfig:
        """Return the other question for the same region: how few satellites keep one above this elevation?"""
        shared = {field.name: getattr(self, field.name) for field in fields(ZoneSearchConfig)}
        return SmallestSearchConfig(min_elevation_deg=min_elevation_deg, **shared)
