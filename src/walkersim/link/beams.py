"""The spot beams of one satellite: their directions, powers and channels.

A direction is a point (u, v) in the satellite's direction-cosine plane: u along the flight, v across it, and
straight down is (0, 0). The distance from there is the sine of the nadir angle. The beams are fixed to the
satellite and move over the ground with it.

Beams are numbered from 0.
"""

import math
from dataclasses import dataclass

import numpy as np

from walkersim.constants import (
    ONEWEB_NUM_BEAMS,
    ONEWEB_NUM_ELEMENTS_U,
    ONEWEB_NUM_ELEMENTS_V,
    STEERING_LOSS_COS_EXPONENT,
    ARRAY_ELEMENT_GAIN_dBi,
    ONEWEB_ORBIT_HEIGHT_m,
    ONEWEB_PFD_dBW_m2_4kHz,
    SINC_HALF_POWER_ARGUMENT_rad,
)
from walkersim.geometry.frequency_reuse import reuse_channels
from walkersim.geometry.satellite_view import nadir_angle_deg, slant_range_in_direction_m
from walkersim.link.pfd import EIRP_density_for_PFD_dBm_Hz
from walkersim.numerics import round_half_up

NO_BEAM = -1
"""Marks a user without a serving beam. The same in C++."""


@dataclass(frozen=True, eq=False)
class BeamGrid:
    """The beams of one satellite and the phased array that forms them."""

    u_center: np.ndarray
    """Beam centres, `[beam]`: direction cosine along the flight."""
    v_center: np.ndarray
    """Beam centres, `[beam]`: direction cosine across it."""
    EIRP_density_dBm_Hz: np.ndarray
    """EIRP density at each beam centre, `[beam]`: what is radiated, after the steering loss."""
    channel: np.ndarray
    """Part of the band that each beam uses, `[beam]`, from 0 to the reuse factor - 1. Beams on the same
    channel disturb each other."""

    num_elements_u: int
    """Elements of the array along u, half a wavelength apart."""
    num_elements_v: int
    """Elements of the array along v, half a wavelength apart."""
    elements_face_beam: bool
    """True: the elements are tilted towards the beam centre, so their loss depends on the angle from it.
    False: they face straight down, and the loss depends on the angle from there."""
    element_gain_dBi: float = ARRAY_ELEMENT_GAIN_dBi
    steering_loss_cos_exponent: float = STEERING_LOSS_COS_EXPONENT
    """An element's gain falls as the cosine of the angle from its normal to this power."""

    @property
    def num_beams(self) -> int:
        """Number of beams."""
        return len(self.u_center)

    @property
    def max_gain_dBi(self) -> float:
        """Gain of the array along its normal. Differs slightly from the requested gain, because the number
        of elements is a whole number."""
        return self.element_gain_dBi + 10 * math.log10(self.num_elements_u * self.num_elements_v)

    @property
    def steering_loss_dB(self) -> np.ndarray:
        """Gain that the array loses towards each beam centre, `[beam]`."""
        if self.elements_face_beam:
            return np.zeros(self.num_beams)
        cos_nadir_squared = 1 - self.u_center**2 - self.v_center**2
        return -10 * self.steering_loss_cos_exponent / 2 * np.log10(cos_nadir_squared)


def half_power_radius(num_elements: int) -> float:
    """Return the distance in u or v from a beam's centre to where its power has halved.

    The pattern of N elements half a wavelength apart is close to sin(x) / x with x = N pi/2 u, and
    (sin(x) / x)^2 is one half at x = 1.391.
    """
    return SINC_HALF_POWER_ARGUMENT_rad / (num_elements * (math.pi / 2))


def hexagonal_beams(
    tx_gain_dBi: float,
    orbit_height_m: float,
    min_elevation_deg: float,
    target_PFD_dBW_m2_MHz: float,
    frequency_reuse_factor: int,
) -> BeamGrid:
    """Tile the footprint of a satellite with a hexagonal pattern of beams.

    The flat square array faces straight down and has as many elements as `tx_gain_dBi` needs. Each hexagon
    reaches as far as the half-power radius of the beam in it.

    Every beam centre gets the target PFD on the ground. A beam that is centred beyond the footprint, and
    serves only users at its edge, gets no more EIRP than the edge itself needs.
    """
    num_elements_per_side = num_elements_per_side_for(tx_gain_dBi)
    beam_radius = half_power_radius(num_elements_per_side)
    column, row = _lattice_over_footprint(beam_radius, orbit_height_m, min_elevation_deg)
    u_center, v_center = lattice_to_uv(column, row, beam_radius)

    sin_nadir = np.minimum(
        np.hypot(u_center, v_center), footprint_radius_uv(orbit_height_m, min_elevation_deg)
    )
    distance_m = slant_range_in_direction_m(orbit_height_m, sin_nadir)
    return BeamGrid(
        u_center=u_center,
        v_center=v_center,
        EIRP_density_dBm_Hz=EIRP_density_for_PFD_dBm_Hz(target_PFD_dBW_m2_MHz, distance_m),
        channel=reuse_channels(column, row, frequency_reuse_factor),
        num_elements_u=num_elements_per_side,
        num_elements_v=num_elements_per_side,
        elements_face_beam=False,
    )


def num_hexagonal_beams(tx_gain_dBi: float, orbit_height_m: float, min_elevation_deg: float) -> int:
    """Return how many beams `hexagonal_beams` makes."""
    beam_radius = half_power_radius(num_elements_per_side_for(tx_gain_dBi))
    column, _ = _lattice_over_footprint(beam_radius, orbit_height_m, min_elevation_deg)
    return len(column)


def oneweb_beams() -> BeamGrid:
    """Return the 16 fan beams of a OneWeb satellite at 1200 km, after its FCC filing.

    The beams are wide in u and narrow in v, and stand in a row along v so that their half-power points touch.
    All use the same channel.
    """
    steps_from_middle = np.arange(ONEWEB_NUM_BEAMS) - (ONEWEB_NUM_BEAMS - 1) / 2
    v_center = steps_from_middle * 2 * half_power_radius(ONEWEB_NUM_ELEMENTS_V)
    distance_m = slant_range_in_direction_m(ONEWEB_ORBIT_HEIGHT_m, np.abs(v_center))
    PFD_dBW_m2_MHz = ONEWEB_PFD_dBW_m2_4kHz + 10 * math.log10(1e6 / 4e3)
    return BeamGrid(
        u_center=np.zeros(ONEWEB_NUM_BEAMS),
        v_center=v_center,
        EIRP_density_dBm_Hz=EIRP_density_for_PFD_dBm_Hz(PFD_dBW_m2_MHz, distance_m),
        channel=np.zeros(ONEWEB_NUM_BEAMS, dtype=int),
        num_elements_u=ONEWEB_NUM_ELEMENTS_U,
        num_elements_v=ONEWEB_NUM_ELEMENTS_V,
        elements_face_beam=True,
    )


def num_elements_per_side_for(tx_gain_dBi: float) -> int:
    """Return the side of the square array that comes nearest to this gain."""
    num_elements = 10 ** ((tx_gain_dBi - ARRAY_ELEMENT_GAIN_dBi) / 10)
    return max(round_half_up(math.sqrt(num_elements)), 1)


def footprint_radius_uv(orbit_height_m: float, min_elevation_deg: float) -> float:
    """Return the distance from (0, 0) at which users see the satellite at the minimum elevation."""
    return math.sin(math.radians(nadir_angle_deg(orbit_height_m, min_elevation_deg)))


def hexagonal_lattice(beam_radius: float, max_distance: float) -> tuple[np.ndarray, np.ndarray]:
    """Return column and row of every hexagon whose centre is within `max_distance` of the origin.

    The order, column by column and by rising row within each, is the numbering of the beams.
    """
    num_rings = math.ceil(max_distance / (1.5 * beam_radius))
    steps = np.arange(-num_rings, num_rings + 1)
    columns, rows = np.meshgrid(steps, steps, indexing="ij")
    column, row = columns.ravel(), rows.ravel()
    u, v = lattice_to_uv(column, row, beam_radius)
    is_inside = u**2 + v**2 <= max_distance**2
    return column[is_inside], row[is_inside]


def lattice_to_uv(column: np.ndarray, row: np.ndarray, beam_radius: float) -> tuple[np.ndarray, np.ndarray]:
    """Return the centres of hexagons with this outer radius. Each row is shifted by half a hexagon."""
    return math.sqrt(3) * beam_radius * (column + row / 2), 1.5 * beam_radius * row


def _lattice_over_footprint(
    beam_radius: float, orbit_height_m: float, min_elevation_deg: float
) -> tuple[np.ndarray, np.ndarray]:
    """Return column and row of the hexagons that cover the footprint of a satellite.

    A satellite has a beam wherever the half-power circle of that beam reaches into the footprint. So every
    user in the footprint is inside the half-power circle of some beam, and no beam is there that could not
    serve anyone inside its own. A beam whose centre misses the Earth is left out all the same. That happens
    at low minimum elevations, where the edge of the footprint is less than a beam radius from the horizon;
    users there get the next beam.
    """
    horizon = footprint_radius_uv(orbit_height_m, min_elevation_deg=0)
    reach = footprint_radius_uv(orbit_height_m, min_elevation_deg) + beam_radius
    return hexagonal_lattice(beam_radius, min(reach, horizon))
