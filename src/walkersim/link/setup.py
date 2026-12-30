"""The part of the link budget that is computed once per simulation, before any satellite moves."""

from dataclasses import dataclass, replace

import numpy as np

from walkersim.config import LinkConfig
from walkersim.constants import ONEWEB_ORBIT_HEIGHT_m
from walkersim.link.beams import BeamGrid, hexagonal_beams, oneweb_beams
from walkersim.link.pfd import max_tx_power_dBm
from walkersim.link.tx_gain import height_adjusted_tx_gain_dBi


@dataclass(frozen=True, eq=False)
class LinkSetup:
    """Transmit side of the downlink. The link budget itself takes its powers from `beam_grid`."""

    tx_gain_dBi: float
    """Gain of the array along its normal, before steering loss."""
    max_tx_power_dBm: float
    """Power, over the whole bandwidth, that gives a beam at the minimum elevation the target PFD."""
    max_EIRP_dBm: float
    """That power plus `tx_gain_dBi`, over the whole bandwidth, without the steering loss."""
    max_EIRP_density_dBm_Hz: float
    """`max_EIRP_dBm` spread over the bandwidth."""
    beam_grid: BeamGrid


def link_setup(link: LinkConfig, orbit_height_m: float, min_elevation_deg: float) -> LinkSetup:
    """Return gain, power and beams of the satellites of one simulation (default_config.m)."""
    if link.beams.layout == "oneweb":
        return _oneweb_setup(link, orbit_height_m)

    tx_gain_dBi = link.tx_gain_dBi
    if tx_gain_dBi is None:
        tx_gain_dBi = float(height_adjusted_tx_gain_dBi(orbit_height_m, min_elevation_deg, link.frequency_Hz))
    max_power_dBm = float(
        max_tx_power_dBm(
            link.target_PFD_dBW_m2_MHz, tx_gain_dBi, link.bandwidth_Hz, orbit_height_m, min_elevation_deg
        )
    )
    max_EIRP_dBm = max_power_dBm + tx_gain_dBi
    return LinkSetup(
        tx_gain_dBi=tx_gain_dBi,
        max_tx_power_dBm=max_power_dBm,
        max_EIRP_dBm=max_EIRP_dBm,
        max_EIRP_density_dBm_Hz=max_EIRP_dBm - _bandwidth_dB_Hz(link),
        beam_grid=hexagonal_beams(
            tx_gain_dBi,
            orbit_height_m,
            min_elevation_deg,
            link.target_PFD_dBW_m2_MHz,
            link.beams.frequency_reuse_factor,
        ),
    )


def all_beams_at_max_EIRP(setup: LinkSetup) -> LinkSetup:
    """Return the set-up with every beam at the power the edge beam needs; exceeds the PFD target elsewhere.

    Every beam centre gets the full `max_EIRP_density_dBm_Hz`. That density includes the extra power for the
    steering loss at the edge of the footprint, although the EIRP of a beam centre counts after that loss. So
    even the edge beams are above the PFD target by about their steering loss, and the beam straight below by
    the most. The report's throughput figures were made this way (docs/findings.md, point 7).
    """
    EIRP_density_dBm_Hz = np.full(setup.beam_grid.num_beams, setup.max_EIRP_density_dBm_Hz)
    return replace(setup, beam_grid=replace(setup.beam_grid, EIRP_density_dBm_Hz=EIRP_density_dBm_Hz))


def _oneweb_setup(link: LinkConfig, orbit_height_m: float) -> LinkSetup:
    """Return the set-up of a OneWeb satellite, whose gain and PFD are its own, not those in `link`.

    Its elements are tilted towards each beam, so there is no steering loss to make up for, and the strongest
    beam centre has the maximum EIRP.
    """
    if orbit_height_m != ONEWEB_ORBIT_HEIGHT_m:
        raise ValueError(f"oneweb beams need orbit_height_m = {ONEWEB_ORBIT_HEIGHT_m}, got {orbit_height_m}")
    if link.beams.frequency_reuse_factor != 1:
        raise ValueError("oneweb beams all share one channel: frequency_reuse_factor must be 1")

    beam_grid = oneweb_beams()
    max_EIRP_density_dBm_Hz = float(np.max(beam_grid.EIRP_density_dBm_Hz))
    max_EIRP_dBm = max_EIRP_density_dBm_Hz + _bandwidth_dB_Hz(link)
    return LinkSetup(
        tx_gain_dBi=beam_grid.max_gain_dBi,
        max_tx_power_dBm=max_EIRP_dBm - beam_grid.max_gain_dBi,
        max_EIRP_dBm=max_EIRP_dBm,
        max_EIRP_density_dBm_Hz=max_EIRP_density_dBm_Hz,
        beam_grid=beam_grid,
    )


def _bandwidth_dB_Hz(link: LinkConfig) -> float:
    """Return the bandwidth in dB relative to 1 Hz: a power over the band minus this is a power per Hz."""
    return float(10 * np.log10(link.bandwidth_Hz))
