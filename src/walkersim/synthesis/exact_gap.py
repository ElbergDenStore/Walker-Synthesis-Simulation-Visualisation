"""A gap that the exact check has found, as a simulation in which it shows, and the users of a picture of it.

An exact search has no users. Its gap is one place at one time, which evenly spread users would mostly miss.
So the simulation has a single user, at that place, and two time steps: the start and the time of the gap. In
a picture, other users around it show what is covered.
"""

import math

import numpy as np

from walkersim.config.simulation import ConstellationConfig, SimulationConfig, UserConfig
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement
from walkersim.geometry.plane_spacing import latitude_nearest_equator_deg
from walkersim.synthesis.evaluation import Rejection
from walkersim.synthesis.smallest.found_design import as_found
from walkersim.synthesis.smallest.layouts import FreeStar
from walkersim.users import Users, spiral_users

AROUND_THE_EARTH = (-180.0, 180.0)
LONGEST_STEP_s = 86_400.0
"""The longest that `SimulationConfig.sample_time_s` takes."""


def constellation_of_design(design: Design, zone: ZoneRequirement) -> ConstellationConfig:
    """Return a design for a simulation or the viewer, with its planes where the exact check has them."""
    if isinstance(design, FreeStar):  # its planes are as far apart as it says
        return as_found(design, 0.0).constellation()
    is_star = design.kind == "star"
    return ConstellationConfig(
        kind=design.kind,
        orbit_height_m=design.orbit_height_m,
        inclination_deg=design.inclination_deg,
        num_planes=design.num_planes,
        sats_per_plane=design.sats_per_plane,
        phasing=None if is_star else design.phasing,
        # Said here, so that the planes stay where they are when the simulation has another region.
        seam_latitude_deg=latitude_nearest_equator_deg(zone.latitude_range_deg) if is_star else None,
    )


def simulation_of_gap(design: Design, zone: ZoneRequirement, gap: Rejection) -> SimulationConfig:
    """Return a simulation of a design in which its gap shows."""
    duration_s, sample_time_s = steps_to(gap)
    return SimulationConfig(
        start_time_utc=zone.start_time_utc,
        duration_s=duration_s,
        sample_time_s=sample_time_s,
        min_elevation_deg=zone.min_elevation_deg,
        latitude_range_deg=(gap.latitude_deg, gap.latitude_deg),
        constellation=constellation_of_design(design, zone),
        # One random place in a region that is a single point is that point.
        users=UserConfig(kind="random", num_ues=1, longitude_range_deg=(gap.longitude_deg,) * 2),
        propagator="kepler",
        earth_frame=zone.earth_frame,
    )


def steps_to(gap: Rejection) -> tuple[float, float]:
    """Return the duration of a simulation that ends at the moment of a gap, and its time step: one step from
    the start to there, or as many as it takes if a configuration allows no step so long."""
    # It allows none below 1 ms either. A gap before that is then met to within half of it, in which a
    # satellite moves by 4 m.
    duration_s = max(gap.seconds_since_start, 1e-3)
    return duration_s, duration_s / math.ceil(duration_s / LONGEST_STEP_s)


def users_around_gap(zone: ZoneRequirement, gap: Rejection, num_users: int) -> Users:
    """Return users spread over the region, and as the last one somebody at the place of the gap."""
    around = spiral_users(zone.latitude_range_deg, AROUND_THE_EARTH, num_users)
    return Users(
        np.append(around.latitude_deg, gap.latitude_deg), np.append(around.longitude_deg, gap.longitude_deg)
    )
