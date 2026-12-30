"""The stages of a grid search: ever longer simulations that a candidate must pass one after the other."""

from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np

from walkersim import _core
from walkersim.config.simulation import EarthFrameName
from walkersim.config.synthesis import SynthesisConfig
from walkersim.coverage import simulate_coverage, time_grid
from walkersim.propagation import create_propagator, walker_delta_orbits, walker_star_orbits
from walkersim.synthesis.plane_spacing import latitude_nearest_equator_deg
from walkersim.users import equal_area_users


@dataclass(frozen=True, kw_only=True)
class Stage:
    """Everything that sets one stage apart from the others."""

    name: str
    num_ues: int
    duration_s: float
    min_coverage_pct: float
    """Time coverage that the worst-covered user must have, in percent; see `limit_passes`."""
    limit_passes: bool
    """Whether a coverage of exactly `min_coverage_pct` passes, or only one above it."""
    earth_frame: EarthFrameName
    """Conversion to Earth-fixed positions, see `kepler_propagator`. SGP4 needs `iau_2006`."""
    include_stop_time: bool
    """Whether the end of the stage is a time step even if it is not a whole number of samples away."""

    def passes(self, worst_coverage_pct: float | np.ndarray) -> bool | np.ndarray:
        """Return whether a coverage passes this stage. NaN, for a stage that was not run, does not."""
        if self.limit_passes:
            return worst_coverage_pct >= self.min_coverage_pct
        return worst_coverage_pct > self.min_coverage_pct


def stages_of(config: SynthesisConfig) -> tuple[Stage, Stage, Stage]:
    """Return the three stages of a configuration, all in the Earth frame `config.earth_frame`.

    gridsearch.m differs in the first stage only. For its exact set-up, change that stage:

        first, second, third = stages_of(config)
        first = dataclasses.replace(first, earth_frame="sidereal_rotation", include_stop_time=False)
        gridsearch(config, orbit_height_m, stages=(first, second, third))
    """
    ultrafast, fast, detailed = (
        Stage(
            name=name,
            num_ues=stage.num_ues,
            duration_s=stage.duration_s,
            min_coverage_pct=stage.min_coverage_pct,
            limit_passes=name != "detailed",
            earth_frame=config.earth_frame,
            include_stop_time=True,
        )
        for name, stage in zip(("ultrafast", "fast", "detailed"), config.stages(), strict=True)
    )
    return ultrafast, fast, detailed


def draw_start_time(config: SynthesisConfig, candidate_index: int) -> datetime:
    """Return the start time of one candidate, uniformly random within the configured window.

    It depends on the seed and the candidate's index in the full grid only, not on the order of evaluation.
    """
    random = np.random.default_rng([config.seed, candidate_index])
    offset_s = (random.random() - 0.5) * config.start_time_window_s
    return config.start_time_utc + timedelta(seconds=offset_s)


def worst_coverage_pct(
    config: SynthesisConfig,
    orbit_height_m: float,
    candidate: np.void,
    stage: Stage,
    start_time_utc: datetime,
    num_threads: int = 1,
) -> float:
    """Simulate one candidate (an element of `candidate_grid`) for one stage.

    Returns the share of the time steps, in percent, in which the worst-covered user sees a satellite.
    """
    orbits = _orbits(config, orbit_height_m, candidate)
    propagator = create_propagator(config.propagator, orbits, start_time_utc, stage.earth_frame)
    users = equal_area_users(config.latitude_range_deg, config.longitude_range_deg, stage.num_ues)
    times_s = time_grid(stage.duration_s, config.sample_time_s, stage.include_stop_time)
    coverage = simulate_coverage(
        propagator, users.latitude_deg, users.longitude_deg, times_s, config.min_elevation_deg, num_threads
    )
    return coverage.worst_coverage_pct


def _orbits(config: SynthesisConfig, orbit_height_m: float, candidate: np.void) -> list[_core.CircularOrbit]:
    """Return the orbits of a candidate. A star closes at the latitude nearest the equator."""
    inclination_deg = float(candidate["inclination_deg"])
    num_planes = int(candidate["num_planes"])
    sats_per_plane = int(candidate["sats_per_plane"])
    if config.kind == "star":
        return walker_star_orbits(
            orbit_height_m,
            inclination_deg,
            num_planes,
            sats_per_plane,
            latitude_nearest_equator_deg(config.latitude_range_deg),
            config.min_elevation_deg,
        )
    phasing = int(candidate["phasing"])
    return walker_delta_orbits(orbit_height_m, inclination_deg, num_planes, sats_per_plane, phasing)
