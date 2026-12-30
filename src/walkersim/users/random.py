"""Users at random places in a latitude and longitude box."""

import math
from collections.abc import Sequence

import numpy as np

from walkersim.users.types import Users


def random_users(
    latitude_limits_deg: Sequence[float], longitude_limits_deg: Sequence[float], num_ues: int, seed: int
) -> Users:
    """Return `num_ues` independent users, each equally likely to be anywhere on the area of the box.

    The area of a sphere south of a latitude grows with the sine of that latitude. Drawing the sine
    uniformly therefore spreads the users evenly over the area; drawing the latitude itself would crowd
    them towards the pole.
    """
    random_generator = np.random.default_rng(seed)
    sin_south = math.sin(math.radians(min(latitude_limits_deg)))
    sin_north = math.sin(math.radians(max(latitude_limits_deg)))
    sin_latitude = random_generator.uniform(sin_south, sin_north, num_ues)
    longitude_deg = random_generator.uniform(min(longitude_limits_deg), max(longitude_limits_deg), num_ues)
    return Users(latitude_deg=np.degrees(np.arcsin(sin_latitude)), longitude_deg=longitude_deg)
