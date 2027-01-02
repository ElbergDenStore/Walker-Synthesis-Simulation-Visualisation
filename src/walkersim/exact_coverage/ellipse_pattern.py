"""Regular constellations on one repeating ellipse, and how high their satellites stand over a region.

**The pattern.** All satellites share the shape, the inclination and the argument of perigee. They are spread
like a Walker Delta T/P/F: P nodes evenly around the equator, S = T / P satellites evenly in mean anomaly in
each plane, and F 360 / T degrees of mean anomaly more from one plane to the next. These are all the ways to
spread T satellites so that the picture looks the same from each of them. Satellites that follow each other on
one ground track, evenly in time, are among them.

**Time.** While the mean anomaly of every satellite grows by the phase q, the nodes move west over the Earth
by D / R times q. After R turns everything is as it was. With m different tracks, the picture over the Earth
is the same again T / m times as often, so the phases from 0 to 360 R m / T are all there is to look at.

Arrays are `[orbit, place, satellite, phase]`, and many orbits are looked at together.
"""

import math
from collections.abc import Iterator
from typing import NamedTuple

import numpy as np

from walkersim.exact_coverage.margin import ellipsoid_point
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_ellipse import positions_over_earth_m, repeating_semi_major_axis_m
from walkersim.geometry.repeating_track import RepeatingTrack


class Layout(NamedTuple):
    """How the satellites are spread: Walker's P, S and F."""

    num_planes: int
    sats_per_plane: int
    phasing: int

    @property
    def num_sats(self) -> int:
        """Satellites of the whole constellation."""
        return self.num_planes * self.sats_per_plane

    def __str__(self) -> str:
        return f"{self.num_sats}/{self.num_planes}/{self.phasing}"

    def num_tracks(self, track: RepeatingTrack) -> int:
        """Return on how many different ground tracks the satellites fly."""
        return track.num_distinct_tracks(*self)

    def nodes_and_anomalies_rad(self) -> tuple[np.ndarray, np.ndarray]:
        """Return the ascending node, counted from the first plane, and the mean anomaly of every satellite at
        phase 0."""
        plane, slot = np.divmod(np.arange(self.num_sats), self.sats_per_plane)
        anomaly = slot / self.sats_per_plane + plane * self.phasing / self.num_sats
        return 2 * np.pi * plane / self.num_planes, 2 * np.pi * (anomaly % 1)

    def picture_repeats_after_rad(self, track: RepeatingTrack) -> float:
        """Return the phase after which the picture over the Earth is the same again."""
        return 2 * math.pi * track.turns * self.num_tracks(track) / self.num_sats


def layouts_of(num_sats: int) -> Iterator[Layout]:
    """Give every layout of so many satellites."""
    for num_planes in range(1, num_sats + 1):
        if num_sats % num_planes == 0:
            for phasing in range(num_planes):
                yield Layout(num_planes, num_sats // num_planes, phasing)


class Orbits(NamedTuple):
    """Several orbits on one track, each number an array `[orbit]`, angles in radians."""

    eccentricity: np.ndarray
    inclination: np.ndarray
    argument_of_perigee: np.ndarray
    first_node: np.ndarray
    """Longitude over the Earth of the first plane's ascending node at phase 0."""


class Places(NamedTuple):
    """Places on the ground: where they are (m) and which way is up, both `[xyz, place]`."""

    positions_m: np.ndarray
    up: np.ndarray


def places_at(latitude: np.ndarray, longitude: np.ndarray) -> Places:
    """Return places on the WGS84 ellipsoid from geodetic latitudes and longitudes in radians."""
    axis_distance_m, height_m, _ = ellipsoid_point(latitude)
    east, north = np.cos(longitude), np.sin(longitude)
    return Places(
        np.array([axis_distance_m * east, axis_distance_m * north, height_m]),
        np.array([np.cos(latitude) * east, np.cos(latitude) * north, np.sin(latitude)]),
    )


def places_in(region: Region, num_latitudes: int, num_longitudes: int) -> Places:
    """Return a grid of places over the region with all its edges. An edge of no length has one place."""
    latitude, longitude = (
        np.radians(np.linspace(first, last, num if last > first else 1))
        for (first, last), num in (
            (region.latitude_range_deg, num_latitudes),
            (region.longitude_range_deg, num_longitudes),
        )
    )
    grid = np.meshgrid(latitude, longitude, indexing="ij")
    return places_at(grid[0].ravel(), grid[1].ravel())


def satellites_m(track: RepeatingTrack, layout: Layout, orbits: Orbits, phase: np.ndarray) -> np.ndarray:
    """Return the Earth-fixed positions `[orbit, satellite, phase, xyz]` at phases `[phase]` in radians."""
    node, anomaly = layout.nodes_and_anomalies_rad()
    eccentricity, inclination, perigee, first_node = (
        np.asarray(angle)[:, np.newaxis, np.newaxis] for angle in orbits
    )
    semi_major_axis_m = repeating_semi_major_axis_m(track, eccentricity, np.degrees(inclination))
    node_over_earth = first_node + node[:, np.newaxis] - track.days_per_turn * phase
    return positions_over_earth_m(
        semi_major_axis_m,
        eccentricity,
        inclination,
        perigee,
        node_over_earth,
        anomaly[:, np.newaxis] + phase,
    )


def sin_elevation_and_range(line_m: np.ndarray, up: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return the sine of the elevation of a satellite and its distance (m), `[...]`.

    `line_m` is the line s - x from the place to the satellite and `up` the vertical u of the place, both
    `[..., xyz]`: sin(elevation) = u . (s - x) / |s - x|.
    """
    range_m = np.linalg.norm(line_m, axis=-1)
    return np.clip((line_m * up).sum(axis=-1) / range_m, -1, 1), range_m


def sampled_lowest_elevation_deg(satellites: np.ndarray, places: Places) -> np.ndarray:
    """Return for each orbit how high the highest satellite stands at the worst of these places and phases,
    `[orbit]`, for satellites `[orbit, satellite, phase, xyz]`.

    A sample, which proves nothing: between the places and phases it can stand lower. The proof is
    `lowest_elevation` in `ellipse_check.py`.
    """
    line_m = satellites[:, np.newaxis] - places.positions_m.T[:, np.newaxis, np.newaxis]
    sine, _ = sin_elevation_and_range(line_m, places.up.T[:, np.newaxis, np.newaxis])
    return np.degrees(np.arcsin(sine.max(axis=2).min(axis=(1, 2))))


def phases_of_one_picture(track: RepeatingTrack, layout: Layout, step_deg: float) -> np.ndarray:
    """Return phases in radians, at most `step_deg` apart, until the picture over the Earth repeats."""
    whole = layout.picture_repeats_after_rad(track)
    num_phases = math.ceil(whole / math.radians(step_deg))
    return np.arange(num_phases) * whole / num_phases
