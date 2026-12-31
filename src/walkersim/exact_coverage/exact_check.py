"""Does a design cover a latitude zone at all times? The exact check of one design.

    design = Design("delta", 1000e3, 76.9, num_planes=4, sats_per_plane=14, phasing=2)
    verdict = check_exactly(design, ZoneRequirement((54.6, 83.7), 20.0))
    verdict.is_covered, verdict.lowest_margin_deg

    twice = ZoneRequirement((54.6, 83.7), 20.0, min_satellites_in_view=2)
    check_exactly(design, twice).has_gap

The proof is in `worst_point.py`. It holds for circular two-body orbits and a band of latitudes, and it asks
for a number of satellites in view, nothing more. It does not apply with SGP4, nor with a backhaul: ground
stations stand at fixed longitudes, so the Earth's rotation then matters (decision D45). The orbits are given
about the Earth's own axis (`equator_of_date`) or, as in the published paper, in the axes of the year 2000
(`iau_2006`), against which the Earth's axis is tilted by 0.14 degrees in 2025. With the first, a verdict
holds for all time, because that frame keeps the axis where it is at the start; with the second, for a year.

The third verdict is `is_undecided`: neither a proof nor a gap, but the two bounds between which the lowest
margin lies. It is given if the margin is 0 to within a centimetre on the ground, and if a decision would take
too long (`MAX_POINTS` in `worst_point.py`). No design of the paper's search is undecided.

A design that fails comes with a witness: a place and a time at which `simulate_coverage`, the kernel of the
grid search, also counts too few satellites.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cached_property
from math import inf, isfinite
from numbers import Integral

import numpy as np

from walkersim import _core
from walkersim._core import CircularOrbit
from walkersim.config.checks import check, check_latitudes, check_min_satellites_in_view
from walkersim.constants import EARTH_GRAVITATIONAL_PARAMETER_m3_s2, EARTH_RADIUS_EQUATOR_m
from walkersim.coverage import simulate_coverage
from walkersim.exact_coverage.margin import MarginGeometry, margin_geometry
from walkersim.exact_coverage.worst_point import Pattern, WorstPoint, find_worst_point
from walkersim.geometry.plane_spacing import latitude_nearest_equator_deg
from walkersim.propagation import earth_frame_at, kepler_propagator, walker_delta_orbits, walker_star_orbits

PAPER_FRAME = "iau_2006"
"""The axes of the published paper: orbits in the axes of the year 2000."""
EARTH_AXIS_FRAME = "equator_of_date"
"""The axes of this program: orbits about the Earth's own axis."""

DAYS_OF_VALIDITY = 365
"""How long after the start time a verdict `is_covered_for_a_year` holds."""


@dataclass(frozen=True)
class ZoneRequirement:
    """What must be covered: every point between two latitudes, at all times, by a number of satellites."""

    latitude_range_deg: tuple[float, float]
    min_elevation_deg: float
    earth_frame: str = EARTH_AXIS_FRAME
    start_time_utc: datetime = datetime(2025, 6, 1, tzinfo=UTC)
    min_satellites_in_view: int = 1
    """How many satellites must stand at or above the minimum elevation, at every place at the same time."""

    def __post_init__(self) -> None:
        check_latitudes(self)
        check(self, "min_elevation_deg", -90 <= self.min_elevation_deg <= 90, "an angle from -90 to 90")
        check_min_satellites_in_view(self)
        # At -90 degrees every satellite is in view, and a constellation of too few would seem to do.
        is_a_limit = self.min_elevation_deg > -90 or self.min_satellites_in_view == 1
        check(self, "min_elevation_deg", is_a_limit, "above -90 for more than one satellite in view")

    @cached_property
    def inertial_to_earth(self) -> np.ndarray:
        """Rotation `[3, 3]` to Earth-fixed axes at the start time."""
        return self.rotation_at(0.0)

    def rotation_at(self, seconds_since_start: float) -> np.ndarray:
        """Return the rotation `[3, 3]` to Earth-fixed axes at a time after the start."""
        frame = earth_frame_at(self.start_time_utc, self.earth_frame)
        return np.array(_core.inertial_to_ecef(frame, seconds_since_start)).reshape(3, 3)

    @cached_property
    def axis_motion_deg(self) -> float:
        """Largest angle between the Earth's axis at the start and on any day of the following year.

        0 with `equator_of_date`, which leaves this motion out.

        The third row of the rotation is the axis. It is taken once a day; the fastest nutation term has a
        period of days and moves the axis by less than 0.0001 degrees within one.
        """
        axis = self.inertial_to_earth[2]
        distances = [
            np.linalg.norm(self.rotation_at(86400.0 * day)[2] - axis) for day in range(DAYS_OF_VALIDITY + 1)
        ]
        return float(np.degrees(max(distances)))


@dataclass(frozen=True)
class Design:
    """One Walker constellation. A star closes its seam at the latitude nearest the equator."""

    kind: str
    orbit_height_m: float
    inclination_deg: float
    num_planes: int
    sats_per_plane: int
    phasing: float
    """Walker's F, a whole number for a delta. A star has none to choose, and it is ignored."""

    def __post_init__(self) -> None:
        check(self, "kind", self.kind in ("delta", "star"), "'delta' or 'star'")
        check(self, "orbit_height_m", 0 < self.orbit_height_m < inf, "a finite height above 0")
        check(self, "inclination_deg", isfinite(self.inclination_deg), "a finite angle")
        for field in ("num_planes", "sats_per_plane"):
            value = getattr(self, field)
            check(self, field, isinstance(value, Integral) and value > 0, "a whole number above 0, an int")
        if self.kind == "delta":
            check(self, "phasing", float(self.phasing).is_integer(), "a whole number for a Walker Delta")

    @property
    def orbit_radius_m(self) -> float:
        """Distance of every satellite from the Earth's centre."""
        return EARTH_RADIUS_EQUATOR_m + self.orbit_height_m

    def orbits(self, zone: ZoneRequirement) -> list[CircularOrbit]:
        """Return the orbit of every satellite, as the grid search makes them."""
        if self.kind == "star":
            return walker_star_orbits(
                self.orbit_height_m,
                self.inclination_deg,
                self.num_planes,
                self.sats_per_plane,
                min_latitude_deg=latitude_nearest_equator_deg(zone.latitude_range_deg),
                min_elevation_deg=zone.min_elevation_deg,
            )
        return walker_delta_orbits(
            self.orbit_height_m, self.inclination_deg, self.num_planes, self.sats_per_plane, int(self.phasing)
        )


@dataclass(frozen=True)
class ExactVerdict:
    """The lowest margin of a design over the zone and all time, and where and when it occurs."""

    lowest_margin_deg: float
    """Central angle, see `margin.py`; negative: the angular radius of the largest uncovered cap. If k
    satellites are needed, it is the margin of the k-th highest."""
    margin_lower_bound_deg: float
    """Proven for every point and time (with the Earth's axis of the start time)."""
    allowance_deg: float
    """What the motion of the Earth's axis within a year can take away."""
    latitude_deg: float
    longitude_deg: float
    seconds_since_start: float
    """The worst place, and the first time after the start at which it is reached."""
    best_elevation_deg: float
    """Elevation of the satellite that stands highest there, or of the k-th highest if k are needed: the one
    that decides whether the place is covered."""
    num_points: int

    @property
    def is_covered(self) -> bool:
        """Whether every point is proven covered at all times, with the axis of the start time."""
        return self.margin_lower_bound_deg >= 0

    @property
    def is_covered_for_a_year(self) -> bool:
        """Whether that also holds for every start and duration within a year of the start time."""
        return self.margin_lower_bound_deg >= self.allowance_deg

    @property
    def has_gap(self) -> bool:
        """Whether an uncovered point was found."""
        return self.lowest_margin_deg < 0

    @property
    def is_undecided(self) -> bool:
        """Whether the lowest margin is only known to lie between the bound and the margin found, with 0
        between them."""
        return not (self.is_covered or self.has_gap)


def check_exactly(design: Design, zone: ZoneRequirement, tolerance_deg: float = 1e-3) -> ExactVerdict:
    """Return the lowest margin of a design to within `tolerance_deg`, or closer if its sign needs it."""
    worst = _search(design, zone, tolerance_deg, stop_at_gap=False)
    if worst.lower_bound < 0 <= worst.margin:
        worst = _search(design, zone, tolerance_deg, stop_at_gap=True)
    return _verdict(design, zone, worst)


def find_gap(design: Design, zone: ZoneRequirement, tolerance_deg: float = 1e-3) -> ExactVerdict:
    """Return the same verdict on a design that covers, and on one with a gap only the first gap met.

    That takes a fraction of a millisecond for most designs that are too small. A verdict with a gap says
    nothing about the lowest margin, except that it is as low or lower.
    """
    return _verdict(design, zone, _search(design, zone, tolerance_deg, stop_at_gap=True))


def is_confirmed_by_simulation(design: Design, zone: ZoneRequirement, verdict: ExactVerdict) -> bool:
    """Return whether the kernel of the grid search also counts too few satellites at the place of a
    verdict."""
    propagator = kepler_propagator(design.orbits(zone), zone.start_time_utc, zone.earth_frame)
    coverage = simulate_coverage(
        propagator,
        np.array([verdict.latitude_deg]),
        np.array([verdict.longitude_deg]),
        np.array([verdict.seconds_since_start]),
        zone.min_elevation_deg,
        num_threads=1,
    )
    return int(coverage.min_visible_satellites[0]) < zone.min_satellites_in_view


def mean_motion_rad_s(orbit_radius_m: float) -> float:
    """Return the angular rate on a circular orbit (Kepler's third law)."""
    return float(np.sqrt(EARTH_GRAVITATIONAL_PARAMETER_m3_s2 / orbit_radius_m**3))


def longitudes_to_search(design: Design, zone: ZoneRequirement) -> tuple[float, float]:
    """Return the longitudes that stand for all others, in radians.

    A delta about the Earth's own axis looks the same after a turn by one plane spacing and a change of phase.
    """
    is_symmetric = design.kind == "delta" and zone.earth_frame == EARTH_AXIS_FRAME
    return 0.0, 2 * np.pi / (design.num_planes if is_symmetric else 1)


def _search(design: Design, zone: ZoneRequirement, tolerance_deg: float, stop_at_gap: bool) -> WorstPoint:
    south_deg, north_deg = zone.latitude_range_deg
    return find_worst_point(
        Pattern(design.orbits(zone), zone.inertial_to_earth),
        _geometry(design, zone),
        latitude_range=(np.radians(south_deg), np.radians(north_deg)),
        longitude_range=longitudes_to_search(design, zone),
        phase_range=(0.0, 2 * np.pi / design.sats_per_plane),
        tolerance=np.radians(tolerance_deg),
        stop_at_gap=stop_at_gap,
        min_satellites_in_view=zone.min_satellites_in_view,
    )


def _geometry(design: Design, zone: ZoneRequirement) -> MarginGeometry:
    return margin_geometry(design.orbit_radius_m, zone.min_elevation_deg, zone.latitude_range_deg)


def _verdict(design: Design, zone: ZoneRequirement, worst: WorstPoint) -> ExactVerdict:
    """Express a worst point as a place on the turning Earth and a time."""
    seconds = worst.phase / mean_motion_rad_s(design.orbit_radius_m)
    longitude_rad = worst.longitude + _turn_of_the_earth(zone, seconds)
    return ExactVerdict(
        lowest_margin_deg=float(np.degrees(worst.margin)),
        margin_lower_bound_deg=float(np.degrees(worst.lower_bound)),
        # Tilting the axis moves the points and their verticals together, which is as if the satellites moved.
        allowance_deg=_geometry(design, zone).rate_per_orbit_angle * zone.axis_motion_deg,
        # The clip undoes the rounding of radians, so that a place on an edge of the zone lies in the zone.
        latitude_deg=float(np.clip(np.degrees(worst.latitude), *zone.latitude_range_deg)),
        longitude_deg=float((np.degrees(longitude_rad) + 180) % 360 - 180),
        seconds_since_start=seconds,
        best_elevation_deg=float(np.degrees(worst.elevation)),
        num_points=worst.num_points,
    )


def _turn_of_the_earth(zone: ZoneRequirement, seconds: float) -> float:
    """Return by how much the longitude of a point at rest among the orbits changes, in radians."""
    # Within the first orbit the axis moves by less than 1e-6 degrees, so this is a turn about the third axis.
    turn = zone.rotation_at(seconds) @ zone.inertial_to_earth.T
    return float(np.arctan2(turn[1, 0], turn[0, 0]))
