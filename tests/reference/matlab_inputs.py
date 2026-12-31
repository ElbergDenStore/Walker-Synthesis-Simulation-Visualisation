"""What the MATLAB code fed into the formulas where the package does something else (decision D35).

The package computes what is right. To compare it with MATLAB's results, a reference test hands it the inputs
from this module instead. docs/deviations.md lists each difference and its effect.
"""

import math
from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime

import numpy as np
from walkersim._core import CircularOrbit, KeplerCpu, Propagator, UniformRotation

from walkersim import coverage, propagation
from walkersim.config import ExcludedBox, SimulationConfig, load_preset
from walkersim.constants import J2000_JULIAN_DATE
from walkersim.geometry.plane_spacing import coverage_half_angle, street_half_width
from walkersim.numerics import linspace
from walkersim.propagation import walker_star_orbits_with_seam
from walkersim.synthesis.analytical import WalkerStarDesign, design_walker_star
from walkersim.users import Users
from walkersim.users.equal_area import equal_area_rows

CANADA = (
    ExcludedBox(latitude_range_deg=(-90, 75), longitude_range_deg=(-180, -55)),
    ExcludedBox(latitude_range_deg=(75, 90), longitude_range_deg=(-180, -75)),
)
"""Where generate_population_ues.m places no users, whatever the region."""

DEFAULT_LINKS = {
    "ku": {"frequency_Hz": 12e9, "bandwidth_Hz": 50e6, "target_PFD_dBW_m2_MHz": -115.0}
    | {"rx_gain_dBi": 33.0, "noise_figure_dB": 5.0},
    "ka": {"frequency_Hz": 20e9, "bandwidth_Hz": 50e6, "target_PFD_dBW_m2_MHz": -115.0}
    | {"rx_gain_dBi": 36.0, "noise_figure_dB": 5.0},
    "fr1": {"frequency_Hz": 2.2e9, "bandwidth_Hz": 180e3, "target_PFD_dBW_m2_MHz": -116.0}
    | {"rx_gain_dBi": 3.0, "noise_figure_dB": 7.0},
}


def earth_rotation(epoch: datetime) -> UniformRotation:
    """Return the rotation of the Earth in fast_walker_ecef.m: the package's model with two other numbers.

    The angle at the epoch is the linear part of the formula for Greenwich mean sidereal time of 1982,
    counted from the equinox, and so 0.33 degrees more in 2025 than the Earth rotation angle. The rate is
    the usual rounded one. It is lower than the rate in the formula by 8.5e-12 rad/s, so the same instant
    counted from epochs a day apart gives positions about 5 m apart.
    """
    date = propagation.utc_epoch(epoch)
    days_since_J2000 = (date.julian_day - J2000_JULIAN_DATE) + date.day_fraction
    sidereal_time_deg = math.fmod(280.46061837 + 360.98564736629 * days_since_J2000, 360)
    return UniformRotation(math.radians(sidereal_time_deg), 7.2921150e-5)


def create_propagator(
    name: str, orbits: Sequence[CircularOrbit], epoch: datetime, earth_frame: str
) -> Propagator:
    """Do what `walkersim.propagation.create_propagator` does, but turn the Earth as MATLAB's backends do.

    For `equator_of_date` that is `earth_rotation`, for `iau_2006` it is what the package does.
    """
    if earth_frame == "equator_of_date":
        assert name == "kepler"
        return KeplerCpu(orbits, earth_rotation(epoch))
    return propagation.create_propagator(name, orbits, epoch, earth_frame)


def walker_star_design(
    orbit_height_m: float, min_latitude_deg: float, min_elevation_deg: float, inclination_deg: float = 90.0
) -> WalkerStarDesign | None:
    """Design as calculate_walker_star.m, whose search starts one satellite per plane too high."""
    gamma = coverage_half_angle(
        orbit_height_m, math.radians(min_latitude_deg), math.radians(min_elevation_deg)
    )
    return design_walker_star(
        orbit_height_m,
        min_latitude_deg,
        min_elevation_deg,
        inclination_deg,
        plane_spacing="linearised",
        min_sats_per_plane=math.ceil(math.pi / gamma) + 1,
    )


def seam_ratio(
    orbit_height_m: float, sats_per_plane: int, min_latitude_deg: float, min_elevation_deg: float
) -> float:
    """Return 2 gamma_street / (gamma_street + gamma), whatever the inclination and the latitude.

    This is how generate_walker_star_scenario.m and fast_walker_ecef.m place the planes.
    """
    gamma = coverage_half_angle(
        orbit_height_m, math.radians(min_latitude_deg), math.radians(min_elevation_deg)
    )
    gamma_street = street_half_width(gamma, sats_per_plane)
    return 2 * gamma_street / (gamma_street + gamma)


def walker_star_orbits(
    orbit_height_m: float,
    inclination_deg: float,
    num_planes: int,
    sats_per_plane: int,
    min_latitude_deg: float,
    min_elevation_deg: float,
) -> list:
    """Return a Walker Star with MATLAB's `seam_ratio`."""
    ratio = seam_ratio(orbit_height_m, sats_per_plane, min_latitude_deg, min_elevation_deg)
    return walker_star_orbits_with_seam(orbit_height_m, inclination_deg, num_planes, sats_per_plane, ratio)


def with_matlab_seam(config: SimulationConfig, seam_latitude_deg: float) -> SimulationConfig:
    """Return `config` with the seam ratio that MATLAB computed for a latitude; a delta stays as it is."""
    constellation = config.constellation
    if constellation.kind == "delta":
        return config
    ratio = seam_ratio(
        constellation.orbit_height_m,
        constellation.sats_per_plane,
        seam_latitude_deg,
        config.min_elevation_deg,
    )
    return replace(config, constellation=replace(constellation, seam_latitude_deg=None, seam_ratio=ratio))


def equal_area_users(
    latitude_range_deg: tuple[float, float], longitude_range_deg: tuple[float, float], num_ues: int
) -> Users:
    """Return the users of generate_equal_area_ues.m.

    Around the whole Earth, the first and the last user of its rows stand at the same place.
    """
    row_latitudes_deg, ues_per_row = equal_area_rows(latitude_range_deg, longitude_range_deg, num_ues)
    west_deg, east_deg = min(longitude_range_deg), max(longitude_range_deg)
    middle_deg = np.array([(west_deg + east_deg) / 2])
    rows = [
        middle_deg if count == 1 else linspace(west_deg, east_deg, count)
        for count in ues_per_row
        if count > 0
    ]
    return Users(np.repeat(row_latitudes_deg, ues_per_row), np.concatenate(rows))


def time_grid(duration_s: float, sample_time_s: float, include_stop_time: bool = False) -> np.ndarray:
    """Return the time steps of the toolbox backend, which always ends with the stop time.

    If the duration is not a whole number of samples, its last step is shorter than the others. It stands in
    for `walkersim.coverage.time_grid`, whose last argument asks for the same and is not needed here.
    """
    times_s = coverage.time_grid(duration_s, sample_time_s)
    return times_s if times_s[-1] == duration_s else np.append(times_s, duration_s)


def default_config(kind: str, band: str) -> SimulationConfig:
    """Return default_config(1000, "walker<kind>", "medium", "short", band): 69 users for one hour.

    Its constellation is the best one for 1030 km, at every orbit height.
    """
    preset = load_preset(f"default_walker_{kind}")
    constellation = preset.constellation
    if kind == "delta":
        constellation = replace(constellation, inclination_deg=70 + 62 * 10 / 110)
    config = replace(
        preset,
        duration_s=3599,
        constellation=constellation,
        users=replace(preset.users, num_ues=69, longitude_range_deg=(-60, 30)),
        link=replace(preset.link, **DEFAULT_LINKS[band]),
    )
    return with_matlab_seam(config, config.latitude_range_deg[0])
