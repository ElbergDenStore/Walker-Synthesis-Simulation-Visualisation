"""Is a region covered at all times by several shells that are locked to each other and to the Earth? Decided
with the proof of `worst_point.py`.

    shells = (TrackShell(RepeatingTrack(15), 56.0), TrackShell(RepeatingTrack(14), 48.67))
    worst = worst_point_of_shells(orbits, shells, region)
    worst.lower_bound >= 0          # covered at every place of the region, for ever

**When shells are locked.** A track that repeats does so after D turns of the Earth *under the orbital plane*.
The plane itself is turned by the flattened Earth, at a rate that depends on height and inclination. So two
tracks of "one day" last equally long only if both planes turn alike. If they do not, both shells still
return to the same places, but one of them earlier, and after some days they meet in every possible way. So
locked means: D turns of the Earth under each plane, with the same D, and equal rates of the planes. For a
higher shell that needs a smaller inclination below 90 degrees (`locked_partner_deg`).

**The bound.** Each shell has a margin of its own, with a proven rate at which it can change
(`region_check.py`). A point is covered if any shell covers it, so its margin is the largest of theirs. The
largest of several functions changes no faster than the fastest of them. While the first shell moves on by the
phase q, another one moves by q times its turns per turn of the first, and its rate for the phase grows by
that factor. Everything else is the search of `worst_point.py`.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np
from scipy.optimize import brentq

from walkersim._core import CircularOrbit
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.margin import MarginGeometry
from walkersim.exact_coverage.region_check import (
    HEIGHT_TOLERANCE_m,
    PatternOverEarth,
    Region,
    geometry_over_earth,
)
from walkersim.exact_coverage.worst_point import WorstPoint, find_worst_point
from walkersim.geometry.orbit_drift import node_drift_deg_per_day
from walkersim.geometry.repeating_track import RepeatingTrack

LARGEST_SLIP_deg_per_day = 1e-5
"""By which the planes of locked shells may turn apart. It is rounding: 0.004 degrees in a year."""


@dataclass(frozen=True)
class TrackShell:
    """One inclination on one repeating track, and so one height."""

    track: RepeatingTrack
    inclination_deg: float

    @property
    def orbit_radius_m(self) -> float:
        """At the height at which the track repeats."""
        return EARTH_RADIUS_EQUATOR_m + self.track.orbit_height_m(self.inclination_deg)

    @property
    def plane_drift_deg_per_day(self) -> float:
        """How fast the flattened Earth turns the orbital planes, eastward."""
        return float(node_drift_deg_per_day(self.orbit_radius_m, 0, self.inclination_deg))


def locked_partner_deg(shell: TrackShell, track: RepeatingTrack) -> float | None:
    """Return the inclination at which satellites on another track keep their planes beside those of a shell.
    None if there is none."""

    def turns_ahead(inclination_deg: float) -> float:
        return TrackShell(track, inclination_deg).plane_drift_deg_per_day - shell.plane_drift_deg_per_day

    if track.days != shell.track.days or turns_ahead(0.0) > 0 or turns_ahead(180.0) < 0:
        return None
    return float(brentq(turns_ahead, 0.0, 180.0, xtol=1e-10))


class _SeveralPatterns:
    """The satellites of all shells seen from places that turn with the Earth. What it returns as the sine of
    the elevation is already the margin; `_SeveralGeometries` passes it on."""

    def __init__(
        self, parts: Sequence[PatternOverEarth], geometries: Sequence[MarginGeometry], turns: Sequence[float]
    ):
        self._parts, self._geometries, self._turns = parts, geometries, turns
        self.orbit_radius_m = geometries[0].orbit_radius_m

    def highest_satellite(self, points: np.ndarray, rank: int = 1) -> np.ndarray:
        """Return the largest margin of any shell, `[point]`."""
        if rank != 1:
            raise NotImplementedError("several shells are only checked for one satellite in view")
        return self.margins(points).max(axis=0)

    def margins(self, points: np.ndarray) -> np.ndarray:
        """Return the margin of every shell in radians, `[shell, point]`."""
        return np.array(
            [
                geometry.margin(part.highest_satellite(points * [1, 1, turns]))
                for part, geometry, turns in zip(self._parts, self._geometries, self._turns, strict=True)
            ]
        )


class _SeveralGeometries(MarginGeometry):
    """The rates of the fastest shell, for margins that `_SeveralPatterns` has calculated."""

    def __init__(self, geometries: Sequence[MarginGeometry], turns: Sequence[float]) -> None:
        self.orbit_radius_m, self.latitude_range = geometries[0].orbit_radius_m, geometries[0].latitude_range
        self.lowest_margin = min(geometry.lowest_margin for geometry in geometries)
        self.rate_per_ground_angle = max(geometry.rate_per_ground_angle for geometry in geometries)
        self.rate_per_orbit_angle = max(
            geometry.rate_per_orbit_angle * turn for geometry, turn in zip(geometries, turns, strict=True)
        )

    def margin(self, sin_elevation: np.ndarray) -> np.ndarray:
        """Return what `_SeveralPatterns` gives, which is the margin."""
        return sin_elevation


def worst_point_of_shells(
    orbits: Sequence[CircularOrbit],
    shells: Sequence[TrackShell],
    region: Region,
    *,
    sats_per_track: int = 1,
    tolerance_deg: float = 1e-3,
    stop_at_gap: bool = False,
) -> WorstPoint:
    """Return the place and the phase of the first shell with the lowest margin in the region, over one whole
    repetition. Arguments and result are those of `worst_point_of_region`.

    A shell without satellites is allowed. A ValueError says that the shells are not locked, or that an orbit
    is in none of them. `sats_per_track` may be above 1 only if in every shell the satellites on each track
    come in groups of so many at equal distances.
    """
    _check_locked(shells)
    parts = [_orbits_in(shell, orbits) for shell in shells]
    if sum(map(len, parts)) != len(orbits):
        raise ValueError("an orbit has not the height and the inclination of exactly one of the shells")
    flown = [(shell, part) for shell, part in zip(shells, parts, strict=True) if part]
    first = flown[0][0].track
    turns = [shell.track.turns / first.turns for shell, _ in flown]
    # For each shell the phase is its own here; the longitudes come out alike, as all see the Earth turn alike.
    patterns = [PatternOverEarth(part, shell.track) for shell, part in flown]
    geometries = [
        geometry_over_earth(pattern.orbit_radius_m, region, shell.track)
        for pattern, (shell, _) in zip(patterns, flown, strict=True)
    ]
    pattern = _SeveralPatterns(patterns, geometries, turns)
    worst = find_worst_point(
        pattern,
        _SeveralGeometries(geometries, turns),
        latitude_range=tuple(np.radians(region.latitude_range_deg).tolist()),
        longitude_range=tuple(np.radians(region.longitude_range_deg).tolist()),
        phase_range=(0.0, 2 * math.pi * first.turns / sats_per_track),
        tolerance=math.radians(tolerance_deg),
        stop_at_gap=stop_at_gap,
    )
    return replace(worst, elevation=_elevation(worst, patterns, turns))


def _elevation(worst: WorstPoint, patterns: Sequence[PatternOverEarth], turns: Sequence[float]) -> float:
    """Return the elevation of the highest satellite of any shell at the worst point, in radians."""
    point = np.array([[worst.latitude, worst.longitude, worst.phase]])
    highest = max(
        float(part.highest_satellite(point * [1, 1, turn])[0])
        for part, turn in zip(patterns, turns, strict=True)
    )
    return math.asin(max(-1.0, min(1.0, highest)))


def _check_locked(shells: Sequence[TrackShell]) -> None:
    if len({shell.track.days for shell in shells}) > 1:
        raise ValueError("the tracks of locked shells close after the same number of days")
    drifts = [shell.plane_drift_deg_per_day for shell in shells]
    if max(drifts) - min(drifts) > LARGEST_SLIP_deg_per_day:
        raise ValueError(
            f"the planes of the shells turn apart by {max(drifts) - min(drifts):.5f} degrees a day"
        )


def _orbits_in(shell: TrackShell, orbits: Sequence[CircularOrbit]) -> list[CircularOrbit]:
    return [
        orbit
        for orbit in orbits
        if abs(orbit.radius_m - shell.orbit_radius_m) <= HEIGHT_TOLERANCE_m
        and abs(orbit.inclination_rad - math.radians(shell.inclination_deg)) < 1e-9
    ]
