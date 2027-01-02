"""Configuration of the numerical synthesis: the search for the smallest constellation that covers a region.

At each orbit height the search takes candidates from the smallest number of satellites upwards, and asks of
each whether it leaves any user without a satellite at any time, or with fewer than `min_satellites_in_view`.
`verification` says how that is decided:

- `exact`: for every place and all time, with a proof. A design that covers comes with its margin. It applies
  to circular orbits and a band of latitudes; `walkersim/config/exact_search.py` has the full list.
- `sampled`: by simulating users at chosen places and times, in three stages from a quick look to a long one.
  A gap that is found is certain; that none is found is evidence, not proof. This works for every propagator,
  region and ground network.

What a sampled stage asks for is its `min_coverage_pct`. 100, the default, is the requirement itself: a
candidate is rejected at the first user and time without a satellite. Less than 100 is a coverage threshold,
which lets candidates with known gaps go on. The published paper used 99, 99.9 and 99.999 percent
(configs/delta_sweep_coverage_threshold.toml).
"""

import math
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated, Literal

import numpy as np

from walkersim.config.backhaul import BackhaulConfig
from walkersim.config.checks import (
    check,
    check_choices,
    check_inclination_is_in_degrees,
    check_links_are_below_orbit,
    check_longitudes,
    check_min_satellites_in_view,
    check_positive,
    check_region,
    check_utc,
)
from walkersim.config.exact_search import obstacles_to_proof
from walkersim.config.plausible import ORBIT_HEIGHT, Between, check_ranges
from walkersim.config.simulation import ConstellationKind, EarthFrameName, PropagatorName
from walkersim.numerics import linspace
from walkersim.users import DISTRIBUTIONS

MomentLayout = Literal["random", "even"]
"""How the moments of a sampled stage are spread: a field of `SynthesisConfig`."""

Verification = Literal["exact", "sampled"]
"""How a search decides that a constellation covers the region."""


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
        """Return the values as an array of length `count`."""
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
        check(self, "duration_s", math.isfinite(self.duration_s), "a time that ends")
        check(self, "min_coverage_pct", 0 <= self.min_coverage_pct <= 100, "a percentage from 0 to 100")


@dataclass(frozen=True, kw_only=True)
class DetailedStageConfig:
    """The last stage, sized by the statistical certainty it must give.

    If a fraction `uncovered_area_fraction` of the region were uncovered for a fraction
    `uncovered_time_fraction` of the time, one random sample would miss it with probability 1 - f_A f_T. To
    hit it at least once with probability `certainty` takes N = ln(1 - certainty) / ln(1 - f_A f_T) samples
    (equation (10) of the paper). They are split evenly: sqrt(N) users by sqrt(N) time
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
    verification: Verification
    """`exact` proves for every place and all time that a design covers. `sampled` simulates users at chosen
    places and times. Asking for `exact` where it does not apply is an error; see the top of this file."""
    orbit_heights_km: Annotated[EvenlySpaced | tuple[float, ...], ORBIT_HEIGHT]
    """In a TOML file `{ first = 500, last = 1200, count = 8 }`, or a list such as `[550, 1200]`."""
    latitude_range_deg: tuple[float, float]
    """Region to cover, south to north."""
    min_elevation_deg: float
    min_satellites_in_view: int = 1
    """How many satellites every place must have at or above `min_elevation_deg`, at all times. More than 1
    needs `verification = "exact"`."""
    num_planes_range: tuple[int, int]
    """Smallest and largest number of planes, both included."""
    sats_per_plane_range: tuple[int, int]
    """Smallest and largest number of satellites per plane, both included."""
    inclination_deg: Annotated[EvenlySpaced, Between("0 degrees", "180 degrees")]
    """Ascending or descending: the candidates are the same."""
    target_num_candidates: int
    """The search stops at the number of satellites at which this many constellations in total have passed. It
    tries all candidates of that size, so it can return more."""
    min_num_sats: int = 0
    """Candidates with fewer satellites are not tried."""
    max_num_sats: int | None = None
    """Candidates with more satellites are not tried. None: whatever the ranges allow."""
    seam_ratio: EvenlySpaced | None = None
    """Of a Walker Star: how far apart its planes are, as the distance at the seam, where they move in
    opposite directions, divided by that between the others. P planes are then 180 / (P - 1 + ratio) degrees
    apart. None: one distance, from the street-of-coverage formula."""
    stop_at_fewest_planes: bool = False
    """Whether the search may stop within a size. It then tries each size from the fewest planes upwards, and
    ends at the first number of planes at which enough constellations in total have passed."""
    longitude_range_deg: tuple[float, float] = (-180.0, 180.0)
    start_time_utc: datetime = datetime(2025, 6, 1, tzinfo=UTC)
    """The time from which `exact` counts the time of a gap. For `sampled`, the middle of the window from
    which each candidate's start times are drawn at random."""
    propagator: PropagatorName = "kepler"
    earth_frame: EarthFrameName = "equator_of_date"
    """The axes in which the inclinations are given, as in `SimulationConfig`."""
    backhaul: BackhaulConfig | None = None
    """How a satellite must reach the ground network to serve users, as in `SimulationConfig`."""

    # Only `sampled` uses what follows. The values are those of the published paper, but for the first two.
    user_layout: str = "spiral"
    """How the users of the stages are spread: a name in `walkersim.users.DISTRIBUTIONS` that needs only their
    number. `spiral` gives each a latitude of its own. `equal_area` puts them in rows, as the published paper
    did, and gaps between two rows go unseen."""
    moment_layout: MomentLayout = "random"
    """When a stage looks. `random`: once in every `sample_time_s`, at a moment in it drawn from the seed, and
    at others from each start time. `even`: every `sample_time_s`, as the published paper did. After a few
    minutes a constellation has the same pattern of satellites again. Even steps can keep time with that, and
    then they see few moments of the pattern, the same ones from every start time."""
    closer_look: bool = True
    """Whether the last stage begins with a closer look at one repeat of the candidate's pattern, in steps of
    0.2 degrees and then closer and closer to where the satellites stand lowest (`synthesis/closer_look.py`).
    It finds most shallow gaps that the users of the stages miss, and takes a few tenths of a second. It looks
    for places without any satellite, whatever `backhaul` requires besides. A last stage with a coverage
    threshold goes without."""
    num_start_times: int = 3
    """A candidate must pass every stage from each of this many random start times. A design at the edge of
    what covers the region has rare, short gaps, which one start time can miss."""
    num_confirming_start_times: int = 0
    """With more than 0, the last stage, which takes nearly all the time, is for the design that is shown
    only, from so many more random start times. The other designs pass after the stages before. If a gap turns
    up, the design is rejected and the next one is tested. 0: every candidate must pass every stage."""
    start_time_window_s: Annotated[float, Between("0 s", "3 660 days")] = 172_800.0
    """Length of the window of start times, 48 h; 0 starts every candidate at `start_time_utc`."""
    seed: int = 0
    sample_time_s: Annotated[float, Between("1 ms", "1 days")] = 660.0
    ultrafast: StageConfig = StageConfig(num_ues=200, duration_s=3 * 3600.0)
    fast: StageConfig = StageConfig(num_ues=800, duration_s=50 * 3600.0)
    detailed: DetailedStageConfig = DetailedStageConfig(
        certainty=0.99, uncovered_area_fraction=0.001, uncovered_time_fraction=0.001
    )

    def __post_init__(self) -> None:
        check_choices(self)
        check_region(self)
        check_min_satellites_in_view(self)
        check_longitudes(self)
        check_utc(self, "start_time_utc")
        layouts = [name for name, one in DISTRIBUTIONS.items() if one.settings == ("num_ues",)]
        check(self, "user_layout", self.user_layout in layouts, f"one of {', '.join(map(repr, layouts))}")
        for field in ("num_planes_range", "sats_per_plane_range"):
            smallest, largest = getattr(self, field)
            check(self, field, 1 <= smallest <= largest, "[smallest, largest], at least 1")
        check_ranges(self)
        check_positive(self, "target_num_candidates", "num_start_times")
        check(self, "num_confirming_start_times", self.num_confirming_start_times >= 0, "0 or more")
        if self.max_num_sats is not None:
            is_range = self.max_num_sats >= max(self.min_num_sats, 1)
            check(self, "max_num_sats", is_range, "at least 1 and at least min_num_sats")
        if self.seam_ratio is not None:
            check(self, "seam_ratio", self.kind == "star", "none, because only a star has a seam")
            smallest_ratio = min(self.seam_ratio.first, self.seam_ratio.last)
            check(self, "seam_ratio", smallest_ratio > 0, "values above 0")
        heights_km = self.orbit_heights_km
        if isinstance(heights_km, EvenlySpaced):  # its ends are enough here, however many lie between them
            heights_km = (heights_km.first, heights_km.last)
        check(self, "orbit_heights_km", len(heights_km) > 0, "at least one orbit height")
        # The range may ascend or descend. If its largest inclination is too low to serve the region, all are.
        largest_deg = max(self.inclination_deg.first, self.inclination_deg.last)
        check_inclination_is_in_degrees(self, largest_deg, max(heights_km) * 1e3)
        check_links_are_below_orbit(self.backhaul, min(heights_km) * 1e3)
        if self.verification == "exact":
            self._check_that_a_proof_is_possible()
        elif self.min_satellites_in_view > 1:
            raise ValueError(
                f"min_satellites_in_view = {self.min_satellites_in_view} is not possible with "
                'verification = "sampled", which only looks for users without any satellite. '
                'verification = "exact" would do'
            )

    def _check_that_a_proof_is_possible(self) -> None:
        obstacles = obstacles_to_proof(
            self.propagator,
            self.earth_frame,
            self.longitude_range_deg,
            has_backhaul=self.backhaul is not None,
        )
        if self.allows_gaps:
            obstacles.append("a min_coverage_pct below 100 allows gaps (leave it out)")
        if obstacles:
            raise ValueError(
                f'verification = "exact" is not possible here: {"; ".join(obstacles)}. '
                'Or choose verification = "sampled", which gives evidence instead of a proof'
            )

    @property
    def allows_gaps(self) -> bool:
        """Whether a sampled stage lets a candidate pass that has been seen to have a gap."""
        return any(stage.min_coverage_pct < 100 for stage in self.stages())

    def orbit_height_values_km(self) -> list[float]:
        """Return the orbit heights to search, in the order of the configuration."""
        heights_km = self.orbit_heights_km
        return heights_km.values().tolist() if isinstance(heights_km, EvenlySpaced) else list(heights_km)

    def stages(self) -> tuple[StageConfig, StageConfig, StageConfig]:
        """Return the three stages in order, the last with its computed users and duration.

        A duration of n samples has n + 1 time steps, because both ends count, so the last stage takes one
        time step more than it needs.
        """
        num_samples = self.detailed.samples_per_axis()
        detailed = StageConfig(
            num_ues=num_samples,
            duration_s=num_samples * self.sample_time_s,
            min_coverage_pct=self.detailed.min_coverage_pct,
        )
        return self.ultrafast, self.fast, detailed
