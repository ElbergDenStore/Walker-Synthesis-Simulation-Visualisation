"""The wanted signal of each user and its interference: the readable twin of src/core/beam_signals.cpp.

Written as loops over users, times, satellites and beams, the way the model is thought of. It is slow.
"""

import numpy as np

from walkersim.config import LinkConfig
from walkersim.coverage import NO_SATELLITE
from walkersim.link.beams import NO_BEAM, BeamGrid
from walkersim.link.result_types import BeamSignals
from walkersim.reference.beam_gain import (
    EIRP_density_mW_Hz,
    beams_on_channel_of,
    co_channel_EIRP_density_mW_Hz,
    nearest_beam,
)
from walkersim.reference.geodesy import geodetic_to_ecef
from walkersim.reference.receive_antenna import dish_relative_gain, flat_array_relative_gain
from walkersim.reference.satellite_frame import direction_to_user


def beam_signals(
    positions_m: np.ndarray,
    velocities_m_s: np.ndarray,
    beam_grid: BeamGrid,
    link: LinkConfig,
    latitude_deg: np.ndarray,
    longitude_deg: np.ndarray,
    serving_satellite: np.ndarray,
) -> BeamSignals:
    """Return the signals for every user and time `[ue, time]`.

    `positions_m` and `velocities_m_s` are Earth-fixed, `[time, satellite, xyz]`.
    """
    shape = serving_satellite.shape
    signals = BeamSignals(np.full(shape, NO_BEAM, np.int32), np.full(shape, np.nan), np.full(shape, np.nan))
    users_m = geodetic_to_ecef(latitude_deg, longitude_deg, np.zeros(len(latitude_deg)))
    for ue, time in np.argwhere(serving_satellite != NO_SATELLITE):
        beam, carrier_mW_Hz, interference_mW_Hz = _signal_of_one_user(
            positions_m[time],
            velocities_m_s[time],
            beam_grid,
            link,
            users_m[ue],
            local_axes(latitude_deg[ue], longitude_deg[ue]),
            serving_satellite[ue, time],
        )
        signals.serving_beam[ue, time] = beam
        with np.errstate(divide="ignore"):  # no interference is minus infinity dB
            signals.carrier_EIRP_density_dBm_Hz[ue, time] = 10 * np.log10(carrier_mW_Hz)
            signals.interference_EIRP_density_dBm_Hz[ue, time] = 10 * np.log10(interference_mW_Hz)
    return signals


def _signal_of_one_user(
    positions_m: np.ndarray,
    velocities_m_s: np.ndarray,
    beam_grid: BeamGrid,
    link: LinkConfig,
    user_m: np.ndarray,
    east_north_up: np.ndarray,
    serving: int,
) -> tuple[int, float, float]:
    """Return serving beam, carrier and interference (mW/Hz), with satellites `[satellite, xyz]`."""
    u, v = direction_to_user(positions_m, velocities_m_s, user_m)  # [satellite]
    beam = int(nearest_beam(beam_grid, u[serving], v[serving]))
    carrier_mW_Hz = float(EIRP_density_mW_Hz(beam_grid, np.array(beam), u[serving], v[serving]))
    if link.interference == "none":
        return beam, carrier_mW_Hz, 0.0

    on_channel = beams_on_channel_of(beam_grid, beam)
    others = on_channel[on_channel != beam]
    interference_mW_Hz = float(np.sum(EIRP_density_mW_Hz(beam_grid, others, u[serving], v[serving])))
    if link.interference == "all_satellites":
        to_satellites = (positions_m - user_m) @ east_north_up.T  # [satellite, (east, north, up)]
        range_m = np.linalg.norm(to_satellites, axis=1)
        sight = to_satellites / range_m[:, None]
        rx_relative_gain = {"flat_array": flat_array_relative_gain, "dish": dish_relative_gain}[
            link.rx_antenna
        ]
        for satellite in np.flatnonzero(sight[:, 2] > 0):  # above the horizon
            if satellite == serving:
                continue
            EIRP_mW_Hz = co_channel_EIRP_density_mW_Hz(beam_grid, beam, u[satellite], v[satellite])
            path_gain = (range_m[serving] / range_m[satellite]) ** 2
            rx_gain = rx_relative_gain(link.rx_gain_dBi, sight[serving], sight[satellite])
            interference_mW_Hz += EIRP_mW_Hz * path_gain * rx_gain
    return beam, carrier_mW_Hz, link.resource_utilisation * interference_mW_Hz


def local_axes(latitude_deg: float, longitude_deg: float) -> np.ndarray:
    """Return the unit vectors east, north and up at a place on the ellipsoid, as the rows of a matrix."""
    sin_lat, cos_lat = np.sin(np.radians(latitude_deg)), np.cos(np.radians(latitude_deg))
    sin_lon, cos_lon = np.sin(np.radians(longitude_deg)), np.cos(np.radians(longitude_deg))
    return np.array(
        [
            [-sin_lon, cos_lon, 0],
            [-sin_lat * cos_lon, -sin_lat * sin_lon, cos_lat],
            [cos_lat * cos_lon, cos_lat * sin_lon, sin_lat],
        ]
    )
