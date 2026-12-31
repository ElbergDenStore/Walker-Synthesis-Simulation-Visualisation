"""Numbers of satellites and of planes that can never be enough, whatever the design. A search starts above
them.

**Satellites.** A place at the latitude f must always have k satellites in view, so it has at least k in view
  on average, over all longitudes and all phases. Every satellite of a constellation spends the same share
  p(f, i) of the time in view of a place at that latitude, where i is the inclination, because the Earth turns
  every longitude under every orbit. So N satellites give N p(f, i) on average, and

    N >= k / p(f, i)      for every latitude f of the zone.

The inclination is open, so the bound is the smallest over i of the largest over f. The two are taken on
grids, and the grids must not raise the bound:

- Latitudes left out can only lower it.
- A satellite is in view only if its direction from the Earth's centre is within an angle g of that of the
  place
  (`_largest_reach`). Between two grid points of the inclination or of the position along the orbit, it is
  less than half a step from where it stands at the nearest one (`lasting_gaps.py`, "How far a satellite
  moves"). So with g larger by half a step of each, p is too large at the grid points for all that lies
  between them, and the bound too small, never too large.

**Planes.** With ever more satellites in a plane, its footprints merge into a street along the orbit. If P
  such streets leave a gap for every choice of the open angles, P planes never cover. This is tested with many
  satellites per plane instead of infinitely many. No place on an orbit is farther than half their distance
  from one of them, so a satellite there has a margin at most k m larger (`margin.py`), with the rate k and m
  half the distance. Lowering the minimum elevation by as much makes up for it. The shift from plane to plane
  and the phasing do not matter, because streets have none.
"""

import math
from dataclasses import replace

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.exact_check import ZoneRequirement
from walkersim.exact_coverage.margin import ellipsoid_point, margin_geometry
from walkersim.synthesis.smallest.best_angles import always_has_a_gap
from walkersim.synthesis.smallest.layouts import Family, Range

INCLINATION_STEP_deg, ORBIT_STEP_deg = 0.3, 0.2
NUM_LATITUDES = 9
SATS_OF_A_STREET = 720


def fewest_satellites(
    zone: ZoneRequirement, orbit_height_m: float, inclination_range_deg: Range, num_in_view: int = 1
) -> float:
    """Return a number of satellites below which no constellation covers the zone with `num_in_view`
    satellites at all times, for equal circular orbits with an inclination in the range.

    It is infinite if no orbit in the range ever comes near enough to some latitude.
    """
    first, last = inclination_range_deg
    num_inclinations = math.ceil((last - first) / INCLINATION_STEP_deg) + 1
    inclinations = np.radians(np.linspace(first, last, num_inclinations))
    # A quarter of an orbit stands for all of it, if both signs of the latitude are taken.
    along_orbit = np.radians(np.arange(ORBIT_STEP_deg / 2, 90, ORBIT_STEP_deg))
    northern = np.arcsin(np.sin(inclinations)[:, None] * np.sin(along_orbit))
    satellites = np.concatenate([northern, -northern], axis=1)

    axis_distance_m, height_m, _ = ellipsoid_point(
        np.radians(np.linspace(*zone.latitude_range_deg, NUM_LATITUDES))
    )
    half_steps = np.radians((INCLINATION_STEP_deg + ORBIT_STEP_deg) / 2)
    reach = _largest_reach(zone, orbit_height_m) + half_steps
    share_in_view = [  # [latitude, inclination]
        _share_of_longitudes(satellites, place, reach).mean(axis=1)
        for place in np.arctan2(height_m, axis_distance_m).tolist()
    ]
    largest_share = np.min(share_in_view, axis=0).max()
    if largest_share == 0:
        return math.inf
    return max(math.ceil(num_in_view / largest_share - 1e-9), 1)


def _largest_reach(zone: ZoneRequirement, orbit_height_m: float) -> float:
    """Return the largest angle at the Earth's centre between a place of the zone and a satellite in its view.

    Seen from the centre, the vertical of the ellipsoid is off by at most the deflection v, so a satellite in
    view stands at least at the elevation e - v above the plane across the direction from the centre. The
    angle arccos(R cos(e - v) / r) - (e - v) is then the largest, with the smallest radius R of the zone.
    """
    latitudes = np.radians(np.linspace(*zone.latitude_range_deg, 2001))
    axis_distance_m, height_m, _ = ellipsoid_point(latitudes)
    deflection = np.abs(latitudes - np.arctan2(height_m, axis_distance_m)).max()
    lowest = np.radians(zone.min_elevation_deg) - deflection * 1.001 - 1e-9
    ratio = np.hypot(axis_distance_m, height_m).min() / (EARTH_RADIUS_EQUATOR_m + orbit_height_m)
    return float(np.arccos(ratio * np.cos(lowest)) - lowest)


def _share_of_longitudes(satellite_latitudes: np.ndarray, place: float, reach: float) -> np.ndarray:
    """Return the share of all longitudes at which a satellite is within `reach` of a place, by the spherical
    law of cosines. All angles in radians."""
    across = np.cos(satellite_latitudes) * np.cos(place)
    needed = np.cos(reach) - np.sin(satellite_latitudes) * np.sin(place)
    with np.errstate(divide="ignore", invalid="ignore"):
        cosine = np.where(across > 1e-12, needed / across, np.where(needed <= 0, -1.0, 1.0))
    return np.arccos(np.clip(cosine, -1, 1)) / np.pi


def planes_never_cover(zone: ZoneRequirement, orbit_height_m: float, family: Family, num_planes: int) -> bool:
    """Return whether this many planes are proven to leave a gap however many satellites they hold.

    `zone` asks for one satellite in view. Whoever asks for more needs at least as many planes. The answer
    False proves nothing: the planes may cover, or it is too close to tell.
    """
    layout = family.layouts(num_planes, SATS_OF_A_STREET)[0]
    orbit_radius_m = EARTH_RADIUS_EQUATOR_m + orbit_height_m
    lower = _with_lower_elevation(zone, orbit_radius_m)
    return lower is not None and always_has_a_gap(lower, orbit_height_m, layout)


def _with_lower_elevation(zone: ZoneRequirement, orbit_radius_m: float) -> ZoneRequirement | None:
    """Return the zone with a minimum elevation at which a satellite of a street counts as soon as any place
    on its orbit half a distance away would; None if that is below the horizon."""
    geometry = margin_geometry(orbit_radius_m, zone.min_elevation_deg, zone.latitude_range_deg)
    lost = geometry.rate_per_orbit_angle * np.pi / SATS_OF_A_STREET
    low, high = -1.0, math.sin(math.radians(zone.min_elevation_deg))
    for _ in range(60):  # halve the interval of the sine, keeping the lower end on the safe side
        middle = (low + high) / 2
        if geometry.margin(np.array(middle)) <= -lost:
            low = middle
        else:
            high = middle
    elevation_deg = math.degrees(math.asin(low))
    return replace(zone, min_elevation_deg=elevation_deg) if elevation_deg > 0 else None
