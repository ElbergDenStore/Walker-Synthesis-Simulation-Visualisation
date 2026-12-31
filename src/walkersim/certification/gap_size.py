"""How large the gaps of a design are: the area share and time share that the paper calls f_A and f_T.

The boxes of `worst_point.py` are used once more, now to enclose the gaps: boxes that are covered throughout
are dropped, the others are halved until they are many. Random points in them then give the shares. This is
an estimate, good to a few percent, not a proof; the largest cap in `ExactVerdict` is the exact number.
Where a place needs k satellites at once, it is uncovered while it has fewer.
"""

from dataclasses import dataclass

import numpy as np

from walkersim.constants import EARTH_FLATTENING
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement, check_exactly, longitudes_to_search
from walkersim.exact_coverage.margin import MarginGeometry, ellipsoid_point
from walkersim.exact_coverage.worst_point import Pattern, batches, first_boxes, halve, largest_change

MAX_BOXES = 20_000
NUM_POINTS = 200_000
NUM_PHASE_BINS = 300
"""Into which the phases of the remaining boxes are divided, to see in which of them there is a gap."""


@dataclass(frozen=True)
class GapSize:
    """The share of the zone and of all time that is uncovered."""

    area_time_share: float
    """f_A f_T: the probability that a random place at a random time is uncovered."""
    time_share: float
    """f_T: the share of the time in which any part of the zone is uncovered."""
    latitude_range_deg: tuple[float, float]
    """The latitudes between which all gaps lie; NaN if there are none."""

    @property
    def area_share(self) -> float:
        """f_A: the uncovered share of the zone, on average over the time in which there is a gap."""
        return self.area_time_share / self.time_share if self.time_share else 0.0


def measure_gaps(design: Design, zone: ZoneRequirement) -> GapSize:
    """Return the size of all gaps of a design; both shares are 0 if it covers the zone."""
    if not check_exactly(design, zone).has_gap:
        return GapSize(0.0, 0.0, (np.nan, np.nan))
    pattern = Pattern(design.orbits(zone), zone.inertial_to_earth)
    geometry = MarginGeometry(pattern.orbit_radius_m, zone.min_elevation_deg, zone.latitude_range_deg)
    ranges = np.array(
        [
            np.radians(zone.latitude_range_deg),
            longitudes_to_search(design, zone),
            (0.0, 2 * np.pi / design.sats_per_plane),
        ]
    )
    middles, half_widths = _boxes_around_gaps(pattern, geometry, ranges, zone.min_satellites_in_view)

    random = np.random.default_rng(0)
    volumes = np.prod(2 * half_widths, axis=1)
    box = random.choice(len(middles), NUM_POINTS, p=volumes / volumes.sum())
    points = middles[box] + random.uniform(-1, 1, (NUM_POINTS, 3)) * half_widths[box]
    margin = _margins(pattern, geometry, points, zone.min_satellites_in_view)
    uncovered = points[margin < 0]

    uncovered_volume = volumes.sum() * _area_density(uncovered[:, 0]).sum() / NUM_POINTS
    phase_width = ranges[2, 1] - ranges[2, 0]
    bin_width = _length_of_union(middles[:, 2], half_widths[:, 2]) / NUM_PHASE_BINS
    num_bins_with_gap = len(np.unique(np.floor(uncovered[:, 2] / bin_width)))
    return GapSize(
        area_time_share=float(uncovered_volume / (_zone_area(ranges[0], ranges[1]) * phase_width)),
        # With a gap at every phase, rounding could make it a hair more than all of the time.
        time_share=min(float(num_bins_with_gap * bin_width / phase_width), 1.0),
        latitude_range_deg=(
            float(np.degrees(uncovered[:, 0].min())),
            float(np.degrees(uncovered[:, 0].max())),
        ),
    )


def _margins(
    pattern: Pattern, geometry: MarginGeometry, points: np.ndarray, min_satellites_in_view: int
) -> np.ndarray:
    """Return the margin at each point `[point]`: that of the satellite that decides, the k-th highest."""
    return np.concatenate(
        [
            geometry.margin(pattern.highest_satellite(points[batch], min_satellites_in_view))
            for batch in batches(len(points))
        ]
    )


def _boxes_around_gaps(
    pattern: Pattern, geometry: MarginGeometry, ranges: np.ndarray, min_satellites_in_view: int
) -> tuple[np.ndarray, np.ndarray]:
    """Return middles and half widths of boxes that contain every uncovered point."""
    middles, half_widths = first_boxes(ranges)
    while True:
        margin = _margins(pattern, geometry, middles, min_satellites_in_view)
        change = largest_change(middles, half_widths, geometry)
        may_have_gap = margin < np.hypot(change[:, 0], change[:, 1]) + change[:, 2]
        middles, half_widths, change = middles[may_have_gap], half_widths[may_have_gap], change[may_have_gap]
        if len(middles) > MAX_BOXES:
            return middles, half_widths
        middles, half_widths = halve(middles, half_widths, change)


def _area_density(latitude_rad: np.ndarray) -> np.ndarray:
    """Return the area per latitude and longitude on the ellipsoid, M N cos, up to a constant factor.

    With M = N^3 (1 - e^2) / a^2, the radius of curvature along the meridian.
    """
    axis_distance_m, _, normal_radius_m = ellipsoid_point(latitude_rad)
    return axis_distance_m * (normal_radius_m * (1 - EARTH_FLATTENING)) ** 3


def _zone_area(latitude_range: np.ndarray, longitude_range: np.ndarray) -> float:
    """Return the area of the searched part of the zone in the units of `_area_density`."""
    latitude = np.linspace(*latitude_range, 10_001)
    return float(np.trapezoid(_area_density(latitude), latitude) * (longitude_range[1] - longitude_range[0]))


def _length_of_union(middles: np.ndarray, half_widths: np.ndarray) -> float:
    """Return the total length that a set of intervals covers."""
    order = np.argsort(middles - half_widths)
    starts, ends = (middles - half_widths)[order], (middles + half_widths)[order]
    reached = np.concatenate([[-np.inf], np.maximum.accumulate(ends)[:-1]])
    return float(np.maximum(ends - np.maximum(starts, reached), 0).sum())
