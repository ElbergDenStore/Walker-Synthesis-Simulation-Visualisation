"""Simulate one constellation: which satellites its users see and, optionally, the downlink they get.

    config = load_preset("default_walker_star")
    result = simulate(config)
    result.summary["worst_coverage_pct"]
    result.link.budget.SINR_dB      # [ue, time]

This is Constellation_simulator.m. On the command line it is `walkersim simulate`, which also writes the run
folder described in `walkersim.results`.
"""

import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from walkersim import gpu
from walkersim._core import Backhaul, CircularOrbit, Propagator
from walkersim.backhaul import create_backhaul
from walkersim.config import LinkConfig, SimulationConfig
from walkersim.constants import FIXED_LOSS_SKY_TEMPERATURE_K
from walkersim.coverage import ServiceHistory, simulate_coverage, simulate_service, time_grid
from walkersim.link.kernels import beam_signals, link_budget, throughput
from walkersim.link.p618 import AtmosphereTable, atmospheric_loss, load_table, load_table_for_frequency
from walkersim.link.result_types import BeamSignals
from walkersim.link.setup import LinkSetup
from walkersim.link.setup import link_setup as link_setup_from_config
from walkersim.propagation import (
    create_propagator,
    walker_delta_orbits,
    walker_star_orbits,
    walker_star_orbits_with_seam,
)
from walkersim.results import LinkResult, SimulationResult
from walkersim.synthesis.plane_spacing import latitude_nearest_equator_deg
from walkersim.users import Users, equal_area_users, random_users, users_outside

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

    Without a link only the visible satellites are counted, so any number of users and time steps fits in
    memory. `store_service` keeps the serving satellite, its distance and direction as well, which takes 32
    bytes per user and time step. A run with a link always keeps them, together with every term of the link
    budget: 160 bytes per user and time step, or 144 with a fixed atmospheric loss. So 2146 users over a day
    of minutes take 0.5 GB. The positions of the satellites are not kept.
    """
    if link_setup is not None and config.link is None:
        raise ValueError("a link_setup needs a configuration with a link")
    if device != gpu.CPU and (config.link is not None or store_service):
        raise ValueError("a GPU only counts visible satellites: leave out the link and store_service")
    num_threads = (os.cpu_count() or 1) if num_threads is None else num_threads
    wall_time_s: dict[str, float] = {}

    with _timed(wall_time_s, "setup"):
        propagator = propagator_from_config(config)
        backhaul = backhaul_from_config(config)
        users = users_from_config(config)
        times_s = time_grid(config.duration_s, config.sample_time_s, config.include_stop_time)
        setup_is_from_config = link_setup is None
        atmosphere = None
        if config.link is not None:
            atmosphere = _atmosphere_table(config.link)
            link_setup = link_setup or link_setup_from_config(
                config.link, config.constellation.orbit_height_m, config.min_elevation_deg
            )

    with _timed(wall_time_s, "visibility"):
        problem = (propagator, users.latitude_deg, users.longitude_deg, times_s, config.min_elevation_deg)
        if config.link is None and not store_service:
            service = None
            coverage = simulate_coverage(*problem, num_threads, backhaul, device)
        else:
            service = simulate_service(*problem, num_threads, backhaul)
            coverage = service.coverage()

    link = None
    if config.link is not None:
        with _timed(wall_time_s, "link"):
            signals = beam_signals(
                propagator,
                link_setup.beam_grid,
                config.link,
                users.latitude_deg,
                users.longitude_deg,
                times_s,
                service.serving_satellite,
                num_threads,
            )
            link = _link_result(
                config.link, link_setup, setup_is_from_config, atmosphere, users, service, signals
            )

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
    users = config.users
    region = (config.latitude_range_deg, users.longitude_range_deg)
    if users.kind == "equal_area":
        return users_outside(users.excluded_boxes, equal_area_users(*region, users.num_ues))
    if users.kind == "random":
        return users_outside(users.excluded_boxes, random_users(*region, users.num_ues, users.seed))

    # needs rasterio, which is only installed with the extra `population`
    from walkersim.users.population import population_users

    return population_users(
        users.population_file, *region, users.people_per_ue, users.seed, users.excluded_boxes
    ).users


def _link_result(
    link: LinkConfig,
    setup: LinkSetup,
    setup_is_from_config: bool,
    atmosphere: AtmosphereTable | None,
    users: Users,
    service: ServiceHistory,
    signals: BeamSignals,
) -> LinkResult:
    """Return the link budget of every user from the signals of the beams."""
    if atmosphere is None:
        shape = service.elevation_deg.shape
        # One number that looks like an array `[ue, time]`, without taking its memory.
        loss_dB = np.broadcast_to(link.fixed_atmospheric_loss_dB, shape)
        sky_temperature_K = np.broadcast_to(FIXED_LOSS_SKY_TEMPERATURE_K, shape)
    else:
        loss_dB, sky_temperature_K = atmospheric_loss(
            atmosphere, users.latitude_deg, users.longitude_deg, service.elevation_deg
        )
    budget = link_budget(
        link, signals, service.slant_range_m, service.elevation_deg, loss_dB, sky_temperature_K
    )
    return LinkResult(
        setup=setup,
        setup_is_from_config=setup_is_from_config,
        atmospheric_loss_dB=loss_dB,
        sky_temperature_K=sky_temperature_K,
        signals=signals,
        budget=budget,
        throughput=throughput(link, budget.SINR_dB, service.serving_satellite, signals.serving_beam),
    )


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
