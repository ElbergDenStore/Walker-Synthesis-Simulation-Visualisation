"""Satellite orbits and positions over time, computed in C++.

    orbits = walker_delta_orbits(1000e3, 75.0, num_planes=4, sats_per_plane=13, phasing=2)
    propagator = create_propagator("kepler", orbits, epoch=datetime(2025, 6, 1, 12, tzinfo=UTC))
    positions_m = propagator.positions_ecef(np.arange(0, 86400, 60))  # [time, satellite, xyz]

Times are seconds since the epoch, the moment for which the orbits are given. Satellites are numbered plane
by plane: satellite `plane * sats_per_plane + slot`, both counted from 0. The formulas are written out in
`walkersim.reference.walker_elements` and `walkersim.reference.kepler`.

A propagator is chosen by its name in `PROPAGATORS`. What a new one needs is in docs/conventions.md, "Adding a
propagator backend".
"""

from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime, timedelta

import numpy as np

from walkersim import _core
from walkersim._core import CircularOrbit, Iau2006, KeplerCpu, Propagator, Sgp4Cpu, UniformRotation, UtcEpoch
from walkersim.constants import J2000_JULIAN_DATE
from walkersim.geometry.plane_spacing import designed_seam_ratio


def walker_delta_orbits(
    orbit_height_m: float, inclination_deg: float, num_planes: int, sats_per_plane: int, phasing: int
) -> list[CircularOrbit]:
    """Return the orbit of every satellite of a Walker Delta, with ascending nodes over 360 degrees.

    `phasing` is Walker's F: from one plane to the next, satellites are F * 360/T degrees further along their
    orbit, with T the total number of satellites.
    """
    return _core.walker_delta_orbits(
        _core.WalkerDelta(orbit_height_m, inclination_deg, num_planes, sats_per_plane, phasing)
    )


def walker_star_orbits(
    orbit_height_m: float,
    inclination_deg: float,
    num_planes: int,
    sats_per_plane: int,
    min_latitude_deg: float,
    min_elevation_deg: float,
) -> list[CircularOrbit]:
    """Return the orbit of every satellite of a Walker Star, with ascending nodes over about 180 degrees.

    The first and the last plane move in opposite directions and must be closer than the others. How much
    closer follows from the lowest latitude to cover and the lowest elevation that serves, by the same rule
    as in the design of a Walker Star (`designed_seam_ratio` in geometry/plane_spacing.py).
    """
    seam_ratio = designed_seam_ratio(
        orbit_height_m, inclination_deg, sats_per_plane, min_latitude_deg, min_elevation_deg
    )
    return walker_star_orbits_with_seam(
        orbit_height_m, inclination_deg, num_planes, sats_per_plane, seam_ratio
    )


def walker_star_orbits_with_seam(
    orbit_height_m: float, inclination_deg: float, num_planes: int, sats_per_plane: int, seam_ratio: float
) -> list[CircularOrbit]:
    """Return the orbits of a Walker Star whose plane spacing at the seam is known.

    `seam_ratio` is that spacing divided by the one between the other planes; Iridium has 22 / 31.6.
    """
    return _core.walker_star_orbits(
        _core.WalkerStar(orbit_height_m, inclination_deg, num_planes, sats_per_plane, seam_ratio)
    )


EARTH_FRAMES: Mapping[str, Callable[[UtcEpoch], UniformRotation | Iau2006]] = {
    "equator_of_date": _core.equator_of_date,
    "iau_2006": Iau2006,
}
"""The inertial axes in which orbits can be given, and how the Earth turns in them (earth_frame.hpp). The
names are those of `EarthFrameName` in the configuration.

- `equator_of_date`, the default: the Earth's own equator and axis at the epoch. The Earth turns about that
  axis at its true rate. This is what the inclination of a designed or launched constellation means: 90
  degrees passes over the poles, whatever the year. The small motion of the axis after the epoch is left
  out; it takes a satellite 2 m off in a day on average, and less than 60 m in 16 days.
- `iau_2006`: axes fixed to the stars, in practice the equator and equinox of the year 2000, for orbits that
  are really given in them. The Earth's axis moves in them by precession and nutation, and by 2025 it has
  moved 0.14 degrees, so an orbit of 90 degrees misses the poles by up to that much."""


def earth_frame_at(epoch: datetime, name: str) -> UniformRotation | Iau2006:
    """Return the Earth frame called `name` in `EARTH_FRAMES` for orbits that hold at `epoch`."""
    if name not in EARTH_FRAMES:
        raise ValueError(f"unknown Earth frame {name!r}, known are: {', '.join(EARTH_FRAMES)}")
    return EARTH_FRAMES[name](utc_epoch(epoch))


def kepler_propagator(
    orbits: Sequence[CircularOrbit], epoch: datetime, earth_frame: str = "equator_of_date"
) -> KeplerCpu:
    """Return a propagator for two-body motion. `earth_frame` is a name in `EARTH_FRAMES`."""
    return KeplerCpu(orbits, earth_frame_at(epoch, earth_frame))


def sgp4_propagator(
    orbits: Sequence[CircularOrbit], epoch: datetime, earth_frame: str = "equator_of_date"
) -> Sgp4Cpu:
    """Return an SGP4 propagator for designed orbits, without air drag.

    SGP4 adds what the flattened Earth does to an orbit: it slowly turns the orbital plane and makes the
    height vary within each orbit. The orbits are read as mean elements (`sgp4_mean_elements` in
    sgp4_mean_elements.hpp). The height then differs from the designed one: at 1000 km and 75 degrees by -7
    to +7 km, and by +1.2 km on average.

    `earth_frame` is a name in `EARTH_FRAMES` and says in which axes the orbits are given. SGP4 has axes of
    its own, also about the Earth's axis of the day, and its own angle of the Earth's rotation. The orbits
    are turned into them, so that on average they lie over the Earth as those of `kepler_propagator` do. A
    satellite does not start at quite the same place, because of the variation within an orbit: the point
    below it is up to 14 km away at the epoch, for orbits between 500 and 1500 km.
    """
    start = utc_epoch(epoch)
    return Sgp4Cpu(_core.sgp4_mean_elements(orbits, start, earth_frame_at(epoch, earth_frame)), start)


def sgp4_propagator_from_tle(lines: Sequence[str], epoch: datetime) -> Sgp4Cpu:
    """Return an SGP4 propagator for published satellites, given the lines of a two-line element file.

    Lines with satellite names are skipped. Each element holds at the date written in it. `epoch` is where
    the seconds start, and should be within a few days of those dates: the error grows by 1 to 3 km a day.
    """
    element_lines = [line.rstrip() for line in lines if line.startswith(("1 ", "2 "))]
    # Line 1 and line 2 of each satellite follow each other.
    first_and_second = zip(element_lines[::2], element_lines[1::2], strict=True)
    elements = [_core.TwoLineElement(line1, line2) for line1, line2 in first_and_second]
    return Sgp4Cpu(elements, utc_epoch(epoch))


PROPAGATORS: Mapping[str, Callable[[Sequence[CircularOrbit], datetime, str], Propagator]] = {
    "kepler": kepler_propagator,
    "sgp4": sgp4_propagator,
}
"""The function that creates each propagator. The names are those of `PropagatorName` in the configuration."""


def create_propagator(
    name: str, orbits: Sequence[CircularOrbit], epoch: datetime, earth_frame: str = "equator_of_date"
) -> Propagator:
    """Return the propagator called `name` in `PROPAGATORS`, for orbits that hold at `epoch`.

    `earth_frame` is a name in `EARTH_FRAMES`: the inertial axes in which the orbits are given. An unknown
    name, or an Earth frame that the propagator cannot use, raises ValueError.
    """
    if name not in PROPAGATORS:
        raise ValueError(f"unknown propagator {name!r}, known are: {', '.join(PROPAGATORS)}")
    return PROPAGATORS[name](orbits, epoch, earth_frame)


def velocities_ecef(propagator: Propagator, seconds_since_epoch: np.ndarray) -> np.ndarray:
    """Return Earth-fixed velocities `[time, satellite, xyz]` in m/s: how fast the Earth-fixed position
    changes.

    From the positions half a second before and after, so every propagator has them.
    """
    return _core.velocities_ecef(propagator, seconds_since_epoch)


def utc_epoch(date: datetime) -> UtcEpoch:
    """Return a date as whole Julian days and the fraction of a day. The date must have a time zone."""
    if date.tzinfo is None:
        raise ValueError(f"the date {date} needs a time zone, for example tzinfo=UTC")
    since_J2000 = date - datetime(2000, 1, 1, 12, tzinfo=UTC)
    whole_days = timedelta(days=since_J2000.days)
    return UtcEpoch(J2000_JULIAN_DATE + since_J2000.days, (since_J2000 - whole_days) / timedelta(days=1))
