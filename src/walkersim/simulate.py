"""Simulate one constellation: which satellites its users see and, optionally, the downlink they get.

    config = load_preset("default_walker_star")
    result = simulate(config)
    result.summary["worst_coverage_pct"]
    result.link.budget.SINR_dB      # [ue, time]

On the command line this is `walkersim simulate`, which also writes the run folder described in
`walkersim.results`.

Memory: without a link only the visible satellites are counted, so any number of users and time steps fits.
Keeping the serving satellites takes 32 bytes per user and time step. A run with a link keeps them and every
term of the link budget: 160 bytes, or 144 with a fixed atmospheric loss. So 2146 users over a day of minutes
take 0.5 GB. The positions of the satellites are never kept.
"""

import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from walkersim import gpu
from walkersim._core import Backhaul, CircularOrbit, Propagator
from walkersim.backhaul import create_backhaul
from walkersim.config import LinkConfig, SimulationConfig
from walkersim.constants import FIXED_LOSS_SKY_TEMPERATURE_K
from walkersim.coverage import ServiceHistory, simulate_coverage, simulate_service, time_grid
from walkersim.geometry.plane_spacing import latitude_nearest_equator_deg
from walkersim.link.kernels import beam_signals, link_budget, throughput
from walkersim.link.p618 import AtmosphereTable, atmospheric_loss, load_table, load_table_for_frequency
from walkersim.link.setup import LinkSetup
from walkersim.link.setup import link_setup as link_setup_from_config
from walkersim.processors import threads_or_all_processors
from walkersim.propagation import (
    create_propagator,
    walker_delta_orbits,
    walker_star_orbits,
    walker_star_orbits_with_seam,
)
from walkersim.results import LinkResult, SimulationResult
from walkersim.users import Users, place_users

P618_TABLE_FOLDER = Path(__file__).parents[2] / "data/p618"
"""The tables that come with the repository. An installed package has none."""


def simulate(
    config: SimulationConfig,
    *,
    link_setup: LinkSetup | None = None,
    store_service: bool = False,
    num_threads: int | None = None,
    device: str = gpu.CPU,
) -> SimulationResult:
    """Run the simulation that `config` describes.

    `link_setup` replaces the gain, power and beams that would be calculated from `config.link`, for example
    to try a beam grid of your own. `num_threads` is the number of processors unless given, and does not
    change the result. Nor does `device`: "gpu" counts the visible satellites on a GPU (`walkersim.gpu`). It
    can do nothing else, so it is refused for a run with a link or with `store_service`.

    `store_service` keeps the serving satellite of every user at every time, its distance and direction, also
    without a link; the memory that takes is at the top of this file.
    """
    if link_setup is not None and config.link is None:
        raise ValueError("a link_setup needs a configuration with a link")
    if device != gpu.CPU and (config.link is not None or store_service):
        raise ValueError("a GPU only counts visible satellites: leave out the link and store_service")
    num_threads = threads_or_all_processors(num_threads)
    wall_time_s: dict[str, float] = {}

    with _timed(wall_time_s, "setup"):
        propagator = propagator_from_config(config)
        backhaul = backhaul_from_config(config)
        users = users_from_config(config)
        times_s = time_grid(config.duration_s, config.sample_time_s, config.include_stop_time)
        link_inputs = _link_inputs(config, link_setup)

    with _timed(wall_time_s, "visibility"):
        problem = (propagator, users.latitude_deg, users.longitude_deg, times_s, config.min_elevation_deg)
        if store_service or config.link is not None:
            service = simulate_service(*problem, num_threads, backhaul)
            coverage = service.coverage()
        else:
            service = None
            coverage = simulate_coverage(*problem, num_threads, backhaul, device)

    link = None
    if link_inputs is not None:
        with _timed(wall_time_s, "link"):
            link = _simulate_link(config.link, link_inputs, propagator, users, times_s, service, num_threads)

    return SimulationResult(users, times_s, coverage, service, link, wall_time_s, num_threads, device)


def orbits_from_config(config: SimulationConfig) -> list[CircularOrbit]:
    """Return the orbit of every satellite of the constellation."""
    constellation = config.constellation
    size = (
        constellation.orbit_height_m,
        constellation.inclination_deg,
        constellation.num_planes,
        constellation.sats_per_plane,
    )
    if constellation.kind == "delta":
        return walker_delta_orbits(*size, int(constellation.phasing))

    if constellation.seam_ratio is not None:
        return walker_star_orbits_with_seam(*size, constellation.seam_ratio)
    seam_latitude_deg = constellation.seam_latitude_deg
    if seam_latitude_deg is None:
        seam_latitude_deg = latitude_nearest_equator_deg(config.latitude_range_deg)
    return walker_star_orbits(*size, seam_latitude_deg, config.min_elevation_deg)


def propagator_from_config(config: SimulationConfig) -> Propagator:
    """Return the propagator of the constellation, with its epoch at the start time."""
    return create_propagator(
        config.propagator, orbits_from_config(config), config.start_time_utc, config.earth_frame
    )


def backhaul_from_config(config: SimulationConfig) -> Backhaul | None:
    """Return how the satellites reach the ground network, or None if they do not need to."""
    if config.backhaul is None:
        return None
    constellation = config.constellation
    return create_backhaul(
        config.backhaul, constellation.kind, orbits_from_config(config), constellation.num_planes
    )


def users_from_config(config: SimulationConfig) -> Users:
    """Place the users in the region."""
    return place_users(config.users, config.latitude_range_deg, config.users.longitude_range_deg)


@dataclass(frozen=True)
class _LinkInputs:
    """What the link budget needs besides the positions of satellites and users."""

    setup: LinkSetup
    setup_is_from_config: bool
    atmosphere: AtmosphereTable | None
    """None for the fixed atmospheric loss."""


def _link_inputs(config: SimulationConfig, own_setup: LinkSetup | None) -> _LinkInputs | None:
    """Return the inputs of the link, or None if the configuration has none."""
    if config.link is None:
        return None
    atmosphere = _atmosphere_table(config.link)
    setup = own_setup or link_setup_from_config(
        config.link, config.constellation.orbit_height_m, config.min_elevation_deg
    )
    return _LinkInputs(setup, own_setup is None, atmosphere)


def _simulate_link(
    link: LinkConfig,
    inputs: _LinkInputs,
    propagator: Propagator,
    users: Users,
    times_s: np.ndarray,
    service: ServiceHistory,
    num_threads: int,
) -> LinkResult:
    """Return the downlink of every user from the satellite that serves it: beams, losses, throughput."""
    signals = beam_signals(
        propagator,
        inputs.setup.beam_grid,
        link,
        users.latitude_deg,
        users.longitude_deg,
        times_s,
        service.serving_satellite,
        num_threads,
    )
    loss_dB, sky_temperature_K = _atmosphere(link, inputs.atmosphere, users, service.elevation_deg)
    budget = link_budget(
        link, signals, service.slant_range_m, service.elevation_deg, loss_dB, sky_temperature_K
    )
    return LinkResult(
        setup=inputs.setup,
        setup_is_from_config=inputs.setup_is_from_config,
        atmospheric_loss_dB=loss_dB,
        sky_temperature_K=sky_temperature_K,
        signals=signals,
        budget=budget,
        throughput=throughput(link, budget.SINR_dB, service.serving_satellite, signals.serving_beam),
    )


def _atmosphere(
    link: LinkConfig, table: AtmosphereTable | None, users: Users, elevation_deg: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Return attenuation (dB) and sky temperature (K), `[ue, time]`, from the table or the fixed loss."""
    if table is not None:
        return atmospheric_loss(table, users.latitude_deg, users.longitude_deg, elevation_deg)
    # Each is one number that looks like an array, without taking its memory.
    loss_dB = np.broadcast_to(link.fixed_atmospheric_loss_dB, elevation_deg.shape)
    return loss_dB, np.broadcast_to(FIXED_LOSS_SKY_TEMPERATURE_K, elevation_deg.shape)


def _atmosphere_table(link: LinkConfig) -> AtmosphereTable | None:
    """Return the P.618 table the link asks for, or None if it uses the fixed loss."""
    if not link.use_P618:
        return None
    if link.P618_table_file is not None:
        return load_table(link.P618_table_file)
    return load_table_for_frequency(P618_TABLE_FOLDER, link.frequency_Hz)


@contextmanager
def _timed(wall_time_s: dict[str, float], phase: str) -> Iterator[None]:
    """Store how long the `with` block takes under the name `phase`."""
    start_s = time.perf_counter()
    yield
    wall_time_s[phase] = time.perf_counter() - start_s
