"""What the satellites that a regional design saves are worth: in planes, in height, and with SGP4.

Each design of `cases.csv` and `places.csv` with fewer satellites than the band's minimum is looked at again.

- **Planes.** The band's minimum is often a design with one satellite per plane, as the regional one is. So
  both numbers of planes are given.
- **Height.** Higher up the band needs fewer satellites too. `height_for_band_m` finds how much higher it is
  where the band needs no more than the regional design. The band's designs there need no track that repeats.
- **SGP4.** The proof is for circles. Flown with SGP4, satellites swing by some kilometres about them, and a
  design with a small margin then has gaps.

`other_way_row` shows for one wide region that the same track can have a smaller design above 90 degrees.
"""

import math
from datetime import UTC, datetime

import numpy as np

from walkersim._core import CircularOrbit, inertial_to_ecef
from walkersim.exact_coverage.region_check import Region
from walkersim.geodesy import geodetic_to_ecef
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.csv_table import Row
from walkersim.propagation import earth_frame_at, sgp4_propagator
from walkersim.synthesis.regional.band_minimum import BandMinimum, BandSearch
from walkersim.synthesis.regional.cases import flown_on_track
from walkersim.synthesis.regional.designs import RegionalWalker
from walkersim.synthesis.regional.share_bound import ShareBound
from walkersim.synthesis.regional.tables import design_of, region_of
from walkersim.synthesis.regional.walker_search import SEARCH_CELL_deg

START = datetime(2025, 6, 1, tzinfo=UTC)
SECONDS_PER_DAY = 86400
NUM_MOMENTS, MOMENTS_AT_ONCE = 10_000, 500
PLACES_ACROSS = 5
"""Places from edge to edge of a region, in latitude and in longitude."""
LATER_DAY = 30
FIRST_STEP_m, FINEST_STEP_m = 10e3, 1e3


def saving_row(row: dict[str, str]) -> Row:
    """Return the row of `savings.csv` for a row of `cases.csv` or `places.csv` that saves satellites."""
    design, region = design_of(row), region_of(row)
    band = BandSearch(region).at(design.orbit_height_m)
    enough_at_m = height_for_band_m(region, design.num_sats, design.orbit_height_m)
    other_way_m, of_other_way = band_the_other_way_round(design.track, region)
    lowest_deg = [lowest_elevation_deg(design, region, day) for day in (0, LATER_DAY)]
    return {
        **{name: row[name] for name in ("region", "width_deg", "min_elevation_deg", "track")},
        "regional_sats": design.num_sats,
        "regional_planes": design.num_planes,
        "orbit_height_km": row["orbit_height_km"],
        "band_sats": band.num_sats,
        "band_planes": band.design.num_planes,
        "band_as_few_at_km": round(enough_at_m / 1e3, 1),
        "km_higher": round((enough_at_m - design.orbit_height_m) / 1e3),
        "band_sats_above_90_deg": of_other_way.num_sats,
        "height_above_90_deg_km": round(other_way_m / 1e3, 1),
        "sgp4_spare_deg_day_0": _rounded_down(lowest_deg[0] - region.min_elevation_deg),
        f"sgp4_spare_deg_day_{LATER_DAY}": _rounded_down(lowest_deg[1] - region.min_elevation_deg),
    }


def height_for_band_m(region: Region, num_sats: int, from_height_m: float) -> float:
    """Return a height at which the whole band needs no more than `num_sats` satellites, and `FINEST_STEP_m`
    below which it needs more. It is looked for above a height at which it needs more.

    The band's minimum never grows with the height."""
    too_low_m, step_m = from_height_m, FIRST_STEP_m
    while BandSearch(region).at(too_low_m + step_m).num_sats > num_sats:
        too_low_m, step_m = too_low_m + step_m, 2 * step_m
    enough_m = too_low_m + step_m
    while enough_m - too_low_m > FINEST_STEP_m:
        middle_m = (too_low_m + enough_m) / 2
        if BandSearch(region).at(middle_m).num_sats > num_sats:
            too_low_m = middle_m
        else:
            enough_m = middle_m
    return enough_m


def band_the_other_way_round(track: RepeatingTrack, region: Region) -> tuple[float, BandMinimum]:
    """Return a height of the track for an inclination above 90 degrees, and the band's minimum there. It is
    the inclination where the lower bound is smallest."""
    best_deg = ShareBound(track, region).best_inclination_deg(90, 180)
    height_m = track.orbit_height_m(round(best_deg / SEARCH_CELL_deg) * SEARCH_CELL_deg)
    return height_m, BandSearch(region).at(height_m)


def other_way_row(name: str, region: Region, track: RepeatingTrack, up_to_90: dict[str, str]) -> Row:
    """Return the row of `other_way_round.csv`: a design above 90 degrees on the track of a row of
    `cases.csv`. It is proven to cover. That it is the smallest there was not searched."""
    _, minimum = band_the_other_way_round(track, region)
    design, on_track = flown_on_track(track, region, minimum, other_way_round=True)
    if design is None:
        raise ArithmeticError(
            f"the mirror image of {minimum.design} does not fly on the track {track}: {on_track}"
        )
    return {
        "region": name,
        "width_deg": round(region.width_deg, 6),
        "min_elevation_deg": region.min_elevation_deg,
        "track": str(track),
        "sats_up_to_90_deg": up_to_90["regional_sats"],
        "height_up_to_90_deg_km": up_to_90["orbit_height_km"],
        "regional_sats": design.num_sats,
        "walker": design.walker_notation,
        "inclination_deg": design.inclination_deg,
        "first_node_deg": design.first_node_deg,
        "orbit_height_km": round(design.orbit_height_m / 1e3, 1),
    }


def lowest_elevation_deg(design: RegionalWalker, region: Region, day: int) -> float:
    """Return how high the highest satellite stands at the worst of `NUM_MOMENTS` random moments of a day and
    of some places from edge to edge of the region, flown with SGP4 from `START` and never corrected."""
    to_earth = inertial_to_ecef(earth_frame_at(START, "equator_of_date"), 0.0)
    greenwich = math.atan2(to_earth[0][1], to_earth[0][0])  # from the axes in which orbits are given
    orbits = [
        CircularOrbit(
            orbit.radius_m,
            orbit.inclination_rad,
            orbit.ascending_node_rad + greenwich,
            orbit.argument_of_latitude_rad,
        )
        for orbit in design.orbits
    ]
    propagator = sgp4_propagator(orbits, START)
    latitude_deg, longitude_deg = (
        grid.ravel()
        for grid in np.meshgrid(
            np.unique(np.linspace(*region.latitude_range_deg, PLACES_ACROSS)),
            np.unique(np.linspace(*region.longitude_range_deg, PLACES_ACROSS)),
        )
    )
    places_m = geodetic_to_ecef(latitude_deg, longitude_deg)
    latitude, longitude = np.radians(latitude_deg), np.radians(longitude_deg)
    up = np.stack(
        [np.cos(latitude) * np.cos(longitude), np.cos(latitude) * np.sin(longitude), np.sin(latitude)], axis=1
    )
    moments_s = SECONDS_PER_DAY * (day + np.sort(np.random.default_rng(4).random(NUM_MOMENTS)))
    lowest = 1.0
    for first in range(0, NUM_MOMENTS, MOMENTS_AT_ONCE):
        satellites_m = propagator.positions_ecef(moments_s[first : first + MOMENTS_AT_ONCE])
        sight_m = satellites_m[:, :, None] - places_m  # [time, satellite, place, xyz]
        sine = (sight_m * up).sum(axis=-1) / np.linalg.norm(sight_m, axis=-1)
        lowest = min(lowest, float(sine.max(axis=1).min()))
    return math.degrees(math.asin(lowest))


def _rounded_down(angle_deg: float) -> float:
    return math.floor(angle_deg * 100) / 100
