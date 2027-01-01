"""What it takes to keep unlike orbits in step: closed formulas.

What can be kept together, and what that takes:

- **Planes.** The flattened Earth turns a plane at a rate proportional to cos(i) / a^3.5. Two planes of
  different inclination stay together only if their heights differ by the right amount (`matching_height_m`).
- **Places along the orbit.** A satellite goes around at a rate proportional to 1 / a^1.5, and the flattened
  Earth changes that by less than a thousandth or so. Two satellites stay beside each other only at nearly
  the same height (`slip_deg_per_day`, `height_beside_m`).
- **Both at once** needs two things of two unknowns, height and inclination. `shell_in_step` solves that.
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
    first = _node_rate_deg_per_day(orbit_height_m, inclination_deg)
    second = _node_rate_deg_per_day(other_height_m, other_inclination_deg)
    return float(second - first)


def _node_rate_deg_per_day(orbit_height_m: ArrayLike, inclination_deg: ArrayLike) -> np.ndarray:
    return node_drift_deg_per_day(EARTH_RADIUS_EQUATOR_m + np.asarray(orbit_height_m), 0, inclination_deg)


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


def height_beside_m(
    orbit_height_m: float, inclination_deg: float, other_inclination_deg: ArrayLike, turns_ratio: float = 1
) -> np.ndarray:
    """Return at which height a satellite of another inclination goes around as fast as a given one, or
    `turns_ratio` times as fast.

    Kepler's third law gives it almost: the semi-major axis is corrected by (rate / wanted rate)^(2/3) until
    nothing changes. Each step leaves about a thousandth of the error of the one before.
    """
    wanted = turns_ratio * turning_rate_deg_per_day(orbit_height_m, inclination_deg)
    other_inclination_deg = np.asarray(other_inclination_deg, dtype=float)
    axis_m = np.full(other_inclination_deg.shape, EARTH_RADIUS_EQUATOR_m + orbit_height_m)
    for _ in range(8):
        rate = turning_rate_deg_per_day(axis_m - EARTH_RADIUS_EQUATOR_m, other_inclination_deg)
        axis_m = axis_m * (rate / wanted) ** (2 / 3)
    return axis_m - EARTH_RADIUS_EQUATOR_m


def shell_in_step(
    orbit_height_m: float, inclination_deg: float, turns_ratio: float = 1
) -> tuple[float, float] | None:
    """Return height (m) and inclination (degrees) of the one shell whose planes turn as fast as those of a
    given shell, and whose satellites go around `turns_ratio` times as fast. None if there is no such shell.

    There is never a second one. Along the heights at which satellites go around at the wanted rate
    (`height_beside_m`), the turning of the planes grows steadily with the inclination, from fastest westward
    at 0 to fastest eastward at 180 degrees, so it has each value once. With a ratio of 1 the answer is
    therefore the given shell itself.
    """
    wanted = _node_rate_deg_per_day(orbit_height_m, inclination_deg)

    def too_far_east(other_deg: float) -> bool:
        height_m = height_beside_m(orbit_height_m, inclination_deg, other_deg, turns_ratio)
        return bool(_node_rate_deg_per_day(height_m, other_deg) > wanted)

    low_deg, high_deg = 0.0, 180.0
    if too_far_east(low_deg) or not too_far_east(high_deg):
        return None
    while high_deg - low_deg > 1e-9:
        middle_deg = (low_deg + high_deg) / 2
        if too_far_east(middle_deg):
            high_deg = middle_deg
        else:
            low_deg = middle_deg
    return float(height_beside_m(orbit_height_m, inclination_deg, low_deg, turns_ratio)), low_deg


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
