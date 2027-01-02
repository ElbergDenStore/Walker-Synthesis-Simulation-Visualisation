"""The answers as rows of the tables in `data/regional_ellipses/`, and back."""

import math
from collections.abc import Mapping

from walkersim.angle_text import full_angle
from walkersim.exact_coverage.ellipse_check import EllipseConstellation, LowestElevation
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_ellipse import RepeatingEllipse
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.csv_table import Row
from walkersim.synthesis.regional_ellipses.cost import cost_of
from walkersim.synthesis.regional_ellipses.flown import fly_with_sgp4

NO_DESIGN = ""


def region_columns(name: str, region: Region) -> Row:
    """Return the columns that say what is to be served."""
    south_deg, north_deg = region.latitude_range_deg
    west_deg, east_deg = region.longitude_range_deg
    return {
        "region": name,
        "south_deg": south_deg,
        "north_deg": north_deg,
        "west_deg": west_deg,
        "east_deg": east_deg,
        "min_elevation_deg": region.min_elevation_deg,
    }


def region_of(row: Mapping[str, str]) -> Region:
    """Return the region of a row that was read from a table."""
    south, north, west, east, elevation = (
        float(row[name]) for name in ("south_deg", "north_deg", "west_deg", "east_deg", "min_elevation_deg")
    )
    return Region((south, north), (west, east), elevation)


DESIGN_COLUMNS = (
    *("turns", "days", "eccentricity", "inclination_deg", "argument_of_perigee_deg"),
    *("perigee_km", "apogee_km", "apogee_turns_deg_per_year", "nodes_deg", "mean_anomalies_deg"),
    *("repeats_after_deg", "always_above_deg"),
    *("nearest_km", "farthest_km", "delay_ms", "extra_loss_dB", "fastest_deg_per_min"),
    *("serving_pct", "in_view_pct"),
    *(
        "sgp4_first_deg",
        "sgp4_month_deg",
        "sgp4_year_deg",
        "sgp4_lowest_height_km",
        "sgp4_lost_day",
        "sgp4_first_gap_day",
    ),
)
"""Of a constellation: its orbits, its costs, and what SGP4 says of it. `data/regional_ellipses/README.md`
explains them."""


def design_columns(
    constellation: EllipseConstellation | None, lowest: LowestElevation | None, region: Region
) -> Row:
    """Return the columns of a design, all empty without one."""
    if constellation is None or lowest is None:
        return dict.fromkeys(DESIGN_COLUMNS, NO_DESIGN)
    ellipse = constellation.ellipse
    cost = cost_of(constellation, region)
    alone = fly_with_sgp4(constellation, region)
    values = (
        ellipse.track.turns,
        ellipse.track.days,
        ellipse.eccentricity,
        ellipse.inclination_deg,
        ellipse.argument_of_perigee_deg,
        round(ellipse.perigee_height_m / 1e3),
        round(ellipse.apogee_height_m / 1e3),
        round(ellipse.apogee_drift_deg_per_year, 2) if ellipse.eccentricity else NO_DESIGN,
        _listed(constellation.nodes_deg),
        _listed(constellation.mean_anomalies_deg),
        constellation.repeats_after_deg,
        math.floor(lowest.proven_deg * 100) / 100,
        round(cost.nearest_km),
        round(cost.farthest_km),
        round(cost.delay_ms, 1),
        round(cost.extra_loss_dB, 1),
        round(cost.fastest_deg_per_min, 3),
        round(100 * cost.serving_share, 1),
        round(100 * cost.in_view_share, 1),
        round(alone.at_first_deg, 2),
        round(alone.after_month_deg, 2),
        round(alone.after_year_deg, 2),
        round(alone.lowest_height_km),
        NO_DESIGN if alone.lost_day is None else alone.lost_day,
        NO_DESIGN if alone.first_gap_day is None else alone.first_gap_day,
    )
    return dict(zip(DESIGN_COLUMNS, values, strict=True))


def constellation_of(row: Mapping[str, str]) -> EllipseConstellation:
    """Return the satellites of a row that was read from a table."""
    ellipse = RepeatingEllipse(
        RepeatingTrack(int(row["turns"]), int(row["days"])),
        *(float(row[name]) for name in ("eccentricity", "inclination_deg", "argument_of_perigee_deg")),
    )
    nodes, anomalies = (tuple(map(float, row[name].split())) for name in ("nodes_deg", "mean_anomalies_deg"))
    return EllipseConstellation(ellipse, nodes, anomalies, float(row["repeats_after_deg"]))


def _listed(angles_deg: tuple[float, ...]) -> str:
    """Return the angles in one cell, without rounding them."""
    return " ".join(map(full_angle, angles_deg))
