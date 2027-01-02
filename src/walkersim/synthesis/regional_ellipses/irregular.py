"""Could fewer satellites do if their places were not regular?

The proof of `none_covers.py` is for constellations that look the same from each of their satellites. Here
every satellite has a node and a mean anomaly of its own; only the shape of the ellipse is shared. That is too
many open numbers to settle, so this is a trial: differential evolution from several starting points, for the
arrangement that keeps its satellites highest. What it finds is proven; that there is nothing better is not.
"""

import math

import numpy as np
from scipy.optimize import differential_evolution

from walkersim.exact_coverage.ellipse_check import EllipseConstellation, LowestElevation, lowest_elevation
from walkersim.exact_coverage.ellipse_pattern import Places, places_in, sin_elevation_and_range
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_ellipse import (
    RepeatingEllipse,
    highest_eccentricity,
    positions_over_earth_m,
    repeating_semi_major_axis_m,
)
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.regional_ellipses.orbit_kinds import LOWEST_PERIGEE_km

NUM_STARTS = 4
ARRANGEMENTS_PER_NUMBER, MOST_ROUNDS = 12, 300
PHASE_STEP_deg = 7.5


def best_arrangement(
    track: RepeatingTrack, inclination_deg: float, num_sats: int, region: Region
) -> tuple[EllipseConstellation, LowestElevation]:
    """Return the best arrangement found and how high it always keeps a satellite.

    The open numbers are the eccentricity, the argument of perigee, and the node and mean anomaly of each
    satellite. The first satellite has the mean anomaly 0 at phase 0, because another one is only another
    time.
    """
    places = places_in(region, 4, 5)
    phase = np.radians(np.arange(0, 360 * track.turns, PHASE_STEP_deg))
    highest = highest_eccentricity(track, LOWEST_PERIGEE_km * 1e3)
    limits = [(0.0, highest), *[(0.0, 360.0)] * (2 * num_sats)]

    def how_low_deg(numbers: np.ndarray) -> np.ndarray:
        """Return minus the lowest elevation, `[arrangement]`, for `[number, arrangement]`."""
        return -_lowest_deg(track, inclination_deg, numbers, places, phase)

    found = min(
        (
            differential_evolution(
                how_low_deg,
                limits,
                popsize=ARRANGEMENTS_PER_NUMBER,
                maxiter=MOST_ROUNDS,
                tol=1e-4,
                rng=seed,
                polish=False,
                updating="deferred",
                vectorized=True,
            )
            for seed in range(NUM_STARTS)
        ),
        key=lambda result: result.fun,
    )
    eccentricity, perigee_deg, *places_deg = found.x.tolist()
    ellipse = RepeatingEllipse(track, round(eccentricity, 4), inclination_deg, round(perigee_deg, 2))
    places_deg = [round(angle, 2) for angle in places_deg]
    constellation = EllipseConstellation(
        ellipse,
        nodes_deg=tuple(places_deg[:num_sats]),
        mean_anomalies_deg=(0.0, *places_deg[num_sats:]),
        repeats_after_deg=360.0 * track.turns,
    )
    return constellation, lowest_elevation(constellation, region)


def _lowest_deg(
    track: RepeatingTrack, inclination_deg: float, numbers: np.ndarray, places: Places, phase: np.ndarray
) -> np.ndarray:
    """Return the lowest elevation of the highest satellite over places and phases, `[arrangement]`."""
    num_sats = (len(numbers) - 1) // 2
    eccentricity = numbers[0][:, np.newaxis, np.newaxis]
    perigee, nodes = np.radians(numbers[1]), np.radians(numbers[2 : 2 + num_sats])
    anomalies = np.radians(np.concatenate([np.zeros((1, numbers.shape[1])), numbers[2 + num_sats :]]))
    satellites = positions_over_earth_m(
        repeating_semi_major_axis_m(track, eccentricity, inclination_deg),
        eccentricity,
        math.radians(inclination_deg),
        perigee[:, np.newaxis, np.newaxis],
        nodes.T[..., np.newaxis] - track.days_per_turn * phase,
        anomalies.T[..., np.newaxis] + phase,
    )
    sine, _ = sin_elevation_and_range(satellites, places)
    return np.degrees(np.arcsin(np.clip(sine.max(axis=2).min(axis=(1, 2)), -1, 1)))
