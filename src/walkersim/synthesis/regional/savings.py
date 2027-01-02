"""What the satellites that a regional design saves are worth: in planes, in height, and with SGP4.

Each design of `cases.csv`, `places.csv` and `outlines.csv` with fewer satellites than the band's minimum is
looked at again.

- **Planes.** The band's minimum is often a design with one satellite per plane, as the regional one is. So
  both numbers of planes are given.
- **A little higher.** The band's minimum is a staircase: over some kilometres of height it stays the same,
  and then it falls, sometimes by several satellites at once. A design may stand just below such a step. So
  the band's minimum is also given `LITTLE_HIGHER_km` above it.
- **Height.** `height_for_band_m` finds how much higher it is where the band needs no more than the regional
  design. The band's designs there need no track that repeats.
- **SGP4.** How low the highest satellite gets with more real orbits (`sgp4_flight.py`), on the first day
  and a month later, and in the other hemisphere.
"""

from walkersim.exact_coverage.region_check import Area
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.csv_table import Row
from walkersim.synthesis.regional.band_minimum import BandMinimum, BandSearch
from walkersim.synthesis.regional.sgp4_flight import LATER_DAY, lowest_elevation_deg
from walkersim.synthesis.regional.share_bound import ShareBound
from walkersim.synthesis.regional.tables import design_of, region_of, rounded_down
from walkersim.synthesis.regional.walker_search import SEARCH_CELL_deg

LITTLE_HIGHER_km = (1, 5)
FIRST_STEP_m, FINEST_STEP_m = 10e3, 1e3


def saving_row(table: str, row: dict[str, str]) -> Row:
    """Return the row of `savings.csv` for a row of another table that saves satellites."""
    design, region = design_of(row), region_of(table, row)
    search = BandSearch(region)  # goes from the greatest height downwards
    higher = {
        f"band_sats_{km}_km_higher": search.at(design.orbit_height_m + km * 1e3).num_sats
        for km in sorted(LITTLE_HIGHER_km, reverse=True)
    }
    band = search.at(design.orbit_height_m)
    enough_at_m = height_for_band_m(region, design.num_sats, design.orbit_height_m)
    above_90_m, band_above_90 = band_above_90_deg(design.track, region)
    spare_deg = {
        f"sgp4_spare_deg_{name}": lowest_elevation_deg(design, region, day, is_mirrored)
        - region.min_elevation_deg
        for name, day, is_mirrored in (
            ("day_0", 0, False),
            (f"day_{LATER_DAY}", LATER_DAY, False),
            ("mirrored", 0, True),
        )
    }
    return {
        "table": table,
        **{name: row[name] for name in ("region", "width_deg", "min_elevation_deg", "track")},
        "regional_sats": design.num_sats,
        "regional_planes": design.num_planes,
        "orbit_height_km": row["orbit_height_km"],
        "band_sats": band.num_sats,
        "band_planes": band.design.num_planes,
        **dict(reversed(higher.items())),
        "band_as_few_at_km": round(enough_at_m / 1e3, 1),
        "km_higher": round((enough_at_m - design.orbit_height_m) / 1e3),
        "band_sats_above_90_deg": band_above_90.num_sats,
        "height_above_90_deg_km": round(above_90_m / 1e3, 1),
        **{name: rounded_down(angle_deg, 2) for name, angle_deg in spare_deg.items()},
    }


def height_for_band_m(region: Area, num_sats: int, from_height_m: float) -> float:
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


def band_above_90_deg(track: RepeatingTrack, region: Area) -> tuple[float, BandMinimum]:
    """Return a height of the track for an inclination above 90 degrees, and the band's minimum there. It is
    the inclination where the lower bound is smallest."""
    best_deg = ShareBound(track, region).best_inclination_deg(90, 180)
    height_m = track.orbit_height_m(round(best_deg / SEARCH_CELL_deg) * SEARCH_CELL_deg)
    return height_m, BandSearch(region).at(height_m)
