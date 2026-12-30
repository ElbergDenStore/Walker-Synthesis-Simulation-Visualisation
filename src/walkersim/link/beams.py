"""The spot beams of one satellite: their directions, powers, channels and the beams that disturb them.

A direction is a point (u, v) in the satellite's direction-cosine plane. Straight down is (0, 0), and the
distance from it is the sine of the nadir angle. A user at elevation el and azimuth az (as the user sees the
satellite) lies at sin(nadir angle) times (cos(az + 180), sin(az + 180)).

Beams are numbered from 0; MATLAB numbers them from 1.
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
    EARTH_RADIUS_EQUATOR_m,
    ONEWEB_ORBIT_HEIGHT_m,
    ONEWEB_PFD_dBW_m2_4kHz,
    SINC_HALF_POWER_ARGUMENT_rad,
)
from walkersim.link.geometry import nadir_angle_deg, slant_range_in_direction_m
from walkersim.link.pfd import EIRP_density_for_PFD_dBm_Hz
from walkersim.matlab_numerics import round_half_up

NO_BEAM = -1
"""Marks a user without a serving beam, and an unused place in a list of neighbours. The same in C++."""
MAX_CO_CHANNEL_NEIGHBOURS = 15


@dataclass(frozen=True, eq=False)
class BeamGrid:
    """The beams of one satellite and the phased array that forms them."""

    u_center: np.ndarray
    """Beam centres, `[beam]`: first direction cosine."""
    v_center: np.ndarray
    """Beam centres, `[beam]`: second direction cosine."""
    EIRP_density_dBm_Hz: np.ndarray
    """EIRP density at each beam centre, `[beam]`, steering loss already compensated."""
    channel: np.ndarray
    """Part of the band that each beam uses, `[beam]`, from 0 to the reuse factor - 1."""
    co_channel_neighbours: np.ndarray
    """The beams counted as interference to each beam, `[beam, neighbour]`: beam numbers, nearest first.
    Rows with fewer neighbours are filled up at the end with `NO_BEAM` (-1)."""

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


def half_power_radius(num_elements: int) -> float:
    """Return the distance in u or v from a beam's centre to where its power has halved.

    The pattern of N elements half a wavelength apart is close to sin(x) / x with x = N pi/2 u, and
    (sin(x) / x)^2 is one half at x = 1.391 (both MATLAB beam grids).
    """
    return SINC_HALF_POWER_ARGUMENT_rad / (num_elements * (math.pi / 2))


def hexagonal_beams(
    tx_gain_dBi: float,
    orbit_height_m: float,
    min_elevation_deg: float,
    target_PFD_dBW_m2_MHz: float,
    frequency_reuse_factor: int,
) -> BeamGrid:
    """Tile the footprint of a satellite with a hexagonal pattern of beams (calculate_hexagonal_beams.m).

    The flat square array faces straight down and has as many elements as `tx_gain_dBi` needs. Each hexagon
    reaches as far as the half-power radius of the beam in it. Every beam centre gets the target PFD on the
    ground.
    """
    num_elements_per_side = _num_elements_per_side(tx_gain_dBi)
    beam_radius = half_power_radius(num_elements_per_side)
    column, row = _lattice_over_footprint(beam_radius, orbit_height_m, min_elevation_deg)
    u_center, v_center = _lattice_to_uv(column, row, beam_radius)

    channel = _reuse_channels(column, row, frequency_reuse_factor)
    distance_m = slant_range_in_direction_m(orbit_height_m, np.hypot(u_center, v_center))
    return BeamGrid(
        u_center=u_center,
        v_center=v_center,
        EIRP_density_dBm_Hz=EIRP_density_for_PFD_dBm_Hz(target_PFD_dBW_m2_MHz, distance_m),
        channel=channel,
        co_channel_neighbours=_nearest_co_channel_beams(u_center, v_center, channel),
        num_elements_u=num_elements_per_side,
        num_elements_v=num_elements_per_side,
        elements_face_beam=False,
    )


def num_hexagonal_beams(tx_gain_dBi: float, orbit_height_m: float, min_elevation_deg: float) -> int:
    """Return how many beams `hexagonal_beams` makes, without the slow search for their neighbours."""
    beam_radius = half_power_radius(_num_elements_per_side(tx_gain_dBi))
    column, _ = _lattice_over_footprint(beam_radius, orbit_height_m, min_elevation_deg)
    return len(column)


def oneweb_beams() -> BeamGrid:
    """Return the 16 fan beams of a OneWeb satellite at 1200 km, after its FCC filing.

    The beams are wide in u and narrow in v, and stand in a row along v so that their half-power points touch.
    All use the same channel, but only the beams next to each other count as interference
    (calculate_oneweb_beams.m).
    """
    steps_from_middle = np.arange(ONEWEB_NUM_BEAMS) - (ONEWEB_NUM_BEAMS - 1) / 2
    v_center = steps_from_middle * 2 * half_power_radius(ONEWEB_NUM_ELEMENTS_V)
    distance_m = slant_range_in_direction_m(ONEWEB_ORBIT_HEIGHT_m, np.abs(v_center), EARTH_RADIUS_EQUATOR_m)
    PFD_dBW_m2_MHz = ONEWEB_PFD_dBW_m2_4kHz + 10 * math.log10(1e6 / 4e3)

    beam = np.arange(ONEWEB_NUM_BEAMS)
    neighbours = np.stack([beam - 1, beam + 1], axis=1)
    # The beams at both ends have one neighbour.
    neighbours[0] = 1, NO_BEAM
    neighbours[-1] = ONEWEB_NUM_BEAMS - 2, NO_BEAM
    return BeamGrid(
        u_center=np.zeros(ONEWEB_NUM_BEAMS),
        v_center=v_center,
        EIRP_density_dBm_Hz=EIRP_density_for_PFD_dBm_Hz(PFD_dBW_m2_MHz, distance_m),
        channel=np.zeros(ONEWEB_NUM_BEAMS, dtype=int),
        co_channel_neighbours=neighbours,
        num_elements_u=ONEWEB_NUM_ELEMENTS_U,
        num_elements_v=ONEWEB_NUM_ELEMENTS_V,
        elements_face_beam=True,
    )


def _num_elements_per_side(tx_gain_dBi: float) -> int:
    """Return the side of the square array that comes nearest to this gain."""
    num_elements = 10 ** ((tx_gain_dBi - ARRAY_ELEMENT_GAIN_dBi) / 10)
    return max(round_half_up(math.sqrt(num_elements)), 1)


def _lattice_over_footprint(
    beam_radius: float, orbit_height_m: float, min_elevation_deg: float
) -> tuple[np.ndarray, np.ndarray]:
    """Return column and row of the hexagons that cover the footprint of a satellite.

    They reach one beam radius beyond it, so that a user at its edge is within the half-power radius of some
    beam.
    """
    footprint_radius = math.sin(math.radians(nadir_angle_deg(orbit_height_m, min_elevation_deg)))
    return _hexagonal_lattice(beam_radius, footprint_radius + beam_radius)


def _hexagonal_lattice(beam_radius: float, max_distance: float) -> tuple[np.ndarray, np.ndarray]:
    """Return column and row of every hexagon whose centre is within `max_distance` of the origin.

    The order, column by column and by rising row within each, is the numbering of the beams.
    """
    num_rings = math.ceil(max_distance / (1.5 * beam_radius))
    steps = np.arange(-num_rings, num_rings + 1)
    columns, rows = np.meshgrid(steps, steps, indexing="ij")
    column, row = columns.ravel(), rows.ravel()
    u, v = _lattice_to_uv(column, row, beam_radius)
    is_inside = u**2 + v**2 <= max_distance**2
    return column[is_inside], row[is_inside]


def _lattice_to_uv(column: np.ndarray, row: np.ndarray, beam_radius: float) -> tuple[np.ndarray, np.ndarray]:
    """Return the centres of hexagons with this outer radius. Each row is shifted by half a hexagon."""
    return math.sqrt(3) * beam_radius * (column + row / 2), 1.5 * beam_radius * row


def _reuse_channels(column: np.ndarray, row: np.ndarray, frequency_reuse_factor: int) -> np.ndarray:
    """Return the channel of each beam, from 0 to the reuse factor - 1.

    For 1, 3 and 4 no two adjacent beams share a channel (with 1 there is only one channel). Any other factor
    deals the channels out in the order of the beam numbers, as MATLAB does, and adjacent beams can then share
    one.
    """
    if frequency_reuse_factor == 1:
        return np.zeros_like(column)
    if frequency_reuse_factor == 3:
        return (column + 2 * row) % 3
    if frequency_reuse_factor == 4:
        return column % 2 + 2 * (row % 2)
    return np.arange(1, len(column) + 1) % frequency_reuse_factor


def _nearest_co_channel_beams(u_center: np.ndarray, v_center: np.ndarray, channel: np.ndarray) -> np.ndarray:
    """Return for each beam the nearest beams on its channel, `[beam, MAX_CO_CHANNEL_NEIGHBOURS]`.

    Many beams are equally far away up to rounding error, and the error decides their order. Matching MATLAB
    therefore takes exactly this expression for the distance (not `hypot`) and a stable sort.
    """
    neighbours = np.full((len(channel), MAX_CO_CHANNEL_NEIGHBOURS), NO_BEAM)
    for beam in range(len(channel)):
        others = np.flatnonzero(channel == channel[beam])
        others = others[others != beam]
        distance = np.sqrt(
            (u_center[others] - u_center[beam]) ** 2 + (v_center[others] - v_center[beam]) ** 2
        )
        nearest = others[np.argsort(distance, kind="stable")][:MAX_CO_CHANNEL_NEIGHBOURS]
        neighbours[beam, : len(nearest)] = nearest
    return neighbours
