"""Transmit power and EIRP that produce a given power flux density (PFD) on the ground."""

import numpy as np
from numpy.typing import ArrayLike

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.satellite_view import nadir_angle_deg, slant_range_m, spreading_loss_dB_m2
from walkersim.link.tx_gain import steering_loss_dB

DBM_PER_DBW = 30.0
DB_HZ_PER_MHZ = 60.0


def max_tx_power_dBm(
    target_PFD_dBW_m2_MHz: ArrayLike,
    tx_gain_dBi: ArrayLike,
    beam_bandwidth_Hz: ArrayLike,
    orbit_height_m: ArrayLike,
    min_elevation_deg: ArrayLike,
    earth_radius_m: float = EARTH_RADIUS_EQUATOR_m,
) -> np.ndarray:
    """Return the transmit power of a beam that meets the PFD at the edge of the footprint.

    There, at the minimum elevation, the beam needs the most power: the slant range d is the longest and the
    array is steered the furthest from its normal, which points straight down.
    P = PFD - G + steering loss + 10 log10(4 pi d^2) + 10 log10(B / 1 MHz), with G the gain along the normal
    and B the band of one beam: the PFD limit is per MHz, so a beam with less band needs less power.
    """
    distance_m = slant_range_m(orbit_height_m, min_elevation_deg, earth_radius_m)
    steering_angle_deg = nadir_angle_deg(orbit_height_m, min_elevation_deg, earth_radius_m)
    EIRP_density_dBW_MHz = np.asarray(target_PFD_dBW_m2_MHz) + spreading_loss_dB_m2(distance_m)
    EIRP_dBm = EIRP_density_dBW_MHz + DBM_PER_DBW + 10 * np.log10(np.asarray(beam_bandwidth_Hz) / 1e6)
    return EIRP_dBm + steering_loss_dB(steering_angle_deg) - np.asarray(tx_gain_dBi)


def EIRP_density_for_PFD_dBm_Hz(target_PFD_dBW_m2_MHz: ArrayLike, distance_m: ArrayLike) -> np.ndarray:
    """Return the EIRP density towards a point at this distance that produces the PFD there.

    EIRP density = PFD + 10 log10(4 pi d^2), converted from dBW/MHz to dBm/Hz.
    """
    EIRP_density_dBW_MHz = np.asarray(target_PFD_dBW_m2_MHz) + spreading_loss_dB_m2(distance_m)
    return EIRP_density_dBW_MHz + DBM_PER_DBW - DB_HZ_PER_MHZ
