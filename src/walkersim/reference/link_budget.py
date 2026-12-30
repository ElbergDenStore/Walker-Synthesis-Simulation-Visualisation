"""Losses, noise, SNR, SIR and SINR of the downlink: the readable twin of physics/link_budget.cpp.

Source: link_calc_matrix.m. The report describes the model under "Link budget", after 3GPP TR 38.821 but
without scintillation loss:

    SNR = EIRP + G/T - 10 log10(k) - path loss - atmospheric loss - 10 log10(B)

Here EIRP and noise are per Hz, so the bandwidth B drops out. Arrays are `[ue, time]`.
"""

import numpy as np

from walkersim.config import LinkConfig
from walkersim.constants import (
    BOLTZMANN_J_K,
    NOISE_REFERENCE_TEMPERATURE_K,
    STEERING_LOSS_COS_EXPONENT,
    SPEED_OF_LIGHT_m_s,
)
from walkersim.link.result_types import BeamSignals, LinkBudget


def link_budget(
    link: LinkConfig,
    signals: BeamSignals,
    slant_range_m: np.ndarray,
    elevation_deg: np.ndarray,
    atmospheric_loss_dB: np.ndarray,
    sky_temperature_K: np.ndarray,
) -> LinkBudget:
    """Return the link budget of each user and time.

    The interference comes from the same satellite as the carrier, so both have the same losses and the same
    receive gain, and the SIR does not depend on either.
    """
    path_loss_dB = free_space_path_loss_dB(slant_range_m, link.frequency_Hz)
    rx_steering_loss_dB = (
        zenith_array_steering_loss_dB(elevation_deg) if link.rx_steering_loss else np.zeros_like(path_loss_dB)
    )
    total_loss_dB = path_loss_dB + atmospheric_loss_dB + rx_steering_loss_dB

    carrier_dBm_Hz = signals.carrier_EIRP_density_dBm_Hz + link.rx_gain_dBi - total_loss_dB
    interference_dBm_Hz = signals.interference_EIRP_density_dBm_Hz + link.rx_gain_dBi - total_loss_dB
    noise_dBm_Hz = thermal_noise_density_dBm_Hz(sky_temperature_K, link.noise_figure_dB)

    SNR_dB = carrier_dBm_Hz - noise_dBm_Hz
    if link.ignore_interference:
        interference_dBm_Hz = np.full_like(carrier_dBm_Hz, -np.inf)
        SIR_dB = np.full_like(carrier_dBm_Hz, np.nan)
        SINR_dB = SNR_dB
    else:
        SIR_dB = carrier_dBm_Hz - interference_dBm_Hz
        SINR_dB = 10 * np.log10(
            _linear(carrier_dBm_Hz) / (_linear(interference_dBm_Hz) + _linear(noise_dBm_Hz))
        )

    return LinkBudget(
        path_loss_dB=path_loss_dB,
        rx_steering_loss_dB=rx_steering_loss_dB,
        total_loss_dB=total_loss_dB,
        PFD_dBW_m2_MHz=power_flux_density_dBW_m2_MHz(signals.carrier_EIRP_density_dBm_Hz, slant_range_m),
        carrier_density_dBm_Hz=carrier_dBm_Hz,
        interference_density_dBm_Hz=interference_dBm_Hz,
        noise_density_dBm_Hz=noise_dBm_Hz,
        SNR_dB=SNR_dB,
        SIR_dB=SIR_dB,
        SINR_dB=SINR_dB,
    )


def free_space_path_loss_dB(distance_m: np.ndarray, frequency_Hz: float) -> np.ndarray:
    """Return the free-space path loss, 20 log10(4 pi d / wavelength) (ITU-R P.525)."""
    wavelength_m = SPEED_OF_LIGHT_m_s / frequency_Hz
    return 20 * np.log10(4 * np.pi * distance_m / wavelength_m)


def zenith_array_steering_loss_dB(elevation_deg: np.ndarray) -> np.ndarray:
    """Return what a flat array facing the zenith loses towards a satellite at this elevation.

    The gain falls as cos(angle)^1.5, with the angle from the array's normal: 90 degrees - elevation.
    """
    angle_rad = np.radians(90 - elevation_deg)
    return -10 * STEERING_LOSS_COS_EXPONENT * np.log10(np.cos(angle_rad))


def thermal_noise_density_dBm_Hz(sky_temperature_K: np.ndarray, noise_figure_dB: float) -> np.ndarray:
    """Return the noise density k (T_sky + T_receiver), with T_receiver = (F - 1) 290 K.

    With the receive gain it forms the G/T of the report: G/T = G - 10 log10(T_sky + (F - 1) 290 K).
    """
    receiver_temperature_K = (_linear(noise_figure_dB) - 1) * NOISE_REFERENCE_TEMPERATURE_K
    noise_dBW_Hz = 10 * np.log10(sky_temperature_K + receiver_temperature_K) + 10 * np.log10(BOLTZMANN_J_K)
    return noise_dBW_Hz + 30


def power_flux_density_dBW_m2_MHz(EIRP_density_dBm_Hz: np.ndarray, distance_m: np.ndarray) -> np.ndarray:
    """Return the PFD on the ground, EIRP / (4 pi d^2), without atmospheric loss.

    The conversion from dBm/Hz to dBW/MHz subtracts 30 dB and adds 60 dB. MATLAB subtracts the 60 dB too, so
    its value is 120 dB lower (docs/deviations.md).
    """
    return EIRP_density_dBm_Hz - 30 + 60 - 10 * np.log10(4 * np.pi * distance_m**2)


def _linear(value_dB: np.ndarray | float) -> np.ndarray | float:
    """Convert decibels to a plain ratio."""
    return 10 ** (value_dB / 10)
