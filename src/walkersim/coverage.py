"""How well a constellation covers a set of users, computed in C++.

    propagator = kepler_propagator(orbits, epoch)
    times_s = time_grid(duration_s=86400, sample_time_s=60)
    coverage = simulate_coverage(propagator, users.latitude_deg, users.longitude_deg, times_s, 20.0)
    coverage.worst_coverage_pct

`simulate_coverage` only counts, so any number of time steps fits in memory. `find_first_gap` answers whether
the coverage is continuous, and stops as soon as it is not. `simulate_service` keeps the serving satellite of
every user at every time, which the link budget needs. When a satellite is visible and which one serves is
written out in `walkersim.reference.visibility`.

With a `backhaul` (`walkersim.backhaul`), only satellites that reach a ground station at that time can serve.
The others count as not visible.
"""

import math
import os
from dataclasses import dataclass

import numpy as np

from walkersim import _core, gpu

NO_SATELLITE = -1
"""The serving satellite of a user who sees none. The same in C++."""


@dataclass(frozen=True)
class Coverage:
    """How often and by how many satellites each user is covered, all arrays `[ue]`.

    With a backhaul, "visible" means visible and connected to the ground network.
    """

    coverage_probability_pct: np.ndarray
    """Share of the time steps with at least one visible satellite."""
    min_visible_satellites: np.ndarray
    mean_visible_satellites: np.ndarray
    num_uncovered_steps: np.ndarray
    """Time steps without a visible satellite."""
    num_gaps: np.ndarray
    """How many times the user lost coverage: separate runs of uncovered time steps."""
    longest_gap_steps: np.ndarray
    """Time steps in the longest of these runs. A run of n steps is a gap of between n - 1 and n + 1 sample
    times, because what happens between the samples is not seen."""

    @property
    def worst_coverage_pct(self) -> float:
        """Coverage probability of the worst covered user."""
        return float(self.coverage_probability_pct.min())


@dataclass(frozen=True)
class CoverageGap:
    """A user without a satellite at one time: the proof that coverage is not continuous.

    The last two fields say why, and count all satellites, also those without backhaul.
    """

    time_step: int
    ue: int
    best_elevation_deg: float
    """Elevation of the satellite that stood highest for this user. If it is below the limit, the difference
    is how much was missing."""
    num_in_view: int = 0
    """Satellites at or above the minimum elevation, none of which had backhaul. 0 means that the user saw no
    satellite at all."""


@dataclass(frozen=True)
class ServiceHistory:
    """Which satellite serves each user at each time, all arrays `[ue, time]`.

    With a backhaul, "visible" means visible and connected to the ground network.
    """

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
        num_gaps, longest_gap_steps = _count_gaps(self.num_visible == 0)
        return _coverage_from_counts(
            num_covered_steps=(self.num_visible >= 1).sum(axis=1),
            sum_visible=self.num_visible.sum(axis=1),
            min_visible=self.num_visible.min(axis=1),
            num_gaps=num_gaps,
            longest_gap_steps=longest_gap_steps,
            num_time_steps=self.num_visible.shape[1],
        )


def simulate_coverage(
    propagator: _core.Propagator,
    latitude_deg: np.ndarray,
    longitude_deg: np.ndarray,
    seconds_since_epoch: np.ndarray,
    min_elevation_deg: float,
    num_threads: int | None = None,
    backhaul: _core.Backhaul | None = None,
    device: str = gpu.CPU,
) -> Coverage:
    """Return the coverage of users at height 0 over the given time steps.

    A satellite covers a user at or above `min_elevation_deg`. With a `backhaul`, it must also reach a ground
    station at that time. `num_threads` is the number of processors unless given. `device` is "cpu", "gpu"
    or the name of a device in `walkersim.gpu.devices()`. Neither changes the result.
    """
    _check_not_empty(latitude_deg, seconds_since_epoch)
    count = _core.simulate_coverage if device == gpu.CPU else gpu.coverage_kernel(device)
    counts = count(
        propagator,
        latitude_deg,
        longitude_deg,
        seconds_since_epoch,
        min_elevation_deg,
        _num_processors() if num_threads is None else num_threads,
        backhaul=backhaul,
    )
    return _coverage_from_counts(**counts, num_time_steps=len(seconds_since_epoch))


def find_first_gap(
    propagator: _core.Propagator,
    latitude_deg: np.ndarray,
    longitude_deg: np.ndarray,
    seconds_since_epoch: np.ndarray,
    min_elevation_deg: float,
    num_threads: int | None = None,
    backhaul: _core.Backhaul | None = None,
) -> CoverageGap | None:
    """Return the first moment at which a user sees no satellite, or None if all are covered all the time.

    The arguments are those of `simulate_coverage`. The time steps are searched in their order, and nothing
    after the first gap is simulated. If several users are uncovered at that time step, the one deepest in the
    gap is returned: the one whose highest satellite stands lowest. With a `backhaul`, a user who sees no
    satellite at all therefore comes before one who sees only satellites without a ground station.
    """
    _check_not_empty(latitude_deg, seconds_since_epoch)
    gap = _core.find_first_gap(
        propagator,
        latitude_deg,
        longitude_deg,
        seconds_since_epoch,
        min_elevation_deg,
        _num_processors() if num_threads is None else num_threads,
        backhaul=backhaul,
    )
    return None if gap is None else CoverageGap(*gap)


def simulate_service(
    propagator: _core.Propagator,
    latitude_deg: np.ndarray,
    longitude_deg: np.ndarray,
    seconds_since_epoch: np.ndarray,
    min_elevation_deg: float,
    num_threads: int | None = None,
    backhaul: _core.Backhaul | None = None,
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
        backhaul=backhaul,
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
    num_covered_steps: np.ndarray,
    sum_visible: np.ndarray,
    min_visible: np.ndarray,
    num_gaps: np.ndarray,
    longest_gap_steps: np.ndarray,
    num_time_steps: int,
) -> Coverage:
    return Coverage(
        coverage_probability_pct=100 * num_covered_steps / num_time_steps,
        min_visible_satellites=min_visible,
        mean_visible_satellites=sum_visible / num_time_steps,
        num_uncovered_steps=num_time_steps - num_covered_steps,
        num_gaps=num_gaps,
        longest_gap_steps=longest_gap_steps,
    )


def _count_gaps(is_uncovered: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return the number of runs of True and the length of the longest, `[ue]`, from `[ue, time]`."""
    num_gaps = np.zeros(len(is_uncovered), dtype=np.int64)
    longest_gap_steps = np.zeros(len(is_uncovered), dtype=np.int64)
    current_gap_steps = np.zeros(len(is_uncovered), dtype=np.int64)
    for is_uncovered_now in is_uncovered.T:
        current_gap_steps = np.where(is_uncovered_now, current_gap_steps + 1, 0)
        num_gaps += current_gap_steps == 1
        longest_gap_steps = np.maximum(longest_gap_steps, current_gap_steps)
    return num_gaps, longest_gap_steps


def _check_not_empty(latitude_deg: np.ndarray, seconds_since_epoch: np.ndarray) -> None:
    if len(latitude_deg) == 0 or len(seconds_since_epoch) == 0:
        raise ValueError("coverage needs at least one user and one time step")


def _num_processors() -> int:
    return os.cpu_count() or 1
