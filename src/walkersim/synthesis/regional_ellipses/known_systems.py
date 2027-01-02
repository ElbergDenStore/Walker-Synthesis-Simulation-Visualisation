"""Three systems that fly or flew, and what the search says of their regions.

For each: how high its orbit, as it is known from a table of measured orbits or from a source that is named,
always keeps a satellite over its region; and how few satellites the search needs, on a track of the same
period, to keep one as high. If that is the number that the system has, the search has found it again.

The region of a system is ours: a simple box, or a place that the operator names. What its builders required
is not known here.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.ellipse_check import lowest_elevation, regular_constellation
from walkersim.exact_coverage.ellipse_pattern import Layout
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_ellipse import RepeatingEllipse
from walkersim.orbit_history.csv_table import Row, read_rows
from walkersim.synthesis.regional_ellipses.fewest import fewest_satellites
from walkersim.synthesis.regional_ellipses.orbit_kinds import PERIODS, OrbitKind, Shape
from walkersim.synthesis.regional_ellipses.questions import MOST_SATS_ON_ELLIPSES
from walkersim.synthesis.regional_ellipses.tables import design_columns, region_columns

NORTHERNMOST_deg = 270.0
"""The argument of perigee that puts the apogee at the northernmost point."""


@dataclass(frozen=True)
class RealOrbit:
    """What is known of the orbits of a system."""

    eccentricity: float
    inclination_deg: float
    apogee_longitude_deg: float
    source: str


@dataclass(frozen=True)
class RealSystem:
    """A system of satellites that follow each other evenly in time on one track."""

    name: str
    period: str
    """A key of `PERIODS`."""
    layout: Layout
    searched: Shape
    region_name: str
    latitude_range_deg: tuple[float, float]
    longitude_range_deg: tuple[float, float]
    orbit: Callable[[Path], RealOrbit]
    """Reads it from the folder of `data/real_regional/`."""


def _asbm(tables: Path) -> RealOrbit:
    """Two satellites in one plane, half a turn apart (Store norske leksikon, "Arctic Satellite Broadband
    Mission": a turn of 16 hours, 8 hours from one to the other)."""
    row = next(row for row in read_rows(tables / "ellipses_today.csv") if row["name"] == "ASBM-1")
    return RealOrbit(
        _eccentricity(float(row["perigee_km"]), float(row["apogee_km"])),
        float(row["inclination_deg"]),
        float(row["apogee_longitude_deg"]),
        "ellipses_today.csv",
    )


def _michibiki(tables: Path) -> RealOrbit:
    """Three satellites, eight hours apart (qzss.go.jp, "Quasi-Zenith Satellite Orbit"). Of the three
    inclinations and longitudes in the table, those of the middle."""
    row = next(row for row in read_rows(tables / "held_systems.csv") if row["name"] == "QZS")
    lowest_deg, highest_deg = map(float, row["inclination_deg"].split(" to "))
    return RealOrbit(
        float(row["eccentricity"]),
        (lowest_deg + highest_deg) / 2,
        float(row["track_longitudes_deg"].split()[1]),
        "held_systems.csv",
    )


def _sirius(_: Path) -> RealOrbit:
    """Three satellites, a third of a turn apart in time and planes. They are not in the tables, which hold
    orbits from 2024 on. The longitude is the middle of the region."""
    return RealOrbit(_eccentricity(24_456, 47_112), 63.3, -96.0, "Spaceflight Now, 2000-08-13 (Sirius-1)")


SYSTEMS = (
    RealSystem(
        name="ASBM",
        period="16 h",
        layout=Layout(num_planes=1, sats_per_plane=2, phasing=0),
        searched="still apogee",
        region_name="North of 65° north",
        latitude_range_deg=(65.0, 90.0),
        longitude_range_deg=(-180.0, 180.0),
        orbit=_asbm,
    ),
    RealSystem(
        name="Michibiki",
        period="24 h",
        layout=Layout(num_planes=3, sats_per_plane=1, phasing=2),
        searched="held apogee",
        region_name="Tokyo",
        latitude_range_deg=(35.7, 35.7),
        longitude_range_deg=(139.7, 139.7),
        orbit=_michibiki,
    ),
    RealSystem(
        name="Sirius",
        period="24 h",
        layout=Layout(num_planes=3, sats_per_plane=1, phasing=2),
        searched="still apogee",
        region_name="The 48 states of the US",
        latitude_range_deg=(24.5, 49.4),
        longitude_range_deg=(-124.8, -66.9),
        orbit=_sirius,
    ),
)


def known_rows(system: RealSystem, tables: Path) -> list[Row]:
    """Return two rows: the system as it flies, and the smallest that the search finds to keep as high."""
    region = Region(system.latitude_range_deg, system.longitude_range_deg, 0.0)
    track, real = PERIODS[system.period], system.orbit(tables)
    ellipse = RepeatingEllipse(track, real.eccentricity, real.inclination_deg, NORTHERNMOST_deg)
    # The apogee is a quarter turn east of the node. While the satellite goes there from the perigee, half a
    # turn, the Earth turns under it.
    first_node_deg = real.apogee_longitude_deg - 90 + 180 * track.days_per_turn
    constellation = regular_constellation(ellipse, system.layout, first_node_deg)
    lowest = lowest_elevation(constellation, region)
    as_high = replace(region, min_elevation_deg=float(math.floor(lowest.proven_deg)))
    found = fewest_satellites(OrbitKind(track, system.searched), as_high, 1, MOST_SATS_ON_ELLIPSES)
    about = region_columns(system.region_name, as_high)
    return [
        {
            "system": system.name,
            "what": "as it flies",
            "source": real.source,
            "num_sats": constellation.num_sats,
        }
        | about
        | {"walker": str(system.layout)}
        | design_columns(constellation, lowest, as_high),
        {
            "system": system.name,
            "what": "the smallest found",
            "source": "",
            "num_sats": found.design.layout.num_sats if found.design else "",
        }
        | about
        | {"walker": str(found.design.layout) if found.design else ""}
        | design_columns(
            found.design and found.design.constellation, found.design and found.design.lowest, as_high
        ),
    ]


def _eccentricity(perigee_km: float, apogee_km: float) -> float:
    """Return it from two heights above the equatorial radius: (rA - rP) / (rA + rP)."""
    return (apogee_km - perigee_km) / (apogee_km + perigee_km + 2 * EARTH_RADIUS_EQUATOR_m / 1e3)
