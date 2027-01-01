"""What it takes to keep unlike orbits in step: closed formulas.

Three things can be kept together, and they are not equally hard:

- **Planes.** The flattened Earth turns a plane at a rate proportional to cos(i) / a^3.5. Two planes of
  different inclination stay together only if their heights differ by the right amount (`matching_height_m`).
- **Places along the orbit.** A satellite goes around at a rate proportional to 1 / a^1.5, whatever else. Two
  satellites at different mean heights cannot stay beside each other (`slip_deg_per_day`).
- **Tracks over the ground.** A track repeats only if the satellite makes a whole number of turns while the
  Earth turns a whole number of times under its plane (`track_drift_deg_per_day`).

All of them are of first order in J2. Drag, the Moon and the Sun are left out.
"""

import numpy as np
from numpy.typing import ArrayLike

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import (
    apogee_drift_deg_per_day,
    node_drift_deg_per_day,
    turns_per_day_under_plane,
)
from walkersim.orbit_history.element_sets import published_mean_motion_turns_per_day

STEP_m = 10.0
"""For rates of change with height, taken as the difference between two heights this far apart."""
STEP_deg = 0.001


def matching_height_m(
    orbit_height_m: float, inclination_deg: float, other_inclination_deg: ArrayLike
) -> np.ndarray:
    """Return at which height a plane of another inclination turns as fast as a given one: a2 = a1 (cos i2 /
    cos i1)^(2/7). NaN if it turns the other way at every height. A negative height is inside the Earth."""
    ratio = np.cos(np.radians(other_inclination_deg)) / np.cos(np.radians(inclination_deg))
    with np.errstate(invalid="ignore"):
        return (EARTH_RADIUS_EQUATOR_m + orbit_height_m) * ratio ** (2 / 7) - EARTH_RADIUS_EQUATOR_m


def plane_drift_deg_per_day(
    orbit_height_m: float, inclination_deg: float, other_height_m: float, other_inclination_deg: float
) -> float:
    """Return how fast the second plane turns eastward, seen from the first."""
    first, second = (
        node_drift_deg_per_day(EARTH_RADIUS_EQUATOR_m + height_m, 0, inclination)
        for height_m, inclination in (
            (orbit_height_m, inclination_deg),
            (other_height_m, other_inclination_deg),
        )
    )
    return float(second - first)


def height_error_for_planes_m(
    orbit_height_m: float, inclination_deg: float, allowed_deg: float, days: float
) -> float:
    """Return how wrong the height may be, all the time, if a plane may drift by `allowed_deg` in `days`."""
    per_step = plane_drift_deg_per_day(
        orbit_height_m, inclination_deg, orbit_height_m + STEP_m, inclination_deg
    )
    return allowed_deg / days / abs(per_step) * STEP_m


def inclination_error_for_planes_deg(
    orbit_height_m: float, inclination_deg: float, allowed_deg: float, days: float
) -> float:
    """Return how wrong the inclination may be, all the time, for the same."""
    per_step = plane_drift_deg_per_day(
        orbit_height_m, inclination_deg, orbit_height_m, inclination_deg + STEP_deg
    )
    return allowed_deg / days / abs(per_step) * STEP_deg


def turning_rate_deg_per_day(orbit_height_m: ArrayLike, inclination_deg: ArrayLike) -> np.ndarray:
    """Return how fast a satellite goes around, from one northward crossing of the equator to the next."""
    radius_m = EARTH_RADIUS_EQUATOR_m + np.asarray(orbit_height_m)
    from_perigee_to_perigee = 360 * published_mean_motion_turns_per_day(radius_m, 0, inclination_deg)
    return from_perigee_to_perigee + apogee_drift_deg_per_day(radius_m, 0, inclination_deg)


def slip_deg_per_day(orbit_height_m: float, other_height_m: float, inclination_deg: float) -> float:
    """Return how far a satellite at the other height runs ahead along the orbit each day."""
    return float(
        turning_rate_deg_per_day(other_height_m, inclination_deg)
        - turning_rate_deg_per_day(orbit_height_m, inclination_deg)
    )


def height_error_for_place_m(
    orbit_height_m: float, inclination_deg: float, allowed_deg: float, days: float
) -> float:
    """Return how wrong the height may be on average, if a satellite may leave its place by this much."""
    per_step = slip_deg_per_day(orbit_height_m, orbit_height_m + STEP_m, inclination_deg)
    return allowed_deg / days / abs(per_step) * STEP_m


def place_lost_to_drag_deg(
    orbit_height_m: float, inclination_deg: float, loss_m_per_day: ArrayLike, days: ArrayLike
) -> np.ndarray:
    """Return how far a satellite runs ahead of its place if drag lowers it steadily for some days.

    Lower is faster, and the lead grows with the square of the time: half the change of rate times days^2. For
    two satellites of a shell, `loss_m_per_day` is the difference between their losses.
    """
    per_metre = slip_deg_per_day(orbit_height_m, orbit_height_m - STEP_m, inclination_deg) / STEP_m
    return 0.5 * per_metre * np.asarray(loss_m_per_day) * np.asarray(days) ** 2


def track_drift_deg_per_day(orbit_height_m: float, inclination_deg: float, height_error_m: float) -> float:
    """Return how fast a repeating ground track moves over the Earth if the height is wrong by this much.

    Per turn of the Earth under the plane, which takes about a day. Positive is eastward. With Q turns in
    place of the whole number N, the N-th crossing of the equator comes after N / Q of that turn, when the
    Earth still has 1 - N / Q of it to go.
    """
    turns, wrong_turns = (
        float(turns_per_day_under_plane(orbit_height_m + error_m, inclination_deg))
        for error_m in (0.0, height_error_m)
    )
    return 360 * (1 - turns / wrong_turns)


def height_error_for_track_m(
    orbit_height_m: float, inclination_deg: float, allowed_deg: float, days: float
) -> float:
    """Return how wrong the height may be, all the time, if a track may move over the ground by this much."""
    return allowed_deg / days / abs(track_drift_deg_per_day(orbit_height_m, inclination_deg, STEP_m)) * STEP_m
