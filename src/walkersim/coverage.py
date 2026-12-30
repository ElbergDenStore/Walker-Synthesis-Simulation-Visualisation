"""How well a constellation covers a set of users, computed in C++.

    propagator = kepler_propagator(orbits, epoch)
    times_s = time_grid(duration_s=86400, sample_time_s=60)
    coverage = simulate_coverage(propagator, users.latitude_deg, users.longitude_deg, times_s, 20.0)
    coverage.worst_coverage_pct

`simulate_coverage` only counts, so any number of time steps fits in memory. `simulate_service` keeps the
serving satellite of every user at every time, which the link budget needs. When a satellite is visible and
which one serves is written out in `walkersim.reference.visibility`.
"""

import math
import os
from dataclasses import dataclass

import numpy as np

from walkersim import _core

NO_SATELLITE = -1
"""The serving satellite of a user who sees none. The same in C++."""


@dataclass(frozen=True)
class Coverage:
    """How often and by how many satellites each user is covered, all arrays `[ue]`."""

    coverage_probability_pct: np.ndarray
    """Share of the time steps with at least one visible satellite."""
    min_visible_satellites: np.ndarray
    mean_visible_satellites: np.ndarray

    @property
    def worst_coverage_pct(self) -> float:
        """Coverage probability of the worst covered user."""
        return float(self.coverage_probability_pct.min())


@dataclass(frozen=True)
class ServiceHistory:
    """Which satellite serves each user at each time, all arrays `[ue, time]`."""

    num_visible: np.ndarray
    serving_satellite: np.ndarray
    """Index from 0 of the nearest visible satellite, `NO_SATELLITE` (-1) if there is none. The rest is then
    NaN."""
    slant_range_m: np.ndarray
    elevation_deg: np.ndarray
    azimuth_deg: np.ndarray
    """Direction from the user to the satellite, from north over east, 0 to 360 degrees."""

    def coverage(self) -> Coverage:
        """Return the same summary as `simulate_coverage`."""
        return _coverage_from_counts(
            num_covered_steps=(self.num_visible >= 1).sum(axis=1),
            sum_visible=self.num_visible.sum(axis=1),
            min_visible=self.num_visible.min(axis=1),
            num_time_steps=self.num_visible.shape[1],
        )


def simulate_coverage(
    propagator: _core.Propagator,
    latitude_deg: np.ndarray,
    longitude_deg: np.ndarray,
    seconds_since_epoch: np.ndarray,
    min_elevation_deg: float,
    num_threads: int | None = None,
) -> Coverage:
    """Return the coverage of users at height 0 over the given time steps.

    A satellite covers a user at or above `min_elevation_deg`. `num_threads` is the number of processors
    unless given, and does not change the result.
    """
    _check_not_empty(latitude_deg, seconds_since_epoch)
    counts = _core.simulate_coverage(
        propagator,
        latitude_deg,
        longitude_deg,
        seconds_since_epoch,
        min_elevation_deg,
        _num_processors() if num_threads is None else num_threads,
    )
    return _coverage_from_counts(**counts, num_time_steps=len(seconds_since_epoch))


def simulate_service(
    propagator: _core.Propagator,
    latitude_deg: np.ndarray,
    longitude_deg: np.ndarray,
    seconds_since_epoch: np.ndarray,
    min_elevation_deg: float,
    num_threads: int | None = None,
) -> ServiceHistory:
    """Return the serving satellite and its direction for every user and time.

    The arguments are those of `simulate_coverage`. The result takes 32 bytes per user and time step.
    """
    _check_not_empty(latitude_deg, seconds_since_epoch)
    history = _core.simulate_service(
        propagator,
        latitude_deg,
        longitude_deg,
        seconds_since_epoch,
        min_elevation_deg,
        _num_processors() if num_threads is None else num_threads,
    )
    return ServiceHistory(**history)


def time_grid(duration_s: float, sample_time_s: float, include_stop_time: bool = False) -> np.ndarray:
    """Return the time steps 0, sample_time_s, 2 sample_time_s, ... up to and including `duration_s`.

    If the duration is not a whole number of samples, the last step comes before the end. MATLAB's toolbox
    then adds the stop time as one more, shorter step; its fast-math code does not. `include_stop_time` does
    what the toolbox does.
    """
    # The rounding keeps a last step that division errors put just beyond the end (0.3 / 0.1 = 2.9999...).
    duration_in_samples = round(duration_s / sample_time_s, 9)
    num_whole_samples = math.floor(duration_in_samples)
    times_s = np.arange(num_whole_samples + 1) * float(sample_time_s)
    if include_stop_time and num_whole_samples != duration_in_samples:
        times_s = np.append(times_s, duration_s)
    return times_s


def _coverage_from_counts(
    num_covered_steps: np.ndarray, sum_visible: np.ndarray, min_visible: np.ndarray, num_time_steps: int
) -> Coverage:
    return Coverage(
        coverage_probability_pct=100 * num_covered_steps / num_time_steps,
        min_visible_satellites=min_visible,
        mean_visible_satellites=sum_visible / num_time_steps,
    )


def _check_not_empty(latitude_deg: np.ndarray, seconds_since_epoch: np.ndarray) -> None:
    if len(latitude_deg) == 0 or len(seconds_since_epoch) == 0:
        raise ValueError("coverage needs at least one user and one time step")


def _num_processors() -> int:
    return os.cpu_count() or 1
