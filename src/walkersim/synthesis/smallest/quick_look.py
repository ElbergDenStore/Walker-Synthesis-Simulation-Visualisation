"""A quick way to settle a Walker Delta that is far too small, which most are.

A gap that lasts over a range of inclinations settles them all (`lasting_gaps.py`). `best_angles.py` looks for
the deepest gap at one inclination after the other. For a Delta with far too few satellites, any gap will do.
So this takes the lowest of some hundred random places and phases at one inclination, and lets the simulation
look there under many other inclinations at once (`src/core/one_place.cpp`), a few microseconds each.

The inclinations are cut into cells. In the middle of a cell, the highest satellite may stand so low at that
place that the margin is -m. At any other inclination of the cell every satellite is at most half the width of
the cell away from there, because tilting an orbit by an angle moves a satellite by that angle or less. So its
margin is at most k times that half width larger, with the rate k of `margin.py`. If that is less than m, the
whole cell has a gap. Cells that remain are halved, and another place is looked for. What is left after a few
rounds is for `best_angles.py`.

`gap_seen` looks at a single design in the same way and says where the gap is.
"""

from dataclasses import dataclass
from typing import NamedTuple

import numpy as np

from walkersim import _core
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.exact_check import (
    Design,
    ZoneRequirement,
    longitudes_to_search,
    mean_motion_rad_s,
)
from walkersim.exact_coverage.margin import margin_geometry, require_finite
from walkersim.exact_coverage.worst_point import Pattern
from walkersim.synthesis.smallest.layouts import DeltaLayout

CELL_deg = 4.0
PLACES = 300
ROUNDS = 10
"""These numbers affect only the speed."""
ROUNDING_deg = 1e-5
"""More than the simulation can be wrong in an elevation (`SINE_ROUNDING` in `layout_evaluation.py`)."""
NOT_TURNING = _core.UniformRotation(0.0, 0.0)
"""The places are given among the orbits, where the Earth turns under them, so nothing has to turn here."""


@dataclass(frozen=True)
class SeenGap:
    """A gap of one design as the simulation sees it."""

    latitude_deg: float
    elevation_deg: float
    """Of the highest satellite there, or of the k-th highest if k are needed."""


class _Place(NamedTuple):
    """A place among the orbits, which does not turn with the Earth, and a time."""

    latitude_deg: float
    longitude_deg: float
    seconds: float


def has_a_gap_at_every_inclination(zone: ZoneRequirement, orbit_height_m: float, layout: DeltaLayout) -> bool:
    """Return whether this quick look proves a gap at every inclination of a layout. False proves nothing."""
    first_deg, last_deg = layout.inclination_range_deg
    num_cells = max(int(np.ceil((last_deg - first_deg) / CELL_deg)), 1)
    half_width_deg = (last_deg - first_deg) / num_cells / 2
    middles_deg = first_deg + half_width_deg * (2 * np.arange(num_cells) + 1)
    orbit_radius_m = EARTH_RADIUS_EQUATOR_m + orbit_height_m
    geometry = margin_geometry(orbit_radius_m, zone.min_elevation_deg, zone.latitude_range_deg)
    random = np.random.default_rng(0)
    for _ in range(ROUNDS):
        inclination_deg = middles_deg[len(middles_deg) // 2]
        elevations_deg = _elevations_at_a_low_place(
            zone, orbit_height_m, layout, inclination_deg, middles_deg, random
        )
        margin_deg = np.degrees(geometry.margin(np.sin(np.radians(elevations_deg))))
        require_finite("a margin in the quick look", margin_deg)
        may_cover = margin_deg + geometry.rate_per_orbit_angle * half_width_deg + ROUNDING_deg >= 0
        middles_deg = middles_deg[may_cover]
        if len(middles_deg) == 0:
            return True
        half_width_deg /= 2
        middles_deg = np.concatenate([middles_deg - half_width_deg, middles_deg + half_width_deg])
    return False


def _elevations_at_a_low_place(
    zone: ZoneRequirement,
    orbit_height_m: float,
    layout: DeltaLayout,
    inclination_deg: float,
    middles_deg: np.ndarray,
    random: np.random.Generator,
) -> np.ndarray:
    """Find a place and phase at which one inclination has its satellites low, and return how high the highest
    one stands there at the inclinations `middles_deg`. If k satellites are needed, it is the k-th highest."""
    design = layout.at(orbit_height_m, [*layout.angle_ranges_deg[:2, 0], inclination_deg])
    return _elevations_at(_low_place(design, zone, random), design, zone, middles_deg)


def _low_place(design: Design, zone: ZoneRequirement, random: np.random.Generator) -> _Place:
    """Return the one of `PLACES` random places and phases at which a design has its satellites lowest."""
    south, north = np.radians(zone.latitude_range_deg)
    first = np.array([south, 0, 0])
    last = np.array([north, longitudes_to_search(design, zone)[1], 2 * np.pi / design.sats_per_plane])
    places = first + random.random((PLACES, 3)) * (last - first)
    places[0::3, 0], places[1::3, 0] = south, north  # where most gaps are
    sin_elevation = Pattern(design.orbits(zone), inertial_to_earth=np.eye(3)).highest_satellite(
        places, zone.min_satellites_in_view
    )
    latitude, longitude, phase = places[sin_elevation.argmin()]
    return _Place(
        float(np.degrees(latitude)),
        float(np.degrees(longitude)),
        float(phase / mean_motion_rad_s(design.orbit_radius_m)),
    )


def _elevations_at(
    place: _Place, design: Design, zone: ZoneRequirement, inclinations_deg: np.ndarray
) -> np.ndarray:
    """Return how high the deciding satellite stands at a place if the design had these inclinations."""
    return _core.best_elevations_deg(
        design.orbits(zone),
        np.radians(inclinations_deg),
        NOT_TURNING,
        place.latitude_deg,
        place.longitude_deg,
        place.seconds,
        zone.min_satellites_in_view,
    )


def gap_seen(design: Design, zone: ZoneRequirement) -> SeenGap | None:
    """Return a gap of one design that the simulation sees at one of many random places, or None, which proves
    nothing."""
    random = np.random.default_rng(0)
    for _ in range(ROUNDS):
        place = _low_place(design, zone, random)
        (elevation_deg,) = _elevations_at(place, design, zone, np.array([design.inclination_deg]))
        require_finite("an elevation in the quick look", elevation_deg)
        if elevation_deg < zone.min_elevation_deg - ROUNDING_deg:
            return SeenGap(place.latitude_deg, float(elevation_deg))
    return None
