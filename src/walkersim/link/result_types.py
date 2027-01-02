"""What the link kernels return. Every array is `[ue, time]`; a cell without a satellite has no link."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, eq=False)
class BeamSignals:
    """What the beams send to each user, as EIRP density of the serving satellite before any loss on the
    way."""

    serving_beam: np.ndarray
    """Beam number from 0, as int32; `NO_BEAM` (-1) without a link."""
    carrier_EIRP_density_dBm_Hz: np.ndarray
    """From the serving beam; NaN without a link."""
    interference_EIRP_density_dBm_Hz: np.ndarray
    """Sum of all interfering beams. Those of other satellites count with the EIRP density that the serving
    satellite would need to arrive as strong, so the distance and the user's antenna are taken into account.
    NaN without a link, minus infinity without interference."""


@dataclass(frozen=True, eq=False)
class LinkBudget:
    """The link budget, per Hz of bandwidth. NaN without a link, except where noted.

    Without interference, the interference density is minus infinity, the SIR infinity, and the SINR equals
    the SNR.
    """

    path_loss_dB: np.ndarray
    """Free-space path loss."""
    rx_steering_loss_dB: np.ndarray
    """Loss of a `flat_array` towards satellites away from the zenith; 0 everywhere for a `dish`."""
    total_loss_dB: np.ndarray
    """Path loss, atmospheric loss and receive steering loss."""
    PFD_dBW_m2_MHz: np.ndarray
    """Power flux density of the serving beam on the ground, without atmospheric loss."""
    carrier_density_dBm_Hz: np.ndarray
    """Received from the serving beam, behind the antenna."""
    interference_density_dBm_Hz: np.ndarray
    """Received from all interfering beams, behind the antenna. Atmospheric loss as for the serving beam."""
    noise_density_dBm_Hz: np.ndarray
    """Thermal noise of sky and receiver. A number even without a link, if the sky temperature is one."""
    SNR_dB: np.ndarray
    SIR_dB: np.ndarray
    SINR_dB: np.ndarray


@dataclass(frozen=True, eq=False)
class Throughput:
    """Throughput and how many users share the beam."""

    throughput_bit_s: np.ndarray
    """0, not NaN, without a link."""
    users_in_beam: np.ndarray
    """Users that the same beam of the same satellite serves at the same time, this one included; 0 without a
    link. Counted whether or not they share the bandwidth."""
