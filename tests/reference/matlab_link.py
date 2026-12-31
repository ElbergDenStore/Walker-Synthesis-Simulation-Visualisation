"""The link model of the MATLAB code, rebuilt from the package's functions with MATLAB's inputs.

The package computes the link differently on purpose (docs/deviations.md). To compare numbers with MATLAB's,
this file computes the inputs that the MATLAB code used:

- a sphere of 6371 km in every closed formula of the set-up
- beams up to one beam radius beyond the footprint, each with the EIRP for the distance to its own centre
- the direction to a user from the azimuth at the user, not in the axes of the satellite
- interference from the 15 nearest beams on the same channel of the serving satellite, and none below 2^-52
  mW/Hz
- the whole band for every beam
- Boltzmann's constant rounded to 1.38e-23 J/K

`implementation` is the C++ core (`KERNEL`) or the NumPy twin (`TWIN`).
"""

import math
from dataclasses import dataclass, replace
from types import SimpleNamespace

import numpy as np

from walkersim.config import LinkConfig, SimulationConfig
from walkersim.constants import (
    BOLTZMANN_J_K,
    FIXED_LOSS_SKY_TEMPERATURE_K,
    NOISE_REFERENCE_TEMPERATURE_K,
    EARTH_RADIUS_EQUATOR_m,
)
from walkersim.coverage import ServiceHistory
from walkersim.geometry.frequency_reuse import reuse_channels
from walkersim.geometry.satellite_view import nadir_angle_deg, slant_range_in_direction_m
from walkersim.link import kernels
from walkersim.link.beams import (
    NO_BEAM,
    BeamGrid,
    half_power_radius,
    hexagonal_lattice,
    lattice_to_uv,
    num_elements_per_side_for,
)
from walkersim.link.pfd import EIRP_density_for_PFD_dBm_Hz, max_tx_power_dBm
from walkersim.link.result_types import BeamSignals, LinkBudget
from walkersim.link.setup import LinkSetup
from walkersim.link.tx_gain import height_adjusted_tx_gain_dBi
from walkersim.reference import beam_gain, link_budget, throughput
from walkersim.results import LinkResult, SimulationResult
from walkersim.simulate import simulate

SPHERE_RADIUS_m = 6_371_000.0
ROUNDED_BOLTZMANN_J_K = 1.38e-23
NUM_INTERFERING_BEAMS = 15
LEAST_INTERFERENCE_mW_Hz = np.finfo(float).eps

KERNEL = SimpleNamespace(
    nearest_beam=lambda grid, u, v: kernels.beam_pattern(grid).nearest_beam(u, v),
    EIRP_density_mW_Hz=lambda grid, beam, u, v: kernels.beam_pattern(grid).EIRP_density_mW_Hz(beam, u, v),
    link_budget=kernels.link_budget,
    throughput=kernels.throughput,
)
TWIN = SimpleNamespace(
    nearest_beam=beam_gain.nearest_beam,
    EIRP_density_mW_Hz=beam_gain.EIRP_density_mW_Hz,
    link_budget=link_budget.link_budget,
    throughput=throughput.throughput,
)


@dataclass(frozen=True, eq=False)
class BeamsOfMatlab:
    """A beam grid, and the beams that MATLAB counts as interference."""

    grid: BeamGrid
    interfering_beams: np.ndarray
    """`[beam, neighbour]`: beam numbers from 0, nearest first, filled up with `NO_BEAM`."""


def hexagonal_beams_of_matlab(
    tx_gain_dBi: float,
    orbit_height_m: float,
    min_elevation_deg: float,
    target_PFD_dBW_m2_MHz: float,
    frequency_reuse_factor: int,
) -> BeamsOfMatlab:
    """Return the beams of calculate_hexagonal_beams.m."""
    num_elements_per_side = num_elements_per_side_for(tx_gain_dBi)
    beam_radius = half_power_radius(num_elements_per_side)
    edge_deg = nadir_angle_deg(orbit_height_m, min_elevation_deg, SPHERE_RADIUS_m)
    column, row = hexagonal_lattice(beam_radius, math.sin(math.radians(edge_deg)) + beam_radius)
    u_center, v_center = lattice_to_uv(column, row, beam_radius)
    if frequency_reuse_factor in (1, 3, 4):
        channel = reuse_channels(column, row, frequency_reuse_factor)
    else:
        channel = np.arange(1, len(column) + 1) % frequency_reuse_factor
    distance_m = slant_range_in_direction_m(orbit_height_m, np.hypot(u_center, v_center), SPHERE_RADIUS_m)
    grid = BeamGrid(
        u_center=u_center,
        v_center=v_center,
        EIRP_density_dBm_Hz=EIRP_density_for_PFD_dBm_Hz(target_PFD_dBW_m2_MHz, distance_m),
        channel=channel,
        num_elements_u=num_elements_per_side,
        num_elements_v=num_elements_per_side,
        elements_face_beam=False,
    )
    return BeamsOfMatlab(grid, nearest_co_channel_beams(grid))


def nearest_co_channel_beams(grid: BeamGrid) -> np.ndarray:
    """Return for each beam the 15 nearest beams on its channel.

    Many beams are equally far away up to rounding error, and the error decides their order. Matching MATLAB
    therefore takes exactly this expression for the distance (not `hypot`) and a stable sort.
    """
    neighbours = np.full((grid.num_beams, NUM_INTERFERING_BEAMS), NO_BEAM)
    for beam in range(grid.num_beams):
        others = np.flatnonzero(grid.channel == grid.channel[beam])
        others = others[others != beam]
        distance = np.sqrt(
            (grid.u_center[others] - grid.u_center[beam]) ** 2
            + (grid.v_center[others] - grid.v_center[beam]) ** 2
        )
        nearest = others[np.argsort(distance, kind="stable")][:NUM_INTERFERING_BEAMS]
        neighbours[beam, : len(nearest)] = nearest
    return neighbours


def link_setup_of_matlab(link: LinkConfig, orbit_height_m: float, min_elevation_deg: float) -> LinkSetup:
    """Return the gain and power of default_config.m, with the beams of `hexagonal_beams_of_matlab`.

    The maximum EIRP is the power that makes up for the steering loss at the edge, plus the gain without that
    loss.
    """
    orbit = (orbit_height_m, min_elevation_deg)
    tx_gain_dBi = float(height_adjusted_tx_gain_dBi(*orbit, link.frequency_Hz, SPHERE_RADIUS_m))
    power_dBm = float(
        max_tx_power_dBm(link.target_PFD_dBW_m2_MHz, tx_gain_dBi, link.bandwidth_Hz, *orbit, SPHERE_RADIUS_m)
    )
    beams = hexagonal_beams_of_matlab(
        tx_gain_dBi, *orbit, link.target_PFD_dBW_m2_MHz, link.beams.frequency_reuse_factor
    )
    max_EIRP_dBm = power_dBm + tx_gain_dBi
    return LinkSetup(
        tx_gain_dBi=tx_gain_dBi,
        max_tx_power_dBm=power_dBm,
        max_EIRP_dBm=max_EIRP_dBm,
        max_EIRP_density_dBm_Hz=max_EIRP_dBm - 10 * math.log10(link.bandwidth_Hz),
        beam_grid=beams.grid,
    )


def link_setup_of_default_config(
    link: LinkConfig, orbit_height_m: float, min_elevation_deg: float
) -> LinkSetup:
    """Return the set-up of default_config.m, whose beams are about 111 dB too strong.

    It passes the maximum EIRP density where the target PFD belongs (docs/deviations.md).
    """
    setup = link_setup_of_matlab(link, orbit_height_m, min_elevation_deg)
    beams = hexagonal_beams_of_matlab(
        setup.tx_gain_dBi,
        orbit_height_m,
        min_elevation_deg,
        setup.max_EIRP_density_dBm_Hz,
        link.beams.frequency_reuse_factor,
    )
    return replace(setup, beam_grid=beams.grid)


def direction_from_user_azimuth(
    elevation_deg: np.ndarray, azimuth_deg: np.ndarray, orbit_height_m: float
) -> tuple[np.ndarray, np.ndarray]:
    """Return u and v as beam_gain_and_interference.m does: u to the north and v to the east at the user.

    The distance from (0, 0) is the sine of the nadir angle, by the law of sines. The user lies opposite to
    where it sees the satellite.
    """
    ratio = EARTH_RADIUS_EQUATOR_m / (EARTH_RADIUS_EQUATOR_m + orbit_height_m)
    sin_nadir_angle = ratio * np.cos(np.radians(elevation_deg))
    azimuth_from_satellite = np.radians(azimuth_deg + 180)
    return sin_nadir_angle * np.cos(azimuth_from_satellite), sin_nadir_angle * np.sin(azimuth_from_satellite)


def beam_signals_of_matlab(
    implementation: SimpleNamespace,
    beams: BeamsOfMatlab,
    link: LinkConfig,
    orbit_height_m: float,
    elevation_deg: np.ndarray,
    azimuth_deg: np.ndarray,
) -> BeamSignals:
    """Return what beam_gain_and_interference.m does. A NaN elevation means that there is no link."""
    has_link = ~np.isnan(elevation_deg)
    u, v = direction_from_user_azimuth(
        np.nan_to_num(elevation_deg), np.nan_to_num(azimuth_deg), orbit_height_m
    )
    serving_beam = implementation.nearest_beam(beams.grid, u, v)
    carrier_mW_Hz = implementation.EIRP_density_mW_Hz(beams.grid, serving_beam, u, v)

    interfering = beams.interfering_beams[serving_beam]  # [ue, time, neighbour]
    each_mW_Hz = implementation.EIRP_density_mW_Hz(beams.grid, interfering, u[..., None], v[..., None])
    sum_mW_Hz = np.where(interfering == NO_BEAM, 0, each_mW_Hz).sum(axis=-1)
    interference_mW_Hz = np.maximum(link.resource_utilisation * sum_mW_Hz, LEAST_INTERFERENCE_mW_Hz)
    if link.interference == "none":
        interference_mW_Hz = np.zeros_like(carrier_mW_Hz)
    with np.errstate(divide="ignore"):
        carrier_dBm_Hz, interference_dBm_Hz = 10 * np.log10(carrier_mW_Hz), 10 * np.log10(interference_mW_Hz)
    return BeamSignals(
        serving_beam=np.where(has_link, serving_beam, NO_BEAM).astype(np.int32),
        carrier_EIRP_density_dBm_Hz=np.where(has_link, carrier_dBm_Hz, np.nan),
        interference_EIRP_density_dBm_Hz=np.where(has_link, interference_dBm_Hz, np.nan),
    )


def link_budget_of_matlab(
    implementation: SimpleNamespace,
    link: LinkConfig,
    signals: BeamSignals,
    slant_range_m: np.ndarray,
    elevation_deg: np.ndarray,
    atmospheric_loss_dB: np.ndarray,
    sky_temperature_K: np.ndarray,
) -> LinkBudget:
    """Return what link_calc_matrix.m does, except for its PFD (docs/deviations.md).

    The noise is proportional to Boltzmann's constant times the sum of sky and receiver temperature. So a sky
    that is a little colder gives the noise of the rounded constant.
    """
    receiver_temperature_K = (10 ** (link.noise_figure_dB / 10) - 1) * NOISE_REFERENCE_TEMPERATURE_K
    noise_temperature_K = (sky_temperature_K + receiver_temperature_K) * ROUNDED_BOLTZMANN_J_K / BOLTZMANN_J_K
    budget = implementation.link_budget(
        link,
        signals,
        slant_range_m,
        elevation_deg,
        atmospheric_loss_dB,
        noise_temperature_K - receiver_temperature_K,
    )
    if link.interference == "none":
        # The port's SIR is infinite. MATLAB has none, and its interference is zero also without a link.
        assert np.all(np.isposinf(budget.SIR_dB) | np.isnan(slant_range_m))
        budget = replace(
            budget,
            SIR_dB=np.full_like(budget.SIR_dB, np.nan),
            interference_density_dBm_Hz=np.full_like(budget.SIR_dB, -np.inf),
        )
    return budget


def with_whole_band_per_beam(link: LinkConfig) -> LinkConfig:
    """Return the link with so much band that one channel of it is as wide as MATLAB's whole band."""
    return replace(link, bandwidth_Hz=link.bandwidth_Hz * link.beams.frequency_reuse_factor)


def simulate_as_matlab(config: SimulationConfig, setup: LinkSetup) -> SimulationResult:
    """Return what Constellation_simulator.m does, with positions in double precision."""
    geometry = simulate(replace(config, link=None), store_service=True)
    return replace(geometry, link=link_result_of_matlab(config, setup, geometry.service))


def link_result_of_matlab(config: SimulationConfig, setup: LinkSetup, service: ServiceHistory) -> LinkResult:
    """Return the downlink of a run with the fixed atmospheric loss."""
    assert not config.link.use_P618
    link = with_whole_band_per_beam(config.link)
    signals = beam_signals_of_matlab(
        KERNEL,
        BeamsOfMatlab(setup.beam_grid, nearest_co_channel_beams(setup.beam_grid)),
        link,
        config.constellation.orbit_height_m,
        service.elevation_deg,
        service.azimuth_deg,
    )
    loss_dB = np.full_like(service.slant_range_m, link.fixed_atmospheric_loss_dB)
    sky_temperature_K = np.full_like(service.slant_range_m, FIXED_LOSS_SKY_TEMPERATURE_K)
    budget = link_budget_of_matlab(
        KERNEL, link, signals, service.slant_range_m, service.elevation_deg, loss_dB, sky_temperature_K
    )
    return LinkResult(
        setup=setup,
        setup_is_from_config=False,
        atmospheric_loss_dB=loss_dB,
        sky_temperature_K=sky_temperature_K,
        signals=signals,
        budget=budget,
        throughput=kernels.throughput(link, budget.SINR_dB, service.serving_satellite, signals.serving_beam),
    )
