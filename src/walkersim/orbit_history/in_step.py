"""How far satellites, or planes, move against each other.

Every satellite of a shell goes around at the same rate, and every plane turns at the same rate, so all their
angles grow alike. Take that common motion away, and what remains is the **place** of each in the pattern. If
the place stays, the satellite is in step. The same calculation serves for

- the argument of latitude: places along the orbit, of satellites;
- the node: places around the equator, of planes.

The common motion is not taken from a formula but from the satellites themselves: what the middle one does. So
it cannot show whether the whole shell runs ahead of a plan, only whether its parts stay together.
"""

import warnings

import numpy as np

from walkersim.orbit_history.daily import wrapped_deg


def common_motion_deg(angle_deg: np.ndarray) -> np.ndarray:
    """Return how far all satellites together have moved since the first day, `[day]`, whole turns left out.

    `angle_deg` is `[day, satellite]`, NaN where a satellite does not count. Each day adds the middle one (the
    median) of the daily movements, so a satellite that is moved elsewhere does not pull the others along.
    """
    movement = angle_deg[1:] - angle_deg[:-1]
    # Angles have no middle one until they are measured from somewhere: from their mean direction.
    direction = np.exp(1j * np.radians(movement))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # a day without any satellite, which gives NaN
        mean_deg = np.degrees(np.angle(np.nanmean(direction, axis=1)))
        daily_deg = mean_deg + np.nanmedian(wrapped_deg(movement - mean_deg[:, None]), axis=1)
    return np.concatenate([[0.0], np.cumsum(daily_deg)])


def places_deg(angle_deg: np.ndarray) -> np.ndarray:
    """Return the place of each satellite in the pattern, `[day, satellite]`.

    Only changes of a place mean something. They are followed from day to day, so a satellite that falls
    behind by a whole turn has moved by 360 degrees and is not back in place. That needs less than 180 degrees
    from one known day to the next. A satellite that is away for a while and returns is followed on from where
    it was.
    """
    places = angle_deg - common_motion_deg(angle_deg)[:, None]
    for satellite in range(places.shape[1]):
        known = np.flatnonzero(np.isfinite(places[:, satellite]))
        places[known, satellite] = np.unwrap(places[known, satellite], period=360)
    return places


def moved_deg(places: np.ndarray, num_days: int) -> np.ndarray:
    """Return how far each satellite has moved in the pattern within `num_days`, `[day, satellite]`.

    Measured against the middle one of all, so that a slow movement of the whole shell does not count.
    """
    movement = places[num_days:] - places[:-num_days]
    return movement - _median_of_satellites(movement)


def moved_since_deg(places: np.ndarray, first_day: int) -> np.ndarray:
    """Return how far each satellite has moved in the pattern since one day, `[day, satellite]`."""
    movement = places - places[first_day]
    return movement - _median_of_satellites(movement)


def moved_within_plane_deg(places: np.ndarray, plane: np.ndarray, num_days: int) -> np.ndarray:
    """Return how far each satellite has moved against the others of its own plane within `num_days`."""
    result = np.full((len(places) - num_days, places.shape[1]), np.nan)
    for number in range(plane.max() + 1):
        result[:, plane == number] = moved_deg(places[:, plane == number], num_days)
    return result


def percentiles_by_day(values: np.ndarray, percent: tuple[float, ...]) -> np.ndarray:
    """Return percentiles over the satellites, `[day, percent]`, NaN on a day without any."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return np.nanpercentile(values, percent, axis=1).T


def _median_of_satellites(values: np.ndarray) -> np.ndarray:
    return percentiles_by_day(values, (50,))
