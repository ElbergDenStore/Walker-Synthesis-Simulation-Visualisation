"""Geodetic latitude, longitude and height (WGS84) to Earth-fixed positions and back, computed in C++.

The formulas are written out in `walkersim.reference.geodesy`.
"""

import numpy as np

from walkersim import _core


def geodetic_to_ecef(
    latitude_deg: np.ndarray, longitude_deg: np.ndarray, height_m: np.ndarray | float = 0.0
) -> np.ndarray:
    """Return Earth-fixed positions in metres, `[..., xyz]`, for coordinates of any common shape."""
    geodetic = np.stack(np.broadcast_arrays(latitude_deg, longitude_deg, height_m), axis=-1)
    return _core.geodetic_to_ecef(geodetic.reshape(-1, 3)).reshape(geodetic.shape)


def ecef_to_geodetic(positions_m: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return latitude (degrees), longitude (degrees) and height (m) of positions `[..., xyz]`."""
    positions_m = np.asarray(positions_m)
    geodetic = _core.ecef_to_geodetic(positions_m.reshape(-1, 3)).reshape(positions_m.shape)
    return geodetic[..., 0], geodetic[..., 1], geodetic[..., 2]
