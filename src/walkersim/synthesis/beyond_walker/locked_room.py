"""What two locked shells could save at best for a band of latitudes, before anything is searched.

A locked pair has one free inclination (`exact_coverage/locked_shells.py`). For each, `mixture_bound.py`
gives the cheapest mixture of the two shells, in the cost n_1 / N_1 + n_2 / N_2 of `locked_search.py`. Here
N_1 and N_2 are not designs but lower bounds themselves: the fewest satellites of one inclination at each
height. So a cost of 0.9 says: if the pair came as near to its bound as a single shell does to its own, it
would save a tenth. From 1 on there is nothing to look for.

The bounds of the single shells are 2 to 4 percent low, because they allow for whole cells of inclinations.
So the cost comes out too high by about as much.
"""

import math
from functools import cache
from typing import NamedTuple

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.locked_shells import TrackShell, locked_partner_deg
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.beyond_walker.mixture_bound import cheapest_mixture, mixture_bound

INCLINATION_STEP_deg = 2.0
HEIGHT_STEP_m = 20e3
"""The bound of a single shell is calculated at the nearest multiple of this."""


class Room(NamedTuple):
    """The best locked pair on two tracks, as far as lower bounds can tell."""

    cost: float
    shells: tuple[TrackShell, TrackShell]


def best_room(region: Region, lower: RepeatingTrack, higher: RepeatingTrack) -> Room | None:
    """Return the locked pair with the lowest bound of its cost. None if no pair reaches every latitude."""
    rooms = []
    for inclination_deg in np.arange(INCLINATION_STEP_deg, 90, INCLINATION_STEP_deg).tolist():
        first = TrackShell(lower, inclination_deg)
        partner_deg = locked_partner_deg(first, higher)
        if partner_deg is not None:
            shells = first, TrackShell(higher, partner_deg)
            cost = _cost(region, shells)
            if math.isfinite(cost):
                rooms.append(Room(cost, shells))
    return min(rooms, key=lambda room: room.cost, default=None)


def _cost(region: Region, shells: tuple[TrackShell, TrackShell]) -> float:
    heights_m = [shell.orbit_radius_m - EARTH_RADIUS_EQUATOR_m for shell in shells]
    alone = [_fewest_alone(region, round(height_m / HEIGHT_STEP_m)) for height_m in heights_m]
    cost, _ = cheapest_mixture(region, heights_m, [shell.inclination_deg for shell in shells], alone)
    return cost


@cache
def _fewest_alone(region: Region, height_steps: int) -> float:
    return mixture_bound(region, height_steps * HEIGHT_STEP_m).one_inclination
