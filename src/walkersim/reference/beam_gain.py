"""Serving beam, carrier and interference of each user: the readable twin of physics/beam_gain.cpp.

Source: beam_gain_and_interference.m. The report describes the model under "Steering loss" (array factor and
element pattern) and "Interference and Frequency Reuse". Arrays are `[ue, time]`.
"""

import numpy as np

from walkersim.config import LinkConfig
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.link.beams import NO_NEIGHBOUR, BeamGrid
from walkersim.link.result_types import BeamSignals

NO_BEAM = -1
"""Serving beam of a user without a link."""

SMALLEST = np.finfo(float).eps
"""Lower limit of an element's cosine and, in mW/Hz, of the interference (MATLAB's `eps`)."""


def beam_signals(
    beam_grid: BeamGrid,
    link: LinkConfig,
    orbit_height_m: float,
    elevation_deg: np.ndarray,
    azimuth_deg: np.ndarray,
) -> BeamSignals:
    """Return each user's serving beam and what it and its co-channel neighbours radiate towards the user.

    The serving beam is the one with the nearest centre. The interfering beams transmit in the share
    `link.resource_utilisation` of time and band, so the sum of their powers is multiplied by it.
    """
    # The arrays below hold only the users and times with a link, in one row: `[link]`.
    has_link = ~np.isnan(elevation_deg) & ~np.isnan(azimuth_deg)
    u, v = direction_to_user(elevation_deg[has_link], azimuth_deg[has_link], orbit_height_m)
    serving = nearest_beam(beam_grid, u, v)
    carrier_dBm_Hz = beam_grid.EIRP_density_dBm_Hz[serving] + relative_gain_dB(beam_grid, serving, u, v)

    # An unused place in the list of neighbours, -1, picks the last beam here; its power is then set to 0.
    neighbours = beam_grid.co_channel_neighbours[serving]  # [link, neighbour]
    neighbour_dBm_Hz = beam_grid.EIRP_density_dBm_Hz[neighbours] + relative_gain_dB(
        beam_grid, neighbours, u[:, None], v[:, None]
    )
    neighbour_mW_Hz = np.where(neighbours == NO_NEIGHBOUR, 0, 10 ** (neighbour_dBm_Hz / 10))
    interference_mW_Hz = link.resource_utilisation * neighbour_mW_Hz.sum(axis=1)
    interference_dBm_Hz = 10 * np.log10(np.maximum(interference_mW_Hz, SMALLEST))

    signals = BeamSignals(
        serving_beam=np.full(has_link.shape, NO_BEAM, dtype=np.int32),
        carrier_EIRP_density_dBm_Hz=np.full(has_link.shape, np.nan),
        interference_EIRP_density_dBm_Hz=np.full(has_link.shape, np.nan),
    )
    signals.serving_beam[has_link] = serving
    signals.carrier_EIRP_density_dBm_Hz[has_link] = carrier_dBm_Hz
    signals.interference_EIRP_density_dBm_Hz[has_link] = (
        -np.inf if link.ignore_interference else interference_dBm_Hz
    )
    return signals


def direction_to_user(
    elevation_deg: np.ndarray, azimuth_deg: np.ndarray, orbit_height_m: float
) -> tuple[np.ndarray, np.ndarray]:
    """Return the direction cosines (u, v) in which the satellite sees the user.

    The distance from (0, 0) is the sine of the nadir angle, Re / (Re + h) cos(elevation) by the law of
    sines. Seen from the satellite the user lies opposite to where the user sees the satellite, at azimuth +
    180 degrees. That azimuth is the user's, so u points north and v east at the user. The satellite's
    beams are therefore turned differently for users at different longitudes, as in MATLAB: near a pole,
    users far apart can get the same beam.
    """
    earth_radius_m = EARTH_RADIUS_EQUATOR_m
    sin_nadir_angle = earth_radius_m / (earth_radius_m + orbit_height_m) * np.cos(np.radians(elevation_deg))
    azimuth_from_satellite = np.radians(azimuth_deg + 180)
    return sin_nadir_angle * np.cos(azimuth_from_satellite), sin_nadir_angle * np.sin(azimuth_from_satellite)


def nearest_beam(beam_grid: BeamGrid, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Return for each direction `[link]` the nearest beam centre; of equally near ones, the first."""
    distance_squared = (u[:, None] - beam_grid.u_center) ** 2 + (v[:, None] - beam_grid.v_center) ** 2
    return np.argmin(distance_squared, axis=1)


def relative_gain_dB(beam_grid: BeamGrid, beam: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Return the gain of `beam` towards (u, v), relative to the gain at its own centre.

    It is 20 log10|AF| plus the element pattern 10 n log10(cos(angle from the element's normal)). Elements
    that face straight down have lost gain at the beam's centre already, so that loss is subtracted.
    """
    u_center, v_center = beam_grid.u_center[beam], beam_grid.v_center[beam]
    du, dv = u - u_center, v - v_center
    field = array_factor(beam_grid.num_elements_u, du) * array_factor(beam_grid.num_elements_v, dv)
    array_dB = 20 * np.log10(np.abs(field))

    exponent = beam_grid.steering_loss_cos_exponent
    if beam_grid.elements_face_beam:
        return array_dB + element_pattern_dB(du, dv, exponent)
    return array_dB + element_pattern_dB(u, v, exponent) - element_pattern_dB(u_center, v_center, exponent)


def array_factor(num_elements: int, offset: np.ndarray) -> np.ndarray:
    """Return the field strength of a uniform row of N elements relative to its beam's centre.

    AF = sin(N pi/2 du) / (N sin(pi/2 du)), for elements half a wavelength apart and a direction cosine `du`
    away from the centre. A rectangular array has the product of the factors of its two axes. At the centre
    itself, where the formula is 0 / 0, a tiny offset stands in for 0 and gives 1.
    """
    x = np.pi / 2 * np.where(offset == 0, SMALLEST, offset)
    return np.sin(num_elements * x) / (num_elements * np.sin(x))


def element_pattern_dB(u_offset: np.ndarray, v_offset: np.ndarray, cos_exponent: float) -> np.ndarray:
    """Return the gain of one element relative to its normal: 10 n log10(cos(angle)).

    The offset in (u, v) from the normal is the sine of the angle.
    """
    sine_squared = np.minimum(u_offset**2 + v_offset**2, 1)
    cosine = np.maximum(np.sqrt(1 - sine_squared), SMALLEST)
    return 10 * cos_exponent * np.log10(cosine)
