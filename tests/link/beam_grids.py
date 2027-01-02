"""Beam grids for the tests of the link kernels."""

from collections.abc import Sequence

import numpy as np

from walkersim.link.beams import BeamGrid, hexagonal_beams, oneweb_beams

ORBIT_HEIGHT_m = 1_000_000.0

GRIDS = {
    "61 beams": lambda: hexagonal_beams(23, ORBIT_HEIGHT_m, 20, -125, 3),
    "many beams": lambda: hexagonal_beams(35, ORBIT_HEIGHT_m, 20, -125, 1),
    "seven channels": lambda: hexagonal_beams(23, ORBIT_HEIGHT_m, 20, -125, 7),
    "oneweb": oneweb_beams,
}


def grid_of(
    u_center: Sequence[float],
    v_center: Sequence[float],
    *,
    channel: Sequence[int] | None = None,
    num_elements: int = 8,
) -> BeamGrid:
    """Return beams of 0 dBm/Hz whose elements face them, all on one channel unless given."""
    return BeamGrid(
        u_center=np.array(u_center, dtype=float),
        v_center=np.array(v_center, dtype=float),
        EIRP_density_dBm_Hz=np.zeros(len(u_center)),
        channel=np.zeros(len(u_center), dtype=int) if channel is None else np.array(channel),
        num_elements_u=num_elements,
        num_elements_v=num_elements,
        elements_face_beam=True,
    )
