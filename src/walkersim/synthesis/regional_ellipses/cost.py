"""What a satellite far away costs: distance, delay, loss, how it moves, and how much of its time it is of
use.

Three satellites at 40 000 km do less than three at 1000 km could, if those were in view. The signal spreads
over an area that grows with the square of the distance, so the same antennas and powers carry less, or an
antenna has to be larger. These numbers stand beside every count of satellites for that reason.
"""

from typing import NamedTuple

import numpy as np

from walkersim.constants import SPEED_OF_LIGHT_m_s
from walkersim.exact_coverage.ellipse_check import EllipseConstellation
from walkersim.exact_coverage.ellipse_pattern import places_in
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_ellipse import mean_motion_rad_s
from walkersim.geometry.satellite_view import slant_range_m
from walkersim.reference.link_budget import free_space_path_loss_dB

LOW_ORBIT_HEIGHT_m = 1000e3
NUM_LATITUDES, NUM_LONGITUDES, PHASE_STEP_deg = 7, 7, 1.0
ANY_FREQUENCY_Hz = 12e9
"""The difference of two free-space losses does not depend on it."""


class Cost(NamedTuple):
    """Of one design over one region. Each place is served by the satellite that stands highest."""

    nearest_km: float
    """The shortest distance at which a place is served."""
    farthest_km: float
    """The longest."""
    delay_ms: float
    """To the satellite and back to the ground at the longest distance, at the speed of light."""
    extra_loss_dB: float
    """Free-space loss at the longest distance, more than from a satellite at 1000 km that stands at the
    lowest elevation that serves, which is the longest distance there."""
    fastest_deg_per_min: float
    """How fast a serving satellite moves across the sky, at most."""
    serving_share: float
    """Of the time of one satellite: while it stands highest over some place of the region."""
    in_view_share: float
    """Of the time of one satellite: while it is above the minimum elevation at the place of the region that
    sees it least."""


def cost_of(constellation: EllipseConstellation, region: Region) -> Cost:
    """Return the costs, on a grid of places and phases."""
    places = places_in(region, NUM_LATITUDES, NUM_LONGITUDES)
    steps = max(1, round(constellation.repeats_after_deg / PHASE_STEP_deg))
    phase = np.linspace(0, np.radians(constellation.repeats_after_deg), steps, endpoint=False)
    line_m = constellation.positions_m(phase)[:, np.newaxis] - places.positions_m.T[:, np.newaxis]
    range_m = np.linalg.norm(line_m, axis=-1)  # [phase, place, satellite]
    sine = (line_m * places.up.T[:, np.newaxis]).sum(axis=-1) / range_m
    highest = sine.argmax(axis=-1)[..., np.newaxis]
    serves = np.zeros(sine.shape, dtype=bool)
    np.put_along_axis(serves, highest, True, axis=-1)

    # A place turns with the Earth-fixed axes, so the direction to the satellite turns by the part of its
    # velocity
    # across the line of sight, divided by the distance.
    velocity_m = constellation.velocities_m(phase)[:, np.newaxis]
    along_m = (velocity_m * line_m).sum(axis=-1) / range_m
    across_m = np.sqrt(np.maximum((velocity_m**2).sum(axis=-1) - along_m**2, 0))
    phase_per_s = float(mean_motion_rad_s(constellation.ellipse.semi_major_axis_m))
    rate_deg_per_min = np.degrees(across_m / range_m * phase_per_s) * 60

    farthest_m = float(range_m[serves].max())
    low_orbit_m = slant_range_m(LOW_ORBIT_HEIGHT_m, region.min_elevation_deg)
    is_in_view = sine >= np.sin(np.radians(region.min_elevation_deg))
    return Cost(
        nearest_km=float(range_m[serves].min()) / 1e3,
        farthest_km=farthest_m / 1e3,
        delay_ms=2 * farthest_m / SPEED_OF_LIGHT_m_s * 1e3,
        extra_loss_dB=_loss_dB(farthest_m) - _loss_dB(low_orbit_m),
        fastest_deg_per_min=float(rate_deg_per_min[serves].max()),
        serving_share=float(serves.any(axis=1).mean()),
        in_view_share=float(is_in_view.mean(axis=(0, 2)).min()),
    )


def satellites_that_serve(positions_m: np.ndarray, region: Region) -> np.ndarray:
    """Return whether each satellite stands highest over some place of the region and above the minimum
    elevation there, `[moment, satellite]`, for positions `[moment, satellite, xyz]`."""
    places = places_in(region, NUM_LATITUDES, NUM_LONGITUDES)
    line_m = positions_m[:, np.newaxis] - places.positions_m.T[:, np.newaxis]
    sine = (line_m * places.up.T[:, np.newaxis]).sum(axis=-1) / np.linalg.norm(line_m, axis=-1)
    is_highest = sine == sine.max(axis=-1, keepdims=True)
    return (is_highest & (sine >= np.sin(np.radians(region.min_elevation_deg)))).any(axis=1)


def _loss_dB(distance_m: np.ndarray | float) -> float:
    return float(free_space_path_loss_dB(np.asarray(distance_m), ANY_FREQUENCY_Hz))
