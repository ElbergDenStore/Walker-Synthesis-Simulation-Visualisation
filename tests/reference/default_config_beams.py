"""The beams that default_config.m gave its runs, for comparing with the exported `default_*` runs."""

from walkersim.config import LinkConfig
from walkersim.link.beams import BeamGrid, hexagonal_beams
from walkersim.link.setup import LinkSetup


def default_config_beam_grid(
    setup: LinkSetup, link: LinkConfig, orbit_height_m: float, min_elevation_deg: float
) -> BeamGrid:
    """Return the grid as default_config.m builds it: with the EIRP density in place of the target PFD.

    Its beams are about 111 dB stronger than those of `setup.beam_grid` and otherwise the same. To simulate
    with them, use `dataclasses.replace(setup, beam_grid=...)`.
    """
    return hexagonal_beams(
        setup.tx_gain_dBi,
        orbit_height_m,
        min_elevation_deg,
        target_PFD_dBW_m2_MHz=setup.max_EIRP_density_dBm_Hz,
        frequency_reuse_factor=link.beams.frequency_reuse_factor,
    )
