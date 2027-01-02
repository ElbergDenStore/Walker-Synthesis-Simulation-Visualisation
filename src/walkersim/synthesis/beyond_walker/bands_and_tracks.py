"""The two kinds of covering problems (`covering_problem.py`): a whole band of latitudes, and a region served
from repeating ground tracks."""

import math
from collections.abc import Callable, Sequence
from dataclasses import replace
from functools import lru_cache

import numpy as np

from walkersim._core import CircularOrbit
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.locked_shells import TrackShell, worst_point_of_shells
from walkersim.exact_coverage.margin import margin_geometry
from walkersim.exact_coverage.region_check import Region, worst_point_of_region
from walkersim.exact_coverage.worst_point import Pattern, WorstPoint, find_worst_point
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.beyond_walker.covering_problem import CoveringProblem, Shell

PROOF_TOLERANCE_deg = 0.005


def band_problem(
    region: Region,
    orbit_height_m: float,
    inclination_deg: float,
    group: tuple[int, int, int],
    spacing_deg: float,
) -> CoveringProblem:
    """Return the problem of covering all longitudes of the region's latitudes with copies of a Walker Delta.

    `group` is its number of planes, satellites per plane and phasing."""
    num_planes, sats_per_plane, phasing = group
    plane = np.repeat(np.arange(num_planes), sats_per_plane)
    in_plane = np.tile(np.arange(sats_per_plane), num_planes)
    along_per_node = phasing / sats_per_plane
    """The next plane is ahead by 360 F / (P S) degrees, 360 / P degrees further east."""
    nodes = plane * 2 * np.pi / num_planes
    along = in_plane * 2 * np.pi / sats_per_plane + along_per_node * nodes
    row_shift, step_shift = shortest_shifts(
        (2 * np.pi / num_planes, along_per_node * 2 * np.pi / num_planes), (0.0, 2 * np.pi / sats_per_plane)
    )
    radius_m = EARTH_RADIUS_EQUATOR_m + orbit_height_m

    def proof(orbits: Sequence[CircularOrbit]) -> WorstPoint:
        return find_worst_point(
            Pattern(orbits, np.eye(3)),
            margin_geometry(radius_m, region.min_elevation_deg, region.latitude_range_deg),
            latitude_range=tuple(np.radians(region.latitude_range_deg).tolist()),
            longitude_range=(0.0, 2 * np.pi / num_planes),
            phase_range=(0.0, 2 * np.pi / sats_per_plane),
            tolerance=math.radians(PROOF_TOLERANCE_deg),
        )

    return CoveringProblem(
        replace(region, longitude_range_deg=(0.0, 0.0)),
        (Shell(inclination_deg, lambda _: radius_m),),
        nodes[None],
        along[None],
        kinds=((0, 0.0),),
        row_shift=row_shift,
        step_shift=step_shift,
        spacing_deg=spacing_deg,
        proof=proof,
        earth_turn_per_phase=0.0,
    )


def shortest_shifts(
    first: tuple[float, float], second: tuple[float, float]
) -> tuple[tuple[float, float], tuple[float, float]]:
    """Return the two shortest shifts after which a group looks the same, from any two that lead to all others
    (Gauss's reduction of a lattice in the plane). Rows and steps along them are nearly square."""
    short, long = sorted([np.array(first), np.array(second)], key=np.linalg.norm)
    while True:
        long = long - round(float((long * short).sum() / (short**2).sum())) * short
        if np.linalg.norm(long) >= np.linalg.norm(short) * (1 - 1e-9):
            return tuple(short.tolist()), tuple(long.tolist())
        short, long = long, short


def track_problem(
    region: Region, shells: Sequence[TrackShell], sats_per_train: int, spacing_deg: float
) -> CoveringProblem:
    """Return the problem of covering a region with trains on repeating ground tracks. Several shells must be
    locked to each other (`locked_shells.py`)."""
    first = shells[0].track
    from_one_to_next = 2 * np.pi * first.turns / sats_per_train
    ahead = np.arange(sats_per_train) * from_one_to_next
    turns_per_turn = [shell.track.turns / shell.track.days / (first.turns / first.days) for shell in shells]

    def proof(orbits: Sequence[CircularOrbit]) -> WorstPoint:
        arguments = {"sats_per_track": sats_per_train, "tolerance_deg": PROOF_TOLERANCE_deg}
        if len(shells) == 1:
            return worst_point_of_region(orbits, first, region, **arguments)
        members = [
            (shell, [orbit for orbit in orbits if orbit.radius_m == shell.orbit_radius_m]) for shell in shells
        ]
        flown = [(shell, its_orbits) for shell, its_orbits in members if its_orbits]
        return worst_point_of_shells(flown, region, **arguments)

    kinds = []
    for number, shell in enumerate(shells):
        crossing = math.radians(shell.track.crossing_distance_deg)
        num_tracks = max(1, round(crossing / math.radians(spacing_deg)))
        kinds += [(number, (track + 0.5) * crossing / num_tracks) for track in range(num_tracks)]
    return CoveringProblem(
        region,
        tuple(
            Shell(shell.inclination_deg, _radius_on(shell.track), turns)
            for shell, turns in zip(shells, turns_per_turn, strict=True)
        ),
        # Who is further along the track was at the crossing earlier, and the Earth has turned since.
        np.tile(-first.days_per_turn * ahead, (len(shells), 1)),
        np.outer(turns_per_turn, ahead),
        tuple(kinds),
        row_shift=(0.0, 0.0),
        step_shift=(-first.days_per_turn * from_one_to_next, from_one_to_next),
        spacing_deg=spacing_deg,
        proof=proof,
        earth_turn_per_phase=first.days_per_turn,
    )


def _radius_on(track: RepeatingTrack) -> Callable[[float], float]:
    return lru_cache(lambda inclination_deg: EARTH_RADIUS_EQUATOR_m + track.orbit_height_m(inclination_deg))
