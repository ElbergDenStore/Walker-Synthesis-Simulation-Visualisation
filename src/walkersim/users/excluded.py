"""Parts of a region without users: the `excluded_boxes` of a `UserConfig`."""

from collections.abc import Sequence
from typing import Protocol

import numpy as np

from walkersim.users.types import Users


class Box(Protocol):
    """A latitude and a longitude range, for example an `ExcludedBox` of the configuration."""

    latitude_range_deg: tuple[float, float]
    longitude_range_deg: tuple[float, float]


def is_excluded(boxes: Sequence[Box], latitude_deg: np.ndarray, longitude_deg: np.ndarray) -> np.ndarray:
    """Return for each point whether it lies in one of the boxes. The two arrays may be broadcast.

    A point on the southern or western edge of a box is inside, one on the northern or eastern edge is not,
    so that a point on the common edge of two boxes is in exactly one.
    """
    excluded = np.zeros(np.broadcast_shapes(np.shape(latitude_deg), np.shape(longitude_deg)), dtype=bool)
    for box in boxes:
        south_deg, north_deg = box.latitude_range_deg
        west_deg, east_deg = box.longitude_range_deg
        excluded |= (
            (south_deg <= latitude_deg)
            & (latitude_deg < north_deg)
            & (west_deg <= longitude_deg)
            & (longitude_deg < east_deg)
        )
    return excluded


def users_outside(boxes: Sequence[Box], users: Users) -> Users:
    """Return the users that stand in none of the boxes."""
    is_kept = ~is_excluded(boxes, users.latitude_deg, users.longitude_deg)
    return Users(users.latitude_deg[is_kept], users.longitude_deg[is_kept])
