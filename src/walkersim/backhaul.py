"""How satellites reach the ground network: over a ground station, or over links to other satellites.

    backhaul = create_backhaul(config.backhaul, "delta", orbits, num_planes=4)
    simulate_coverage(..., backhaul=backhaul)

`Backhaul` is what the simulation loop takes. It holds the ground stations and the pairs of satellites that
may link. Which of these links exist, and which satellites they connect to a ground station, is worked out at
each time step in C++; the rules are written out in `walkersim.reference.backhaul`.
"""

import math
from collections.abc import Sequence

import numpy as np

from walkersim import _core
from walkersim._core import Backhaul, CircularOrbit
from walkersim.config.backhaul import BackhaulConfig, LinkTopology
from walkersim.config.simulation import ConstellationKind

NO_LIMIT_ON_HOPS = np.iinfo(np.int32).max


def create_backhaul(
    config: BackhaulConfig, kind: ConstellationKind, orbits: Sequence[CircularOrbit], num_planes: int
) -> Backhaul:
    """Return the backhaul of a constellation, whose `orbits` are listed plane by plane."""
    links = config.inter_satellite_links
    stations = config.ground_stations
    return Backhaul(
        latitude_deg=[station.latitude_deg for station in stations],
        longitude_deg=[station.longitude_deg for station in stations],
        height_m=[station.height_m for station in stations],
        min_elevation_deg=[station.min_elevation_deg for station in stations],
        possible_links=np.empty((0, 2), dtype=np.int32)
        if links is None
        else possible_links(links.topology, kind, orbits, num_planes),
        min_grazing_altitude_m=0.0 if links is None else links.min_grazing_altitude_m,
        max_range_m=math.inf if links is None or links.max_range_m is None else links.max_range_m,
        max_num_hops=NO_LIMIT_ON_HOPS if links is None or links.max_num_hops is None else links.max_num_hops,
    )


def possible_links(
    topology: LinkTopology, kind: ConstellationKind, orbits: Sequence[CircularOrbit], num_planes: int
) -> np.ndarray:
    """Return the pairs of satellites that may link, `[link, 2]`, each pair once and the lower index first.

    - `grid`: each satellite with the next and the previous one in its plane, and with one partner in each
      neighbouring plane, the same one all the time (`_nearest_partners`). The planes of a Walker Delta close
      a ring, so its last plane neighbours the first. In a Walker Star those two move in opposite directions
      and have no links.
    - `grid_and_seam`: the grid and, in a Walker Star, all pairs of its first and last plane. Satellites that
      pass each other have no lasting partner. So one satellite can have several of these links at a time,
      which is more than a real one with a few terminals.
    - `all_in_view`: every pair.
    """
    satellites = np.arange(len(orbits)).reshape(num_planes, -1)  # [plane, slot]
    if topology == "all_in_view":
        return _each_pair_once(satellites.ravel(), satellites.ravel())

    next_in_plane = np.roll(satellites, -1, axis=1)
    in_next_plane = _nearest_partners(orbits, satellites)
    num_planes_with_next = num_planes if kind == "delta" else num_planes - 1
    links = [
        np.stack([satellites, next_in_plane], axis=-1).reshape(-1, 2),
        np.stack([satellites, in_next_plane], axis=-1)[:num_planes_with_next].reshape(-1, 2),
    ]
    if topology == "grid_and_seam" and kind == "star" and num_planes > 1:
        links.append(_each_pair_once(satellites[0], satellites[-1]))

    pairs = np.sort(np.concatenate(links), axis=1)
    # In a plane of one satellite, or a constellation of one plane, a satellite is its own neighbour.
    pairs = pairs[pairs[:, 0] != pairs[:, 1]]
    return np.unique(pairs, axis=0)


def _nearest_partners(orbits: Sequence[CircularOrbit], satellites: np.ndarray) -> np.ndarray:
    """Return each satellite's partner in the next plane, `[plane, slot]`; after the last comes the first.

    The distance between two satellites of different planes changes along the orbit. The partner is the one
    with the smallest mean squared distance over an orbit. With n the unit vector to a satellite's ascending
    node, m the one a quarter of an orbit later, and u the angle from the node, a satellite is in the
    direction n cos(u) + m sin(u). Of two satellites whose angles always differ by d = u2 - u1, the mean over
    an orbit of the product of their directions is

        ((n1 . n2 + m1 . m2) cos(d) + (n1 . m2 - m1 . n2) sin(d)) / 2

    and the mean squared distance is smallest where this is largest. The satellites of a plane are evenly
    spaced, so the choice for slot 0 holds, shifted, for the others.
    """
    first_in_plane = [orbits[sat] for sat in satellites[:, 0]]
    node = np.array([orbit.ascending_node_rad for orbit in first_in_plane])
    inclination = np.array([orbit.inclination_rad for orbit in first_in_plane])
    angle = np.array([orbit.argument_of_latitude_rad for orbit in orbits]).reshape(satellites.shape)

    n = np.stack([np.cos(node), np.sin(node), np.zeros_like(node)], axis=-1)  # [plane, xyz]
    m = np.stack(
        [-np.sin(node) * np.cos(inclination), np.cos(node) * np.cos(inclination), np.sin(inclination)],
        axis=-1,
    )
    n_next, m_next = np.roll(n, -1, axis=0), np.roll(m, -1, axis=0)
    cosine_part = np.sum(n * n_next + m * m_next, axis=-1)
    sine_part = np.sum(n * m_next - m * n_next, axis=-1)

    angle_ahead = np.roll(angle, -1, axis=0) - angle[:, :1]  # [plane, slot of the next plane]
    closeness = cosine_part[:, None] * np.cos(angle_ahead) + sine_part[:, None] * np.sin(angle_ahead)
    # Two can be equally near, half a slot ahead and behind. Rounding makes the choice the same in all planes.
    nearest_slot = np.argmax(np.round(closeness, 9), axis=1)

    num_planes, sats_per_plane = satellites.shape
    slot = (np.arange(sats_per_plane) + nearest_slot[:, None]) % sats_per_plane
    next_plane = (np.arange(num_planes)[:, None] + 1) % num_planes
    return satellites[next_plane, slot]


def _each_pair_once(first: np.ndarray, second: np.ndarray) -> np.ndarray:
    """Return every pair of one of `first` and one of `second`, `[link, 2]`, without its mirror image."""
    pairs = np.stack(np.meshgrid(first, second, indexing="ij"), axis=-1).reshape(-1, 2)
    return pairs[pairs[:, 0] < pairs[:, 1]]


def existing_links(satellites_m: np.ndarray, backhaul: Backhaul) -> np.ndarray:
    """Return the links `[link, 2]` that exist at one moment, from Earth-fixed `[satellite, xyz]` in m."""
    return _core.existing_links(satellites_m, backhaul)


def satellites_with_backhaul(satellites_m: np.ndarray, backhaul: Backhaul) -> np.ndarray:
    """Return whether each satellite reaches a ground station at one moment, `[satellite]`."""
    return _core.satellites_with_backhaul(satellites_m, backhaul)
