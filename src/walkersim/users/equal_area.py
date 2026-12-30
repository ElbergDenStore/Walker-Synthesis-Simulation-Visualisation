"""Users spread evenly over the area of a latitude and longitude box.

The users stand in rows of constant latitude. Rows are as far apart as users within a row, and a row gets
users in proportion to its length, which shrinks with the cosine of the latitude (generate_equal_area_ues.m).
"""

import math
from collections.abc import Sequence

import numpy as np

from walkersim.users.rounding import round_half_up
from walkersim.users.types import Users


def equal_area_users(
    latitude_range_deg: Sequence[float], longitude_range_deg: Sequence[float], num_ues: int
) -> Users:
    """Return exactly `num_ues` evenly spread users, row by row from south to north, west to east.

    The first and last row lie on the ends of the latitude range, and each row with two or more users
    starts and ends on the ends of the longitude range. In a box from -180 to 180 degrees those two ends
    are the same place.
    """
    south_deg, north_deg = min(latitude_range_deg), max(latitude_range_deg)
    west_deg, east_deg = min(longitude_range_deg), max(longitude_range_deg)
    if num_ues < 1:
        raise ValueError(f"num_ues must be at least 1, got {num_ues}")
    if south_deg == north_deg or west_deg == east_deg:
        raise ValueError("the latitude and longitude ranges must enclose an area")

    num_rows = _number_of_rows(south_deg, north_deg, east_deg - west_deg, num_ues)
    row_latitudes_deg = _evenly_spaced(south_deg, north_deg, num_rows)
    ues_per_row = _share_out(num_ues, np.cos(np.radians(row_latitudes_deg)))

    row_longitudes_deg = []
    for num_ues_in_row in ues_per_row:
        if num_ues_in_row == 1:
            middle_deg = (west_deg + east_deg) / 2
            row_longitudes_deg.append(np.array([middle_deg]))
        elif num_ues_in_row > 1:
            row_longitudes_deg.append(_evenly_spaced(west_deg, east_deg, num_ues_in_row))
    return Users(
        latitude_deg=np.repeat(row_latitudes_deg, ues_per_row),
        longitude_deg=np.concatenate(row_longitudes_deg),
    )


def _number_of_rows(south_deg: float, north_deg: float, width_deg: float, num_ues: int) -> int:
    """Return how many rows make the row spacing equal to the spacing of the users.

    Each user has the area A / num_ues, so users are sqrt(A / num_ues) apart. On a sphere of radius 1 the
    box has the area A = width (sin north - sin south). The radius would cancel out.
    """
    south_rad, north_rad = math.radians(south_deg), math.radians(north_deg)
    box_area = math.radians(width_deg) * (math.sin(north_rad) - math.sin(south_rad))
    ue_spacing = math.sqrt(box_area / num_ues)
    num_rows = round_half_up((north_rad - south_rad) / ue_spacing)
    return min(max(num_rows, 1), num_ues)


def _share_out(num_ues: int, row_weights: np.ndarray) -> np.ndarray:
    """Divide `num_ues` over the rows in proportion to their weights, in whole users.

    Every row gets its share rounded down. The users left over go one each to the rows that lost the
    largest fraction; of equal fractions, the southern row comes first.
    """
    exact_shares = row_weights / row_weights.sum() * num_ues
    ues_per_row = np.floor(exact_shares).astype(int)
    num_left_over = num_ues - ues_per_row.sum()
    largest_loss_first = np.argsort(-(exact_shares - ues_per_row), kind="stable")
    ues_per_row[largest_loss_first[:num_left_over]] += 1
    return ues_per_row


def _evenly_spaced(first: float, last: float, count: int) -> np.ndarray:
    """Return `count` evenly spaced values from `first` to `last`, equal to MATLAB's `linspace` to the bit.

    It differs from NumPy's in two ways. A single value is `last`, not `first`. Between -x and x the values
    are exactly symmetric about 0, so that a southern row weighs the same as its mirror image in the north.
    """
    if count == 1:
        return np.array([float(last)])
    steps = np.arange(count)
    num_steps = count - 1
    if first == -last:
        values = (2 * steps - num_steps) * (last / num_steps)
    else:
        values = first + steps * (last - first) / num_steps
    values[[0, -1]] = first, last
    return values
