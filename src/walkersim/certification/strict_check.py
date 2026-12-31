"""The sampled check with a hundred times the samples of the last search stage: f_A = f_T = 1e-4.

This is the first option of reviewer 1, "a stricter test, for instance f_A = f_T = 1E-4", and the answer to
reviewer 3's "more ground-based points and shorter simulation time steps". The number of users and of time
steps comes from the paper's equation (10), through `DetailedStageConfig`.

Two time grids are used:

- `paper_step`: the paper's 660 s, over 164 days. Successive steps meet unrelated phases of the constellation.
- `short_step`: 10 s, over 60 hours. A satellite moves by 0.6 degrees between two steps, so a gap that lasts
  10 s is always met by a time step (not always by a user), but only 60 hours are seen.
"""

import time
from dataclasses import dataclass
from datetime import timedelta

import numpy as np

from walkersim.config.synthesis import DetailedStageConfig
from walkersim.coverage import simulate_coverage, time_grid
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement
from walkersim.propagation import kepler_propagator
from walkersim.users import equal_area_users

STRICT_SAMPLING = DetailedStageConfig(
    certainty=0.99, uncovered_area_fraction=1e-4, uncovered_time_fraction=1e-4
)
SAMPLE_TIMES_s = {"paper_step": 660.0, "short_step": 10.0}
START_TIME_WINDOW_s = 172_800.0
"""Start times are drawn from 48 hours about the zone's start time, as in the search."""


@dataclass(frozen=True)
class StrictResult:
    """What one strict simulation saw."""

    time_grid: str
    start_time_utc: str
    num_ues: int
    num_steps: int
    sample_time_s: float
    num_uncovered_samples: int
    num_ues_with_gap: int
    worst_coverage_pct: float
    worst_latitude_deg: float
    worst_longitude_deg: float
    wall_time_s: float


def check_strictly(
    design: Design,
    zone: ZoneRequirement,
    grid_name: str,
    start_number: int,
    num_threads: int,
    sampling: DetailedStageConfig = STRICT_SAMPLING,
) -> StrictResult:
    """Simulate a design on many users and time steps from the start time with the given number.

    The start time depends on the number only, so all designs are seen from the same start times.
    """
    begin_s = time.perf_counter()
    offset_s = (np.random.default_rng([29, start_number]).random() - 0.5) * START_TIME_WINDOW_s
    start_time_utc = zone.start_time_utc + timedelta(seconds=offset_s)

    num_samples = sampling.samples_per_axis()
    sample_time_s = SAMPLE_TIMES_s[grid_name]
    users = equal_area_users(zone.latitude_range_deg, (-180.0, 180.0), num_samples)
    times_s = time_grid((num_samples - 1) * sample_time_s, sample_time_s)
    coverage = simulate_coverage(
        kepler_propagator(design.orbits(zone), start_time_utc, zone.earth_frame),
        users.latitude_deg,
        users.longitude_deg,
        times_s,
        zone.min_elevation_deg,
        num_threads,
    )
    uncovered_steps = np.rint((1 - coverage.coverage_probability_pct / 100) * len(times_s)).astype(int)
    worst = int(uncovered_steps.argmax())
    return StrictResult(
        time_grid=grid_name,
        start_time_utc=start_time_utc.isoformat(timespec="seconds"),
        num_ues=num_samples,
        num_steps=len(times_s),
        sample_time_s=sample_time_s,
        num_uncovered_samples=int(uncovered_steps.sum()),
        num_ues_with_gap=int(np.count_nonzero(uncovered_steps)),
        worst_coverage_pct=round(coverage.worst_coverage_pct, 5),
        worst_latitude_deg=round(float(users.latitude_deg[worst]), 4),
        worst_longitude_deg=round(float(users.longitude_deg[worst]), 4),
        wall_time_s=round(time.perf_counter() - begin_s, 1),
    )
