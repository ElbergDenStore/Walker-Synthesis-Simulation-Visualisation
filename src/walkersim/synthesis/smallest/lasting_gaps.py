"""How far may the angles of a constellation change before a gap closes?

A gap is a place and a phase with no satellite in view. The three angles are those of `layouts.py`: spacing,
shift and inclination. Plane number p has its ascending node at p times the spacing, and its satellite number
n stands n 360 / S + p times the shift along the orbit.

**How far a satellite moves.** Its direction from the Earth's centre is a point on a circle, tilted by the
inclination about the line of nodes, then turned about the Earth's axis to its node. Let the angles change one
after the other, from the outside inwards:

1. The node changes by dn. The satellite moves along its parallel, by cos(its latitude) |dn|.
2. The inclination changes by di. The orbit tilts about its line of nodes. A satellite at the argument of
   latitude u is sin u away from that line, so it moves by |sin u| |di|.
3. The argument of latitude changes by du. The satellite moves along its orbit, by |du|.

Each step is a turn, and its length depends on where the satellite was before all three. So the sum of the
three is a true upper limit, for changes of any size.

**A gap may ride along with a plane.** The region is a full band of latitudes, and it must be covered at every
phase. So a place that turns with the constellation, and a phase that changes with it, show a gap as well.
Let the place turn with the node of plane r and the phase follow the satellites of plane r. Then dn = (p - r)
times the change of the spacing and du = (p - r) times that of the shift: planes near r hardly move, seen from
there. r need not be a whole number. This holds for the two planes at the seam as for all others: they are far
apart in number, so they are given the large moves that they really make.

**How long the gap lasts.** The margin of a place is that of its highest satellite. While a satellite moves
by m, its margin rises by at most k m, with the rate k proven in `walkersim/exact_coverage/margin.py` (1.01 to
1.04). So over a box of angles, the margin at that place stays below the largest of (margin + k m) over all
satellites, with m for the corner of the box. If that is negative, no constellation in the box covers.

If n satellites are needed, the margin of a place is that of its n-th highest satellite. If no satellite moves
by more than m, no satellite's margin rises by more than k m, and so neither does the n-th largest of them:
fewer than n satellites had a larger margin before, and all others stay at or below that margin plus k m. With
an m for each satellite, the n-th largest margin in the box is at most the n-th largest (margin + k m).
"""

import numpy as np

from walkersim.exact_coverage.exact_check import ZoneRequirement, longitudes_to_search
from walkersim.exact_coverage.margin import ellipsoid_point, margin_geometry
from walkersim.exact_coverage.worst_point import Pattern, WorstPoint, find_worst_point
from walkersim.synthesis.smallest.layouts import Layout

SHALLOW_GAP_deg = 0.02
"""If the exact check meets a gap that is shallower, the deepest one is looked for."""
DEPTH_TOLERANCES_deg = (1e-3, 1e-4, 1e-5, 1e-6)
"""How exactly the depth of the deepest gap is asked for, until it is deeper than the tolerance."""
GAPS_REMEMBERED = 30
"""Numbers from here on affect only the speed. A box is tried against this many gaps before new ones are
looked for."""
RANDOM_PLACES = 200
STEPS_DOWNWARDS = 8
TRIES_PER_STEP = 12
FIRST_STEP = np.radians(1.5)


class LastingGaps:
    """The gaps met so far in one layout at one orbit height. Margins and angles are in degrees."""

    def __init__(self, layout: Layout, orbit_height_m: float, zone: ZoneRequirement) -> None:
        self._layout, self._orbit_height_m, self._zone = layout, orbit_height_m, zone
        self._orbit_radius_m = layout.at(orbit_height_m, layout.angle_ranges_deg[:, 0]).orbit_radius_m
        self._geometry = margin_geometry(
            self._orbit_radius_m, zone.min_elevation_deg, zone.latitude_range_deg
        )
        self._planes = np.repeat(np.arange(layout.num_planes), layout.sats_per_plane)
        slots = np.tile(np.arange(layout.sats_per_plane), layout.num_planes)
        self._along_plane = slots * 2 * np.pi / layout.sats_per_plane
        self._random = np.random.default_rng(0)
        self._rank = zone.min_satellites_in_view
        """The margin of a place is that of the satellite of this rank, counted from the highest."""
        # [gap, (plane it rides with, latitude, longitude from that plane's node, phase)], in radians.
        self._gaps = np.zeros((0, 4))

    def largest_margin_in_box(self, middle_deg: np.ndarray, half_widths_deg: np.ndarray) -> tuple[float, int]:
        """Return a limit that no constellation in the box exceeds with its lowest margin.

        Also returns the angle to halve if the limit is too high: the one that adds most for the deepest gap.
        The gap that sets the limit may be a shallow one that lasts long, and no halving makes that deeper.
        """
        if not len(self._gaps):
            return np.inf, int(np.argmax(half_widths_deg))
        margin_deg, moves = self._satellites_seen_from(self._gaps, middle_deg)
        rises_deg = self._rises_deg(self._gaps[:, 0], moves, half_widths_deg)
        limits_deg = margin_deg + rises_deg.sum(axis=0)
        deepest = self._of_rank(margin_deg).argmin()
        satellite = limits_deg[deepest].argsort()[-min(self._rank, len(self._planes))]
        widest = int(rises_deg[:, deepest, satellite].argmax())
        # The gap that helped is likely to help with the next box, so it is remembered longest.
        limit_deg = self._of_rank(limits_deg)
        lowest = limit_deg.argmin()
        self._gaps[[0, lowest]] = self._gaps[[lowest, 0]]
        return float(limit_deg[lowest]), widest

    def look_for_gaps(self, middle_deg: np.ndarray, half_widths_deg: np.ndarray) -> float:
        """Look for deep gaps of the constellation in the middle of a box and remember them.

        Returns the lowest margin met. There may be a lower one: this is a search without proof.
        """
        spacing, shift, _ = np.radians(middle_deg)
        pattern = self._pattern(middle_deg)
        random_places = self._random_places()
        starts = [random_places[pattern.highest_satellite(random_places, self._rank).argmin()]]
        if len(self._gaps):
            margin_deg, _ = self._satellites_seen_from(self._gaps, middle_deg)
            deepest = self._of_rank(margin_deg).argsort()[:2]
            plane, latitude, longitude, phase = self._gaps[deepest].T
            starts += [*np.stack([latitude, longitude + plane * spacing, phase - plane * shift], axis=1)]
        places, sin_elevation = self._descend(pattern, np.array(starts))
        self._remember(places, middle_deg, half_widths_deg)
        return float(np.degrees(self._geometry.margin(sin_elevation.min())))

    def prove(
        self,
        middle_deg: np.ndarray,
        half_widths_deg: np.ndarray,
        tolerance_deg: float,
        seeks_deepest: bool = False,
    ) -> float:
        """Return the lowest margin that is proven for the constellation in the middle of a box.

        It is negative if there is a gap. The worst place is remembered like a gap. The exact check stops at
        the first gap it meets, which may be the shallow rim of a deeper one, and a shallow gap lasts over a
        tiny box only. With `seeks_deepest`, the deepest gap is then looked for, which settles more.
        """
        worst = self._worst_point(middle_deg, tolerance_deg, stop_at_gap=True)
        if seeks_deepest and -SHALLOW_GAP_deg < np.degrees(worst.margin) < 0:
            worst = min(worst, self._deepest_gap(middle_deg), key=lambda point: point.margin)
        place = np.array([worst.latitude, worst.longitude, worst.phase])
        self._remember(place[None], middle_deg, half_widths_deg)
        return float(np.degrees(worst.lower_bound))

    def _deepest_gap(self, angles_deg: np.ndarray) -> WorstPoint:
        """Return a point whose margin is at least half as far below 0 as the lowest of the constellation, or
        lies within the last of the tolerances of it."""
        for tolerance_deg in DEPTH_TOLERANCES_deg:
            worst = self._worst_point(angles_deg, tolerance_deg, stop_at_gap=False)
            if np.degrees(worst.margin) < -tolerance_deg:
                break
        return worst

    def _worst_point(self, angles_deg: np.ndarray, tolerance_deg: float, stop_at_gap: bool) -> WorstPoint:
        """Run the exact check of the constellation with these angles."""
        return find_worst_point(
            self._pattern(angles_deg),
            self._geometry,
            latitude_range=tuple(np.radians(self._zone.latitude_range_deg).tolist()),
            longitude_range=longitudes_to_search(
                self._layout.at(self._orbit_height_m, angles_deg), self._zone
            ),
            phase_range=(0.0, 2 * np.pi / self._layout.sats_per_plane),
            tolerance=np.radians(tolerance_deg),
            stop_at_gap=stop_at_gap,
            min_satellites_in_view=self._rank,
        )

    def _of_rank(self, values_deg: np.ndarray) -> np.ndarray:
        """Return the largest value of each row `[row, satellite]`, or the n-th largest if n satellites are
        needed: minus infinity if there are fewer."""
        if self._rank > values_deg.shape[1]:
            return np.full(len(values_deg), -np.inf)
        return np.partition(values_deg, -self._rank, axis=1)[:, -self._rank]

    def _pattern(self, angles_deg: np.ndarray) -> Pattern:
        orbits = self._layout.at(self._orbit_height_m, angles_deg).orbits(self._zone)
        return Pattern(orbits, inertial_to_earth=np.eye(3))  # the third axis is the Earth's either way

    def _remember(self, places: np.ndarray, middle_deg: np.ndarray, half_widths_deg: np.ndarray) -> None:
        """Remember each place `[place, (latitude, longitude, phase)]`, riding with the plane with which it
        stays a gap for longest."""
        spacing, shift, _ = np.radians(middle_deg)
        riding_with_first = np.concatenate([np.zeros((len(places), 1)), places], axis=1)
        margin_deg, moves = self._satellites_seen_from(riding_with_first, middle_deg)
        planes = np.arange(0, self._layout.num_planes - 0.5, 0.5)
        if not half_widths_deg[:2].any():  # as in a Delta: no plane moves against another
            planes = planes[:1]
        found = []
        for number, (latitude, longitude, phase) in enumerate(places):
            rises_deg = self._rises_deg(planes, moves[:, [number]], half_widths_deg).sum(axis=0)
            plane = planes[self._of_rank(margin_deg[number] + rises_deg).argmin()]
            found.append([plane, latitude, longitude - plane * spacing, phase + plane * shift])
        self._gaps = np.concatenate([found, self._gaps])[:GAPS_REMEMBERED]

    def _rises_deg(
        self, riding_with: np.ndarray, moves: np.ndarray, half_widths_deg: np.ndarray
    ) -> np.ndarray:
        """Return how much each angle can raise the margin of a satellite in a box, `[angle, gap, satellite]`.

        `riding_with` are the planes of the gaps, `[gap]`.
        """
        planes_away = np.abs(self._planes - riding_with[:, None])
        times = np.stack([planes_away, planes_away, np.ones_like(planes_away)])
        return self._geometry.rate_per_orbit_angle * half_widths_deg[:, None, None] * times * moves

    def _satellites_seen_from(
        self, gaps: np.ndarray, angles_deg: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray]:
        """Return the margin that each satellite gives each gap, `[gap, satellite]` in degrees, and how far it
        moves per degree of each angle, `[angle, gap, satellite]`: for the spacing and the shift, if it were
        one plane away from the plane that the gap rides with."""
        spacing, shift, inclination = np.radians(angles_deg)
        plane, latitude, longitude, phase = gaps.T[:, :, None]
        planes_away = self._planes - plane
        node = planes_away * spacing - longitude  # counted from the longitude of the place
        argument = self._along_plane + planes_away * shift + phase

        # The place is at longitude 0, so its second coordinate is 0 and that of the satellites is not needed.
        first = np.cos(argument) * np.cos(node) - np.sin(argument) * np.cos(inclination) * np.sin(node)
        third = np.sin(argument) * np.sin(inclination)
        axis_distance_m, height_m, _ = ellipsoid_point(latitude)
        orbit_m = self._orbit_radius_m
        up_to_satellite_m = orbit_m * (np.cos(latitude) * first + np.sin(latitude) * third)
        up_to_place_m = np.cos(latitude) * axis_distance_m + np.sin(latitude) * height_m
        slant_range_m = np.sqrt(
            orbit_m**2
            + axis_distance_m**2
            + height_m**2
            - 2 * orbit_m * (axis_distance_m * first + height_m * third)
        )
        margin = self._geometry.margin((up_to_satellite_m - up_to_place_m) / slant_range_m)
        cos_latitude = np.sqrt(np.maximum(1 - third**2, 0))
        return np.degrees(margin), np.stack([cos_latitude, np.ones_like(margin), np.abs(np.sin(argument))])

    def _random_places(self) -> np.ndarray:
        """Return `[place, (latitude, longitude, phase)]`, a quarter of them on each edge of the zone."""
        south, north = np.radians(self._zone.latitude_range_deg)
        first = np.array([south, 0, 0])
        last = np.array([north, 2 * np.pi, 2 * np.pi / self._layout.sats_per_plane])
        places = first + self._random.random((RANDOM_PLACES, 3)) * (last - first)
        places[0::4, 0], places[1::4, 0] = south, north
        return places

    def _descend(self, pattern: Pattern, places: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Move places and phases to where the highest satellite stands lower, by trying random steps."""
        sin_elevation = pattern.highest_satellite(places, self._rank)
        each, step = np.arange(len(places)), FIRST_STEP
        for _ in range(STEPS_DOWNWARDS):
            steps = step * self._random.normal(size=(len(places), TRIES_PER_STEP, 3))
            steps[..., 1] /= np.maximum(np.cos(places[:, :1]), 0.05)  # degrees of longitude are shorter there
            tries = places[:, None] + steps
            tries[..., 0] = np.clip(tries[..., 0], *np.radians(self._zone.latitude_range_deg))
            tried = pattern.highest_satellite(tries.reshape(-1, 3), self._rank).reshape(len(places), -1)
            lowest = tried.argmin(axis=1)
            is_lower = tried[each, lowest] < sin_elevation
            places = np.where(is_lower[:, None], tries[each, lowest], places)
            sin_elevation = np.minimum(sin_elevation, tried[each, lowest])
            step /= 2
        return places, sin_elevation
