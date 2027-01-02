"""What the beams of one satellite radiate in a direction: the readable twin of physics/beam_gain.cpp and
machinery/beam_pattern.cpp.

The model is a flat array with elements half a wavelength apart: an array factor times the pattern of one
element. The report describes it under "Steering loss" and "Interference and Frequency Reuse".
"""

import numpy as np

from walkersim.link.beams import BeamGrid


def nearest_beam(beam_grid: BeamGrid, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Return for each direction `[...]` the nearest beam centre; of equally near ones, the first."""
    u, v = np.asarray(u), np.asarray(v)
    distance_squared = (u[..., None] - beam_grid.u_center) ** 2 + (v[..., None] - beam_grid.v_center) ** 2
    return np.argmin(distance_squared, axis=-1)


def EIRP_density_mW_Hz(beam_grid: BeamGrid, beam: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Return the EIRP density of `beam` towards (u, v)."""
    EIRP_at_center_mW_Hz = 10 ** (beam_grid.EIRP_density_dBm_Hz[beam] / 10)
    return EIRP_at_center_mW_Hz * relative_gain(beam_grid, beam, u, v)


def co_channel_EIRP_density_mW_Hz(beam_grid: BeamGrid, beam: int, u: float, v: float) -> float:
    """Return the sum of all beams on the channel of `beam`, that beam included, towards one direction."""
    beams = beams_on_channel_of(beam_grid, beam)
    return float(np.sum(EIRP_density_mW_Hz(beam_grid, beams, u, v)))


def beams_on_channel_of(beam_grid: BeamGrid, beam: int) -> np.ndarray:
    """Return the beams that use the channel of `beam`, that beam included."""
    return np.flatnonzero(beam_grid.channel == beam_grid.channel[beam])


def relative_gain(beam_grid: BeamGrid, beam: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Return the power gain of `beam` towards (u, v), relative to the gain at its own centre.

    It is the array factor squared times the element pattern. Elements that face straight down have lost gain
    at the beam's centre already, so their pattern is divided by its value there.
    """
    u_center, v_center = beam_grid.u_center[beam], beam_grid.v_center[beam]
    du, dv = u - u_center, v - v_center
    field = array_factor(beam_grid.num_elements_u, du) * array_factor(beam_grid.num_elements_v, dv)

    exponent = beam_grid.steering_loss_cos_exponent
    if beam_grid.elements_face_beam:
        return field**2 * element_gain(du, dv, exponent)
    return field**2 * element_gain(u, v, exponent) / element_gain(u_center, v_center, exponent)


def array_factor(num_elements: int, offset: np.ndarray) -> np.ndarray:
    """Return the field strength of a uniform row of N elements relative to its beam's centre.

    AF = sin(N pi/2 du) / (N sin(pi/2 du)), for elements half a wavelength apart and a direction cosine `du`
    away from the centre. A rectangular array has the product of the factors of its two axes. At the centre
    itself, where the formula is 0 / 0, a tiny offset stands in for 0 and gives 1.
    """
    x = np.pi / 2 * np.where(offset == 0, 1e-16, offset)
    return np.sin(num_elements * x) / (num_elements * np.sin(x))


def element_gain(u_offset: np.ndarray, v_offset: np.ndarray, cos_exponent: float) -> np.ndarray:
    """Return the power gain of one element relative to its normal: cos(angle)^n.

    The offset in (u, v) from the normal is the sine of the angle.
    """
    cosine = np.sqrt(np.maximum(1 - u_offset**2 - v_offset**2, 0))
    return cosine**cos_exponent
