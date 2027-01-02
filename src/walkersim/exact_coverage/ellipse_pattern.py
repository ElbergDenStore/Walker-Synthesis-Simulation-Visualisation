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

    def phases_rad(self, track: RepeatingTrack) -> float:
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


def sin_elevation_and_range(satellites: np.ndarray, places: Places) -> tuple[np.ndarray, np.ndarray]:
    """Return the sine of the elevation and the distance (m), `[orbit, place, satellite, phase]`, for
    satellites `[orbit, satellite, phase, xyz]`.

    With the place x and its upward direction u: sin(elevation) = u . (s - x) / |s - x|.
    """
    along_place = np.moveaxis(satellites @ places.positions_m, -1, 1)
    along_up = np.moveaxis(satellites @ places.up, -1, 1)
    place_squared = (places.positions_m**2).sum(axis=0)[:, np.newaxis, np.newaxis]
    place_up = (places.positions_m * places.up).sum(axis=0)[:, np.newaxis, np.newaxis]
    sat_squared = (satellites**2).sum(axis=-1)[:, np.newaxis]
    range_m = np.sqrt(sat_squared + place_squared - 2 * along_place)
    return (along_up - place_up) / range_m, range_m


def lowest_elevation_deg(
    track: RepeatingTrack, layout: Layout, orbits: Orbits, places: Places, phase_step_deg: float
) -> np.ndarray:
    """Return for each orbit how high the highest satellite stands at the worst of these places and phases,
    `[orbit]`. A sample: between them it can stand lower."""
    whole = layout.phases_rad(track)
    num_phases = math.ceil(whole / math.radians(phase_step_deg))
    phase = np.arange(num_phases) * whole / num_phases
    sine, _ = sin_elevation_and_range(satellites_m(track, layout, orbits, phase), places)
    lowest = sine.max(axis=2).min(axis=(1, 2))
    return np.degrees(np.arcsin(np.clip(lowest, -1, 1)))
