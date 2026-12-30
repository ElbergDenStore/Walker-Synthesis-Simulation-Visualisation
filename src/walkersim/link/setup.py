"""The part of the link budget that is computed once per simulation, before any satellite moves."""

import math
from dataclasses import dataclass

import numpy as np

from walkersim.config import LinkConfig
from walkersim.constants import ONEWEB_ORBIT_HEIGHT_m
from walkersim.link.beams import BeamGrid, hexagonal_beams, oneweb_beams
from walkersim.link.tx_gain import height_adjusted_tx_gain_dBi


@dataclass(frozen=True, eq=False)
class LinkSetup:
    """Transmit side of the downlink. The link budget takes its powers from `beam_grid`; the other values say
    what they mean for the satellite."""

    tx_gain_dBi: float
    """Gain of the array along its normal, before steering loss."""
    max_tx_power_dBm: float
    """Transmit power of the beam that needs the most, over the band of one beam. That is a beam at the edge
    of the footprint: the ground is furthest away there and the steering loss is the largest."""
    max_EIRP_dBm: float
    """EIRP of the strongest beam, over the band of one beam. It is less than the maximum power plus the gain
    along the normal, by the steering loss towards that beam."""
    max_EIRP_density_dBm_Hz: float
    """`max_EIRP_dBm` per Hz of the beam's band."""
    beam_grid: BeamGrid


def link_setup(link: LinkConfig, orbit_height_m: float, min_elevation_deg: float) -> LinkSetup:
    """Return gain, power and beams of the satellites of one simulation."""
    if link.beams.layout == "oneweb":
        beam_grid = _checked_oneweb_beams(link, orbit_height_m)
    else:
        tx_gain_dBi = link.tx_gain_dBi
        if tx_gain_dBi is None:
            tx_gain_dBi = float(
                height_adjusted_tx_gain_dBi(orbit_height_m, min_elevation_deg, link.frequency_Hz)
            )
        beam_grid = hexagonal_beams(
            tx_gain_dBi,
            orbit_height_m,
            min_elevation_deg,
            link.target_PFD_dBW_m2_MHz,
            link.beams.frequency_reuse_factor,
        )

    beam_bandwidth_dB_Hz = 10 * math.log10(link.beam_bandwidth_Hz)
    tx_power_density_dBm_Hz = (
        beam_grid.EIRP_density_dBm_Hz + beam_grid.steering_loss_dB - beam_grid.max_gain_dBi
    )
    max_EIRP_density_dBm_Hz = float(np.max(beam_grid.EIRP_density_dBm_Hz))
    return LinkSetup(
        tx_gain_dBi=beam_grid.max_gain_dBi,
        max_tx_power_dBm=float(np.max(tx_power_density_dBm_Hz)) + beam_bandwidth_dB_Hz,
        max_EIRP_dBm=max_EIRP_density_dBm_Hz + beam_bandwidth_dB_Hz,
        max_EIRP_density_dBm_Hz=max_EIRP_density_dBm_Hz,
        beam_grid=beam_grid,
    )


def _checked_oneweb_beams(link: LinkConfig, orbit_height_m: float) -> BeamGrid:
    """Return the beams of a OneWeb satellite, whose gain and PFD are its own, not those in `link`."""
    if orbit_height_m != ONEWEB_ORBIT_HEIGHT_m:
        raise ValueError(f"oneweb beams need orbit_height_m = {ONEWEB_ORBIT_HEIGHT_m}, got {orbit_height_m}")
    if link.beams.frequency_reuse_factor != 1:
        raise ValueError("oneweb beams all share one channel: frequency_reuse_factor must be 1")
    return oneweb_beams()
