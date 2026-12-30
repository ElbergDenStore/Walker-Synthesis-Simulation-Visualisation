"""Satellite orbits and positions over time, computed in C++.

    orbits = walker_delta_orbits(1000e3, 75.0, num_planes=4, sats_per_plane=13, phasing=2)
    propagator = kepler_propagator(orbits, epoch=datetime(2025, 6, 1, 12, tzinfo=UTC))
    positions_m = propagator.positions_ecef(np.arange(0, 86400, 60))  # [time, satellite, xyz]

Times are seconds since the epoch, the moment for which the orbits are given. Satellites are numbered plane
by plane: satellite `plane * sats_per_plane + slot`, both counted from 0.
"""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from walkersim import _core
from walkersim._core import CircularOrbit, KeplerCpu, UtcEpoch
from walkersim.constants import J2000_JULIAN_DATE


def walker_delta_orbits(
    orbit_height_m: float, inclination_deg: float, num_planes: int, sats_per_plane: int, phasing: int
) -> list[CircularOrbit]:
    """Return the orbit of every satellite of a Walker Delta, with ascending nodes over 360 degrees."""
    return _core.walker_delta_orbits(
        _core.WalkerDelta(orbit_height_m, inclination_deg, num_planes, sats_per_plane, phasing)
    )


def walker_star_orbits(
    orbit_height_m: float,
    inclination_deg: float,
    num_planes: int,
    sats_per_plane: int,
    min_elevation_deg: float,
    min_latitude_deg: float,
) -> list[CircularOrbit]:
    """Return the orbit of every satellite of a Walker Star, with ascending nodes over about 180 degrees.

    The elevation limit and the latitude at which the coverage must close set how much closer the first and
    the last plane are than the others, because those two move in opposite directions.
    """
    return _core.walker_star_orbits(
        _core.WalkerStar(
            orbit_height_m, inclination_deg, num_planes, sats_per_plane, min_elevation_deg, min_latitude_deg
        )
    )


def kepler_propagator(
    orbits: Sequence[CircularOrbit], epoch: datetime, earth_frame: str = "toolbox"
) -> KeplerCpu:
    """Return a propagator for two-body motion.

    `earth_frame` says how inertial positions become Earth-fixed (`EarthFrameModel` in earth_frame.hpp):
    `toolbox` with precession and nutation, as MATLAB's Satellite Communications Toolbox does it, or `gmst`
    with the Earth's daily turn only, as fast_walker_ecef.m does it. In 2025 the two place a satellite of the
    same orbit up to 46 km apart.
    """
    model = _core.EarthFrameModel[earth_frame]
    return KeplerCpu(orbits, _core.EarthFrame(model, utc_epoch(epoch)))


def utc_epoch(date: datetime) -> UtcEpoch:
    """Return a date as whole Julian days and the fraction of a day. The date must have a time zone."""
    if date.tzinfo is None:
        raise ValueError(f"the date {date} needs a time zone, for example tzinfo=UTC")
    since_J2000 = date - datetime(2000, 1, 1, 12, tzinfo=UTC)
    whole_days = timedelta(days=since_J2000.days)
    return UtcEpoch(J2000_JULIAN_DATE + since_J2000.days, (since_J2000 - whole_days) / timedelta(days=1))
