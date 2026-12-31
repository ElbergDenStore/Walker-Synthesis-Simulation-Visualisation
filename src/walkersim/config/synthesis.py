"""Configuration of the numerical synthesis: the search for the smallest constellation that covers a region.

At each orbit height the search simulates candidates from the smallest number of satellites upwards. Each
candidate passes through three stages, from a quick look to a statistically sound check, and is dropped at
the first stage it fails. What a stage asks for is its `min_coverage_pct`:

- 100, the default, is the requirement itself: no gap at all. A candidate is rejected at the first user and
  time without a satellite, and nothing after that is simulated.
- Less than 100 is a coverage threshold, which lets candidates with known gaps go on. The published paper used
  99, 99.9 and 99.999 percent (configs/delta_sweep_coverage_threshold.toml).
"""

import math
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated

import numpy as np

from walkersim.config.backhaul import BackhaulConfig
from walkersim.config.checks import (
    check,
    check_choices,
    check_inclination_is_in_degrees,
    check_links_are_below_orbit,
    check_longitudes,
    check_positive,
    check_region,
    check_utc,
)
from walkersim.config.plausible import ORBIT_HEIGHT, Between, check_ranges
from walkersim.config.simulation import ConstellationKind, EarthFrameName, PropagatorName
from walkersim.numerics import linspace


@dataclass(frozen=True, kw_only=True)
class EvenlySpaced:
    """`count` values from `first` to `last`, both included; a single value has `count` 1."""

    first: float
    last: float
    count: int

    def __post_init__(self) -> None:
        check_positive(self, "count")
        if self.count == 1:
            check(self, "last", self.last == self.first, "the same value as first, because count is 1")

    def values(self) -> np.ndarray:
        """Return the values as an array of length `count`, equal to MATLAB's `linspace`."""
        return linspace(self.first, self.last, self.count)


@dataclass(frozen=True, kw_only=True)
class StageConfig:
    """One stage of the search: a simulation on an equal-area grid of users."""

    num_ues: int
    duration_s: float
    min_coverage_pct: float = 100.0
    """Share of the time that the worst-covered user must have a satellite, in percent. 100 means no gap."""

    def __post_init__(self) -> None:
        check_positive(self, "num_ues", "duration_s")
        check(self, "min_coverage_pct", 0 <= self.min_coverage_pct <= 100, "a percentage from 0 to 100")


@dataclass(frozen=True, kw_only=True)
class DetailedStageConfig:
    """The last stage, sized by the statistical certainty it must give.

    If a fraction `uncovered_area_fraction` of the region were uncovered for a fraction
    `uncovered_time_fraction` of the time, one random sample would miss it with probability 1 - f_A f_T. To
    hit it at least once with probability `certainty` takes N = ln(1 - certainty) / ln(1 - f_A f_T) samples
    (equation (10) of the paper, synthesis_preset.m). They are split evenly: sqrt(N) users by sqrt(N) time
    steps, rounded up.
    """

    certainty: float
    uncovered_area_fraction: float
    uncovered_time_fraction: float
    min_coverage_pct: float = 100.0
    """As in `StageConfig`. The number of samples is derived for a check that allows no gap."""

    def __post_init__(self) -> None:
        for field in ("certainty", "uncovered_area_fraction", "uncovered_time_fraction"):
            check(self, field, 0 < getattr(self, field) < 1, "a value between 0 and 1")
        check(self, "min_coverage_pct", 0 <= self.min_coverage_pct <= 100, "a percentage from 0 to 100")

    def samples_per_axis(self) -> int:
        """Return the number of users, which is also the number of time steps."""
        gap_probability = self.uncovered_area_fraction * self.uncovered_time_fraction
        return math.ceil(math.sqrt(math.log(1 - self.certainty) / math.log(1 - gap_probability)))


@dataclass(frozen=True, kw_only=True)
class SynthesisConfig:
    """A numerical synthesis over one or more orbit heights.

    The candidates are all combinations of planes, satellites per plane and inclination and, for a delta,
    every phasing factor from 0 to the number of planes minus 1.
    """

    kind: ConstellationKind
    orbit_heights_km: Annotated[EvenlySpaced | tuple[float, ...], ORBIT_HEIGHT]
    """In a TOML file `{ first = 500, last = 1200, count = 8 }`, or a list such as `[550, 1200]`."""
    latitude_range_deg: tuple[float, float]
    """Region to cover, south to north."""
    min_elevation_deg: float
    num_planes_range: tuple[int, int]
    """Smallest and largest number of planes, both included."""
    sats_per_plane_range: tuple[int, int]
    """Smallest and largest number of satellites per plane, both included."""
    inclination_deg: Annotated[EvenlySpaced, Between("0 degrees", "180 degrees")]
    target_num_candidates: int
    """The search stops at the number of satellites at which this many constellations in total have passed the
    last stage. It tries all candidates of that size, so it can return more."""
    sample_time_s: Annotated[float, Between("1 ms", "1 days")]
    ultrafast: StageConfig
    fast: StageConfig
    detailed: DetailedStageConfig
    min_num_sats: int = 0
    """Candidates with fewer satellites are not tried."""
    longitude_range_deg: tuple[float, float] = (-180.0, 180.0)
    start_time_utc: datetime = datetime(2025, 6, 1, tzinfo=UTC)
    """Middle of the window from which each candidate's start times are drawn at random."""
    start_time_window_s: float = 172_800.0
    """Length of that window, 48 h; 0 starts every candidate at `start_time_utc`."""
    num_start_times: int = 3
    """A candidate must pass every stage from each of this many random start times. A design at the edge of
    what covers the region has rare, short gaps, which one start time can miss."""
    seed: int = 0
    propagator: PropagatorName = "kepler"
    earth_frame: EarthFrameName = "equator_of_date"
    """The axes in which the inclinations are given, as in `SimulationConfig`."""
    backhaul: BackhaulConfig | None = None
    """How a satellite must reach the ground network to serve users, as in `SimulationConfig`."""

    def __post_init__(self) -> None:
        check_choices(self)
        check_region(self)
        check_longitudes(self)
        check_utc(self, "start_time_utc")
        for field in ("num_planes_range", "sats_per_plane_range"):
            smallest, largest = getattr(self, field)
            check(self, field, 1 <= smallest <= largest, "[smallest, largest], at least 1")
        check_ranges(self)
        check_positive(self, "target_num_candidates", "num_start_times")
        check(self, "start_time_window_s", self.start_time_window_s >= 0, "a value of 0 or more")
        heights_km = self.orbit_height_values_km()
        check(self, "orbit_heights_km", len(heights_km) > 0, "at least one orbit height")
        check_inclination_is_in_degrees(self, self.inclination_deg.last, max(heights_km) * 1e3)
        check_links_are_below_orbit(self.backhaul, min(heights_km) * 1e3)

    def orbit_height_values_km(self) -> list[float]:
        """Return the orbit heights to search, in the order of the configuration."""
        heights_km = self.orbit_heights_km
        return heights_km.values().tolist() if isinstance(heights_km, EvenlySpaced) else list(heights_km)

    def stages(self) -> tuple[StageConfig, StageConfig, StageConfig]:
        """Return the three stages in order, the last with its computed users and duration.

        A duration of n samples has n + 1 time steps, because both ends count, so the last stage takes one
        time step more than it needs. MATLAB does the same.
        """
        num_samples = self.detailed.samples_per_axis()
        detailed = StageConfig(
            num_ues=num_samples,
            duration_s=num_samples * self.sample_time_s,
            min_coverage_pct=self.detailed.min_coverage_pct,
        )
        return self.ultrafast, self.fast, detailed
