"""Users spread evenly over the area of a latitude and longitude box, each on a latitude of its own."""

from collections.abc import Sequence

import numpy as np

from walkersim.users.types import Users

GOLDEN_RATIO = (1 + np.sqrt(5)) / 2


def spiral_users(
    latitude_range_deg: Sequence[float], longitude_range_deg: Sequence[float], num_ues: int
) -> Users:
    """Return `num_ues` users, from the southern to the northern edge of the box, both included.

    The gaps of a Walker constellation return at fixed latitudes. Users in rows, as `equal_area_users` places
    them, never see a gap between two rows, however long they wait; here the latitudes are as close as they
    can be.

    The area north of a latitude grows with its sine, so equal steps of the sine give every user the same
    area. The longitude goes on by the golden ratio of the width from one user to the next, which keeps users
    of neighbouring latitudes apart (the Fibonacci lattice; R. Swinbank and R. J. Purser, 2006).
    """
    if num_ues < 2:
        raise ValueError(f"num_ues must be at least 2, one for each edge of the region, got {num_ues}")
    south_deg, north_deg = latitude_range_deg
    west_deg, east_deg = longitude_range_deg
    sines = np.linspace(np.sin(np.radians(south_deg)), np.sin(np.radians(north_deg)), num_ues)
    latitude_deg = np.degrees(np.arcsin(sines))
    latitude_deg[[0, -1]] = south_deg, north_deg  # without the rounding of sine and arcsine
    turns = (np.arange(num_ues) / GOLDEN_RATIO) % 1
    return Users(latitude_deg=latitude_deg, longitude_deg=west_deg + turns * (east_deg - west_deg))
