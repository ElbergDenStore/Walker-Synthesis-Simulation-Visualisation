"""The link budget over users and time, computed in C++: beams, then losses and noise, then throughput.

    service = simulate_service(propagator, latitude_deg, longitude_deg, times_s, min_elevation_deg)
    signals = beam_signals(
        propagator, beam_grid, link, latitude_deg, longitude_deg, times_s, service.serving_satellite
    )
    budget = link_budget(
        link, signals, service.slant_range_m, service.elevation_deg, atmospheric_loss_dB, sky_temperature_K
    )
    result = throughput(link, budget.SINR_dB, service.serving_satellite, signals.serving_beam)

Arrays are `[ue, time]`, and NaN means that the user has no satellite at that time. The formulas are written
out in `walkersim.reference.beam_signals`, `link_budget` and `throughput`.
"""

import numpy as np
from numpy.typing import ArrayLike

from walkersim import _core
from walkersim.config import LinkConfig
from walkersim.constants import (
    MODIFIED_SHANNON_BANDWIDTH_EFFICIENCY,
    MODIFIED_SHANNON_SINR_EFFICIENCY_dB,
)
from walkersim.link.beams import BeamGrid
from walkersim.link.result_types import BeamSignals, LinkBudget, Throughput
from walkersim.processors import threads_or_all_processors


def beam_signals(
    propagator: _core.Propagator,
    beam_grid: BeamGrid,
    link: LinkConfig,
    latitude_deg: np.ndarray,
    longitude_deg: np.ndarray,
    seconds_since_epoch: np.ndarray,
    serving_satellite: np.ndarray,
    num_threads: int | None = None,
) -> BeamSignals:
    """Return each user's serving beam, its signal, and the interference on its channel.

    Every satellite carries `beam_grid` in its own frame. `link.interference` says whose beams interfere. The
    propagator, the users and the times are those of the simulation that found `serving_satellite`.
    `num_threads` is the number of processors unless given, and does not change the result.
    """
    signals = _core.beam_signals(
        propagator,
        beam_pattern(beam_grid),
        latitude_deg,
        longitude_deg,
        seconds_since_epoch,
        serving_satellite,
        interference=_core.InterferenceSources[link.interference],
        resource_utilisation=link.resource_utilisation,
        rx_antenna=_core.RxAntenna[link.rx_antenna],
        rx_gain_dBi=link.rx_gain_dBi,
        num_threads=threads_or_all_processors(num_threads),
    )
    return BeamSignals(**signals)


def beam_pattern(beam_grid: BeamGrid) -> _core.BeamPattern:
    """Return the beams in the form the C++ core uses: what each radiates in any direction (u, v)."""
    return _core.BeamPattern(
        u_center=beam_grid.u_center,
        v_center=beam_grid.v_center,
        EIRP_density_dBm_Hz=beam_grid.EIRP_density_dBm_Hz,
        channel=beam_grid.channel,
        num_elements_u=beam_grid.num_elements_u,
        num_elements_v=beam_grid.num_elements_v,
        elements_face_beam=beam_grid.elements_face_beam,
        steering_loss_cos_exponent=beam_grid.steering_loss_cos_exponent,
    )


def link_budget(
    link: LinkConfig,
    signals: BeamSignals,
    slant_range_m: np.ndarray,
    elevation_deg: np.ndarray,
    atmospheric_loss_dB: ArrayLike,
    sky_temperature_K: ArrayLike,
) -> LinkBudget:
    """Return losses, noise, SNR, SIR and SINR of the downlink from the serving satellite.

    The atmospheric loss and the sky temperature are `[ue, time]`, or one number for all. Without a P.618
    table, use `link.fixed_atmospheric_loss_dB` and `FIXED_LOSS_SKY_TEMPERATURE_K`.
    """
    shape = np.shape(slant_range_m)
    budget = _core.link_budget(
        frequency_Hz=link.frequency_Hz,
        rx_antenna=_core.RxAntenna[link.rx_antenna],
        rx_gain_dBi=link.rx_gain_dBi,
        noise_figure_dB=link.noise_figure_dB,
        carrier_EIRP_density_dBm_Hz=signals.carrier_EIRP_density_dBm_Hz,
        interference_EIRP_density_dBm_Hz=signals.interference_EIRP_density_dBm_Hz,
        slant_range_m=slant_range_m,
        elevation_deg=elevation_deg,
        atmospheric_loss_dB=np.broadcast_to(atmospheric_loss_dB, shape),
        sky_temperature_K=np.broadcast_to(sky_temperature_K, shape),
    )
    return LinkBudget(**budget)


def throughput(
    link: LinkConfig, SINR_dB: np.ndarray, serving_satellite: np.ndarray, serving_beam: np.ndarray
) -> Throughput:
    """Return each user's throughput and the number of users in its beam.

    The users of a beam share its channel, `link.beam_bandwidth_Hz` wide. The arrays must hold all users of
    the simulation, or users in the same beam are missed. A cell without a satellite holds `NO_SATELLITE` and
    `NO_BEAM`, both -1.
    """
    users_in_beam = _core.users_in_beam(serving_satellite, serving_beam)
    modified = link.use_modified_shannon
    throughput_bit_s = _core.throughput(
        SINR_dB=SINR_dB,
        users_sharing=users_in_beam if link.share_bandwidth else np.ones_like(users_in_beam),
        beam_bandwidth_Hz=link.beam_bandwidth_Hz,
        bandwidth_efficiency=MODIFIED_SHANNON_BANDWIDTH_EFFICIENCY if modified else 1.0,
        SINR_efficiency_dB=MODIFIED_SHANNON_SINR_EFFICIENCY_dB if modified else 0.0,
    )
    return Throughput(throughput_bit_s=throughput_bit_s, users_in_beam=users_in_beam)
