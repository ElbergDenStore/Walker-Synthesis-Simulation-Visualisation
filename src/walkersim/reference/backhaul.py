"""Which satellites reach the ground network: the readable twin of physics/backhaul.cpp and
physics/inter_satellite_links.cpp.

Satellites are at Earth-fixed positions `[satellite, xyz]` in metres, at one moment. Links are pairs of
satellite indices, `[link, 2]`.
"""

from collections.abc import Sequence

import numpy as np

from walkersim.config.backhaul import GroundStationConfig
from walkersim.constants import EARTH_RADIUS_EQUATOR_m, EARTH_RADIUS_POLE_m
from walkersim.reference.visibility import look_angles

NOT_CONNECTED = -1
"""The number of hops to a gateway of a satellite that no links connect to one."""


def satellites_seen_by_stations(
    satellites_m: np.ndarray, stations: Sequence[GroundStationConfig]
) -> np.ndarray:
    """Return whether at least one ground station sees each satellite, `[satellite]`.

    The rule is that of users, with the minimum elevation of each station.
    """
    latitude_deg = np.array([station.latitude_deg for station in stations])
    longitude_deg = np.array([station.longitude_deg for station in stations])
    height_m = np.array([station.height_m for station in stations])
    min_elevation_deg = np.array([station.min_elevation_deg for station in stations])
    elevation_deg, _, _ = look_angles(satellites_m[None], latitude_deg, longitude_deg, height_m)
    return (elevation_deg[:, 0, :] >= min_elevation_deg[:, None]).any(axis=0)


def link_exists(
    first_m: np.ndarray, second_m: np.ndarray, min_grazing_altitude_m: float, max_range_m: float = np.inf
) -> np.ndarray:
    """Return whether the straight lines between positions `[link, xyz]` are high and short enough, `[link]`.

    The places at altitude h over the ellipsoid with semi-axes a and b are taken as the ellipsoid with a + h
    and b + h. Stretching z by (a + h) / (b + h) turns that into a sphere of radius a + h, and leaves straight
    lines straight. A line from p to q comes nearest to the centre at p + s (q - p) with

        s = -p . (q - p) / |q - p|^2, kept between 0 and 1

    and is high enough if that point is at least a + h away. The approximation accepts lines that are up to
    0.11 m too low for h = 80 km, and never rejects one that is high enough.
    """
    radius_m = EARTH_RADIUS_EQUATOR_m + min_grazing_altitude_m
    stretch = np.array([1, 1, radius_m / (EARTH_RADIUS_POLE_m + min_grazing_altitude_m)])
    p, q = first_m * stretch, second_m * stretch
    length_squared = np.sum((q - p) ** 2, axis=-1)
    # Two satellites at the same place have no direction between them, and any s gives that place.
    s = np.clip(-np.sum(p * (q - p), axis=-1) / np.maximum(length_squared, 1e-300), 0, 1)
    nearest_m = np.linalg.norm(p + s[:, None] * (q - p), axis=-1)
    range_m = np.linalg.norm(second_m - first_m, axis=-1)
    return (nearest_m >= radius_m) & (range_m <= max_range_m)


def hops_to_gateway(links: np.ndarray, is_gateway: np.ndarray, max_num_hops: int) -> np.ndarray:
    """Return over how many links each satellite reaches the nearest gateway, `[satellite]`.

    0 for a gateway itself, `NOT_CONNECTED` if there is no way of at most `max_num_hops` links. In each round,
    the links lead one hop on from all satellites reached so far.
    """
    num_sats = len(is_gateway)
    is_linked = np.zeros((num_sats, num_sats), dtype=bool)
    is_linked[links[:, 0], links[:, 1]] = True
    is_linked |= is_linked.T

    num_hops = np.where(is_gateway, 0, NOT_CONNECTED)
    # No way without loops has as many links as there are satellites.
    for hops in range(1, min(max_num_hops, num_sats) + 1):
        is_reached = num_hops != NOT_CONNECTED
        is_next = is_linked[is_reached].any(axis=0) & ~is_reached
        num_hops[is_next] = hops
    return num_hops


def satellites_with_backhaul(
    satellites_m: np.ndarray,
    stations: Sequence[GroundStationConfig],
    possible_links: np.ndarray,
    min_grazing_altitude_m: float,
    max_range_m: float,
    max_num_hops: int,
) -> np.ndarray:
    """Return whether each satellite is seen by a station, or linked to one that is, `[satellite]`."""
    is_gateway = satellites_seen_by_stations(satellites_m, stations)
    ends_m = satellites_m[possible_links]  # [link, end, xyz]
    exists = link_exists(ends_m[:, 0], ends_m[:, 1], min_grazing_altitude_m, max_range_m)
    return hops_to_gateway(possible_links[exists], is_gateway, max_num_hops) != NOT_CONNECTED
