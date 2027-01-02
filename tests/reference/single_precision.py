"""The geometry of Constellation_simulator.m with its rounding: positions and angles in single precision.

MATLAB converts the positions of satellites and users to `single` and calculates on in `single`. The port
uses double precision (D8). Running the link on this geometry shows whether a difference from MATLAB is that
rounding or something else.
"""

import numpy as np

from walkersim.config import SimulationConfig
from walkersim.coverage import ServiceHistory
from walkersim.reference.geodesy import geodetic_to_ecef
from walkersim.simulate import propagator_from_config
from walkersim.users import Users


def service_in_single_precision(
    config: SimulationConfig, users: Users, times_s: np.ndarray
) -> ServiceHistory:
    """Return what compute_ue_row in Constellation_simulator.m does for each user, as `[ue, time]`.

    Every user must have a satellite at every time, as in the exported runs with a link.
    """
    satellites_m = propagator_from_config(config).positions_ecef(times_s).astype(np.float32)
    users_m = geodetic_to_ecef(users.latitude_deg, users.longitude_deg, np.zeros(len(users)))
    rows = [
        _row_of_user(satellites_m - user_m, latitude_rad, longitude_rad, config.min_elevation_deg)
        for user_m, latitude_rad, longitude_rad in zip(
            users_m.astype(np.float32),
            np.radians(users.latitude_deg),
            np.radians(users.longitude_deg),
            strict=True,
        )
    ]
    num_visible, serving_satellite, *angles_and_range = (
        np.stack(column) for column in zip(*rows, strict=True)
    )
    assert (num_visible > 0).all()
    return ServiceHistory(
        num_visible.astype(np.int32),
        serving_satellite.astype(np.int32),
        *(values.astype(float) for values in angles_and_range),
    )


def _row_of_user(
    to_satellites_m: np.ndarray, latitude_rad: float, longitude_rad: float, min_elevation_deg: float
) -> tuple[np.ndarray, ...]:
    """Return number visible, serving satellite, slant range, elevation and azimuth at each time."""
    sin_lat, cos_lat = np.sin(latitude_rad), np.cos(latitude_rad)
    sin_lon, cos_lon = np.sin(longitude_rad), np.cos(longitude_rad)
    east_north_up = np.array(
        [
            [-sin_lon, cos_lon, 0],
            [-sin_lat * cos_lon, -sin_lat * sin_lon, cos_lat],
            [cos_lat * cos_lon, cos_lat * sin_lon, sin_lat],
        ],
        dtype=np.float32,
    )
    east, north, up = np.moveaxis(to_satellites_m @ east_north_up.T, -1, 0)
    slant_range_m = np.sqrt(east**2 + north**2 + up**2)
    elevation_deg = np.degrees(np.arcsin(up / slant_range_m))
    azimuth_deg = np.degrees(np.arctan2(east, north))
    azimuth_deg = np.where(azimuth_deg < 0, azimuth_deg + np.float32(360), azimuth_deg)

    is_visible = elevation_deg >= min_elevation_deg
    nearest = np.where(is_visible, slant_range_m, np.inf).argmin(axis=1)
    at_nearest = (np.arange(len(nearest)), nearest)
    return (
        is_visible.sum(axis=1),
        nearest,
        slant_range_m[at_nearest],
        elevation_deg[at_nearest],
        azimuth_deg[at_nearest],
    )
