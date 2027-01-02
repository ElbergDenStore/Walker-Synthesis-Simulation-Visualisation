"""Turn the link configuration stored with MATLAB's results into the port's types."""

from types import SimpleNamespace

import numpy as np

from tests.reference.beam_grid_comparison import neighbours_from_matlab
from tests.reference.matlab_link import BeamsOfMatlab
from walkersim.config import BeamConfig, LinkConfig
from walkersim.link.beams import BeamGrid


def beams_from_matlab(stored: SimpleNamespace) -> BeamsOfMatlab:
    """Return the stored beams themselves, not beams calculated again.

    MATLAB does not store the channels, only the neighbours that follow from them.
    """
    grid = BeamGrid(
        u_center=stored.u_center,
        v_center=stored.v_center,
        EIRP_density_dBm_Hz=stored.BeamCenter_EIRP_dBmHz,
        channel=np.zeros(len(stored.u_center), dtype=int),
        num_elements_u=int(stored.Nu),
        num_elements_v=int(stored.Nv),
        elements_face_beam=stored.OneWeb,
        element_gain_dBi=stored.Element_gain,
        steering_loss_cos_exponent=stored.Cos_exponent,
    )
    return BeamsOfMatlab(grid, neighbours_from_matlab(stored.neighbor_idx))


def link_config_from_matlab(
    Cfg: SimpleNamespace,
    link_cfg: SimpleNamespace,
    interference: str = "serving_satellite",
    resource_utilisation: float | None = None,
    share_bandwidth: bool = True,
    use_modified_shannon: bool = True,
) -> LinkConfig:
    """Return the settings that the link kernels read.

    PFD and reuse factor are already in the beam grid. The PFD here is not read, and the reuse factor of 1
    gives every beam the whole band, as MATLAB does.
    """
    return LinkConfig(
        frequency_Hz=link_cfg.f,
        bandwidth_Hz=link_cfg.B,
        target_PFD_dBW_m2_MHz=-115,
        rx_gain_dBi=link_cfg.G_rx,
        noise_figure_dB=link_cfg.NF,
        rx_antenna="flat_array" if "array" in link_cfg.Rx_type else "dish",
        resource_utilisation=Cfg.RU if resource_utilisation is None else resource_utilisation,
        share_bandwidth=share_bandwidth,
        use_modified_shannon=use_modified_shannon,
        use_P618=Cfg.Use_P618,
        fixed_atmospheric_loss_dB=Cfg.Simple_Atmospheric_Loss_dB,
        beams=BeamConfig(layout="hexagonal", frequency_reuse_factor=1),
        interference=interference,
    )


def index_from_matlab(index: np.ndarray) -> np.ndarray:
    """Convert beam or satellite numbers from 1, with NaN or 0 for none, to numbers from 0 with -1."""
    return np.where(np.isnan(index), 0, index).astype(np.int32) - 1
