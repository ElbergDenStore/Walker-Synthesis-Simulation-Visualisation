"""Which satellites each user sees, and which one serves it: the readable twin of physics/visibility.cpp.

This is the geometry of MATLAB's `Constellation_simulator` (`compute_ue_row`), which it uses for both of its
propagators.
"""

import numpy as np

from walkersim.coverage import NO_SATELLITE, CoverageGap, ServiceHistory
from walkersim.reference.geodesy import geodetic_to_ecef


def look_angles(
    satellites_m: np.ndarray,
    latitude_deg: np.ndarray,
    longitude_deg: np.ndarray,
    height_m: np.ndarray | float = 0.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return elevation (degrees), azimuth (degrees) and slant range (m), each `[ue, time, satellite]`.

    `satellites_m` are Earth-fixed positions `[time, satellite, xyz]`. The users stand on the WGS84
    ellipsoid, or `height_m` above it. The line of sight is split into its parts along the user's east, north
    and up:

        elevation = arcsin(up / range)        azimuth = arctan2(east, north), from 0 to 360 degrees

    Up is the vertical of the ellipsoid, which the geodetic latitude describes.
    """
    latitude, longitude = np.deg2rad(latitude_deg), np.deg2rad(longitude_deg)
    sin_latitude, cos_latitude = np.sin(latitude), np.cos(latitude)
    sin_longitude, cos_longitude = np.sin(longitude), np.cos(longitude)
    east_axis = np.stack([-sin_longitude, cos_longitude, np.zeros_like(longitude)], axis=-1)
    north_axis = np.stack(
        [-sin_latitude * cos_longitude, -sin_latitude * sin_longitude, cos_latitude], axis=-1
    )
    up_axis = np.stack([cos_latitude * cos_longitude, cos_latitude * sin_longitude, sin_latitude], axis=-1)

    users_m = geodetic_to_ecef(latitude_deg, longitude_deg, height_m)
    line_of_sight_m = satellites_m[None, :, :, :] - users_m[:, None, None, :]
    # Dot product (over x) of the line of sight at user u, time t, satellite s with each axis of that user.
    east_m = np.einsum("utsx,ux->uts", line_of_sight_m, east_axis)
    north_m = np.einsum("utsx,ux->uts", line_of_sight_m, north_axis)
    up_m = np.einsum("utsx,ux->uts", line_of_sight_m, up_axis)

    slant_range_m = np.sqrt(east_m**2 + north_m**2 + up_m**2)
    elevation_deg = np.rad2deg(np.arcsin(up_m / slant_range_m))
    azimuth_deg = np.rad2deg(np.arctan2(east_m, north_m))
    azimuth_deg = np.where(azimuth_deg < 0, azimuth_deg + 360, azimuth_deg)
    return elevation_deg, azimuth_deg, slant_range_m


def service_history(
    satellites_m: np.ndarray,
    latitude_deg: np.ndarray,
    longitude_deg: np.ndarray,
    min_elevation_deg: float,
    is_usable: np.ndarray | bool = True,
) -> ServiceHistory:
    """Return which satellite serves each user, from Earth-fixed positions `[time, satellite, xyz]`.

    A satellite is visible at or above the minimum elevation. The nearest visible one serves the user.
    `is_usable`, `[time, satellite]`, says which satellites can serve; the others count as not visible.
    """
    elevation_deg, azimuth_deg, slant_range_m = look_angles(satellites_m, latitude_deg, longitude_deg)
    # The visibility rule. The kernel has it in `is_visible` in physics/visibility.cpp.
    is_visible = (elevation_deg >= min_elevation_deg) & is_usable
    has_service = is_visible.any(axis=-1)
    nearest = np.where(is_visible, slant_range_m, np.inf).argmin(axis=-1)

    def of_serving_satellite(values: np.ndarray) -> np.ndarray:
        """Pick from `[ue, time, satellite]` the value of the nearest visible satellite, NaN if none."""
        value_of_nearest = np.take_along_axis(values, nearest[:, :, None], axis=-1)[:, :, 0]
        return np.where(has_service, value_of_nearest, np.nan)

    return ServiceHistory(
        num_visible=is_visible.sum(axis=-1),
        serving_satellite=np.where(has_service, nearest, NO_SATELLITE),
        slant_range_m=of_serving_satellite(slant_range_m),
        elevation_deg=of_serving_satellite(elevation_deg),
        azimuth_deg=of_serving_satellite(azimuth_deg),
    )


def first_gap(
    satellites_m: np.ndarray,
    latitude_deg: np.ndarray,
    longitude_deg: np.ndarray,
    min_elevation_deg: float,
    is_usable: np.ndarray | bool = True,
) -> CoverageGap | None:
    """Return the first gap in coverage, the twin of `find_first_gap` in src/core/first_gap.cpp.

    A user is uncovered if no usable satellite stands at or above the limit; `is_usable` is `[time,
    satellite]`. The first gap is at the earliest time step with an uncovered user. Of several users at that
    time, it is the one whose highest satellite, usable or not, stands lowest.
    """
    elevation_deg, _, _ = look_angles(satellites_m, latitude_deg, longitude_deg)
    best_elevation_deg = elevation_deg.max(axis=-1)
    is_in_view = elevation_deg >= min_elevation_deg
    is_uncovered = ~(is_in_view & is_usable).any(axis=-1)
    has_gap = is_uncovered.any(axis=0)
    if not has_gap.any():
        return None
    time_step = int(has_gap.argmax())
    ue = int(np.where(is_uncovered, best_elevation_deg, np.inf)[:, time_step].argmin())
    return CoverageGap(
        time_step, ue, float(best_elevation_deg[ue, time_step]), int(is_in_view[ue, time_step].sum())
    )
