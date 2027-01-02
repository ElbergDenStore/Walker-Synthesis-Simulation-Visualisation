"""What a place gains from satellites whose ground track repeats: how long each is in view there.

A satellite on an orbit whose track does not repeat passes, in time, every longitude of a latitude alike. One
whose track closes after `days` days and `turns` turns passes the same places again and again: some longitudes
see it for longer than others, for ever. This is what a constellation for one region could use, and one for a
whole band of latitudes cannot.

`time_in_view` calculates it. **What follows from it.** If every satellite is in view of a place for at most a
share s of the time, n satellites are in view for at most n s together. A place that always has one needs n s
of 1 or more, so at least 1 / s satellites, however they are arranged. For a region the same holds with the
mean of the shares over its places (`longest_mean_over_width`). These are numbers below which nothing works.
They are not numbers that work: satellites also overlap.

Orbits are circles with J2's turning. Their heights are mean heights as published orbits count them. Places
are on the WGS84 ellipsoid. A "day" is one turn of the Earth under the orbital plane, some minutes shorter
than 24 hours for a prograde orbit. The longitudes repeat every 360 / `turns` degrees, the distance between
neighbouring tracks, and so does everything here.
"""

from dataclasses import dataclass

import numpy as np

from walkersim.constants import EARTH_EXTRA_TURNS_PER_DAY, EARTH_RADIUS_EQUATOR_m
from walkersim.geodesy import geodetic_to_ecef
from walkersim.geometry.orbit_drift import node_drift_deg_per_day
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.element_sets import published_mean_motion_turns_per_day
from walkersim.orbit_history.synchronising import turning_rate_deg_per_day

EARTH_TURN_deg_per_day = 360 * (1 + EARTH_EXTRA_TURNS_PER_DAY)
STEPS_PER_TURN = 2880
"""Moments looked at along one turn, 2 s apart. Ten times as many change no share by more than 0.3 %."""


@dataclass(frozen=True)
class RepeatingOrbit:
    """A circular orbit whose ground track closes after `days` days, in which the satellite makes `turns`
    turns. The two have no common divisor."""

    turns: int
    days: int
    inclination_deg: float

    @property
    def orbit_height_m(self) -> float:
        """The mean height that this takes, counted as published orbits count it: the higher, the fewer turns
        per day. The designs of `synthesis/regional/` have the height of a circle instead, up to 7 km away
        (`walkersim/geometry/repeating_track.py`, "Which height")."""
        track = RepeatingTrack(self.turns, self.days)
        return track.orbit_height_m(self.inclination_deg, _published_mean_motion_deg_per_day)

    @property
    def distance_between_tracks_deg(self) -> float:
        """Return how far apart in longitude the track crosses the equator northward."""
        return 360 / self.turns


def _published_mean_motion_deg_per_day(orbit_radius_m: float, inclination_deg: float) -> float:
    return 360 * float(published_mean_motion_turns_per_day(orbit_radius_m, 0, inclination_deg))


def turns_per_day(orbit_height_m: float, inclination_deg: float) -> float:
    """Return how often a satellite goes around while the Earth turns once under its plane."""
    earth_under_plane = EARTH_TURN_deg_per_day - node_drift_deg_per_day(
        EARTH_RADIUS_EQUATOR_m + orbit_height_m, 0, inclination_deg
    )
    return float(turning_rate_deg_per_day(orbit_height_m, inclination_deg) / earth_under_plane)


def time_in_view(
    track: RepeatingOrbit, latitude_deg: np.ndarray, longitude_deg: np.ndarray, min_elevation_deg: float
) -> np.ndarray:
    """Return the share of the time that a satellite is high enough, `[latitude, longitude]`.

    Longitudes count from one where the track crosses the equator northward.

    One turn is enough to look at. The others pass the same latitudes, each at a longitude of its own, and all
    of them together are `distance_between_tracks_deg` apart. So at each moment of the turn, as many of the
    `turns` passes see a place as there are such steps within the reach of the satellite to the east and west.
    """
    along_orbit = (np.arange(STEPS_PER_TURN) + 0.5) * 2 * np.pi / STEPS_PER_TURN
    inclination = np.radians(track.inclination_deg)
    satellite_latitude = np.arcsin(np.sin(inclination) * np.sin(along_orbit))
    earth_turned = along_orbit * track.days / track.turns
    satellite_longitude = (
        np.arctan2(np.cos(inclination) * np.sin(along_orbit), np.cos(along_orbit)) - earth_turned
    )
    reach_deg = _reach_in_longitude_deg(
        track.orbit_height_m, satellite_latitude, np.asarray(latitude_deg, dtype=float), min_elevation_deg
    )
    step_deg = track.distance_between_tracks_deg
    east_deg = np.degrees(satellite_longitude)[:, None, None] - np.asarray(longitude_deg)
    passes_in_view = (
        np.floor((east_deg + reach_deg[:, :, None]) / step_deg)
        - np.ceil((east_deg - reach_deg[:, :, None]) / step_deg)
        + 1
    )
    passes_in_view[reach_deg < 0] = 0
    return passes_in_view.clip(0, track.turns).mean(axis=0) / track.turns


def longitudes_between_tracks_deg(track: RepeatingOrbit, num_longitudes: int = 24) -> np.ndarray:
    """Return evenly spaced longitudes from one track to the next. The mean over them is that over all
    longitudes, because everything repeats from there on."""
    return np.arange(num_longitudes) * track.distance_between_tracks_deg / num_longitudes


def longest_mean_over_width(share: np.ndarray, width: float) -> np.ndarray:
    """Return the mean share of a region at the best longitude for it, `[...]`.

    `share` is `[..., longitude]` from one track to the next, evenly spaced. `width` is how wide the region
    is, as a part of that distance, 0 (one place) to 1. At 1 the region has every longitude once, and
    the mean is that over all longitudes: a region as wide as the distance between tracks gains nothing.
    """
    num_longitudes = share.shape[-1]
    num_inside = max(1, round(width * num_longitudes))
    means = [
        np.roll(share, -first, axis=-1)[..., :num_inside].mean(axis=-1) for first in range(num_longitudes)
    ]
    return np.max(means, axis=0)


def _reach_in_longitude_deg(
    orbit_height_m: float,
    satellite_latitude_rad: np.ndarray,
    latitude_deg: np.ndarray,
    min_elevation_deg: float,
) -> np.ndarray:
    """Return how far east or west of a place the satellite may be to stand high enough in its sky,
    `[moment, latitude]`, -1 where it is too low even straight north or south, 180 where it is high enough all
    around.

    With x the cosine of the difference in longitude, the line of sight has an upward part of A + B x and a
    squared length of C - 2 D x. The satellite stands at the limit e where A + B x = sin(e) sqrt(C - 2 D x),
    and the square of that is a quadratic equation for x.
    """
    radius_m = EARTH_RADIUS_EQUATOR_m + orbit_height_m
    satellite_from_axis_m = (radius_m * np.cos(satellite_latitude_rad))[:, None]
    satellite_north_m = (radius_m * np.sin(satellite_latitude_rad))[:, None]
    place_m = geodetic_to_ecef(latitude_deg, np.zeros_like(latitude_deg))
    place_from_axis_m, place_north_m = place_m[:, 0], place_m[:, 2]
    cos_latitude, sin_latitude = np.cos(np.radians(latitude_deg)), np.sin(np.radians(latitude_deg))
    sin_limit = np.sin(np.radians(min_elevation_deg))

    a = (satellite_north_m - place_north_m) * sin_latitude - place_from_axis_m * cos_latitude
    b = satellite_from_axis_m * cos_latitude
    c = radius_m**2 + (place_m**2).sum(axis=1) - 2 * satellite_north_m * place_north_m
    d = satellite_from_axis_m * place_from_axis_m
    half_linear = a * b + sin_limit**2 * d
    # Never negative but for rounding, as long as the satellite is above the ground.
    root = np.sqrt(np.maximum(half_linear**2 - b**2 * (a**2 - sin_limit**2 * c), 0))
    cos_reach = (root - half_linear) / b**2  # the other root has the satellite as far below the horizon
    return np.where(cos_reach > 1, -1.0, np.degrees(np.arccos(cos_reach.clip(-1, 1))))
