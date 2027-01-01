"""Where real satellites on any kind of orbit are in view: SGP4 from their element sets, over a whole repeat.

`ground_tracks.satellites_seen` does this for round orbits only. Here the ellipse is kept. For orbits of more
than 225 minutes SGP4 includes the Sun and the Moon. Air drag is left out. What is asked is the worst moment:
how low does the highest satellite stand, at its lowest, over a repeat of the tracks? For navigation, which
takes four satellites at once, the same is asked of the fourth highest.
"""

from dataclasses import dataclass

import numpy as np

from walkersim._core import Sgp4Cpu, Sgp4MeanElements, UtcEpoch
from walkersim.constants import SPEED_OF_LIGHT_m_s
from walkersim.geodesy import geodetic_to_ecef
from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.ground_tracks import JULIAN_DATE_1970

SECONDS_PER_DAY = 86400
GRID_STEP_deg = 5.0
SEEN_FROM_deg = 10.0
"""Elevation from which a satellite counts as in view where a mean number of them is given."""
STEPS_AT_ONCE = 64


def positions_ecef(sets: ElementSets, days: np.ndarray) -> np.ndarray:
    """Return where satellites are over the turning Earth, in metres, `[time, satellite, xyz]`.

    `sets` has one element set per satellite; `days` counts from 1970-01-01 00:00 UTC.
    """
    return np.concatenate(
        [_one_satellite_ecef(sets.select(np.array([index])), days) for index in range(len(sets))], axis=1
    )


def _one_satellite_ecef(one: ElementSets, days: np.ndarray) -> np.ndarray:
    epoch_day = float(one.day[0])
    elements = Sgp4MeanElements(
        mean_motion_rad_s=float(one.mean_motion_turns_per_day[0]) * 2 * np.pi / SECONDS_PER_DAY,
        eccentricity=float(one.eccentricity[0]),
        inclination_rad=float(np.radians(one.inclination_deg[0])),
        ascending_node_rad=float(np.radians(one.node_deg[0])),
        argument_of_perigee_rad=float(np.radians(one.argument_of_perigee_deg[0])),
        mean_anomaly_rad=float(np.radians(one.mean_anomaly_deg[0])),
    )
    whole_day = np.floor(epoch_day)
    propagator = Sgp4Cpu([elements], UtcEpoch(whole_day + JULIAN_DATE_1970, epoch_day - whole_day))
    return propagator.positions_ecef((np.asarray(days) - epoch_day) * SECONDS_PER_DAY)


@dataclass(frozen=True)
class Service:
    """What users on a grid of the whole Earth get from a system over a repeat, all `[latitude, longitude]`.

    "The satellite that counts" is the highest one, or the k-th highest where k are needed at once.
    """

    latitude_deg: np.ndarray
    longitude_deg: np.ndarray
    lowest_elevation_deg: np.ndarray
    """How low the satellite that counts stands at the worst moment."""
    mean_in_view: np.ndarray
    """Satellites at `SEEN_FROM_deg` or higher, on average."""
    middle_range_m: np.ndarray
    """Distance to the satellite that counts, the median over time."""


def service_over(positions_m: np.ndarray, num_needed: int) -> Service:
    """Return the service of satellites at `[time, satellite, xyz]`, where `num_needed` are needed at once."""
    latitude_deg = np.arange(-90, 90.1, GRID_STEP_deg)
    longitude_deg = np.arange(-180, 180, GRID_STEP_deg)
    grid = np.meshgrid(latitude_deg, longitude_deg, indexing="ij")
    places_m = geodetic_to_ecef(*grid).reshape(-1, 3)
    up = _upward(*(values.ravel() for values in grid))

    num_times = len(positions_m)
    lowest = np.full(len(places_m), np.inf)
    num_in_view = np.zeros(len(places_m))
    ranges = []
    for start in range(0, num_times, STEPS_AT_ONCE):
        sine, range_m = _seen_from(places_m, up, positions_m[start : start + STEPS_AT_ONCE])
        which = np.argsort(-sine, axis=-1)[..., num_needed - 1 : num_needed]
        counts = np.take_along_axis(sine, which, axis=-1)[..., 0]
        lowest = np.minimum(lowest, counts.min(axis=0))
        num_in_view += (sine >= np.sin(np.radians(SEEN_FROM_deg))).sum(axis=(0, 2))
        ranges.append(np.take_along_axis(range_m, which, axis=-1)[..., 0].astype(np.float32))
    shape = grid[0].shape
    return Service(
        latitude_deg,
        longitude_deg,
        np.degrees(np.arcsin(lowest)).reshape(shape),
        (num_in_view / num_times).reshape(shape),
        np.median(np.concatenate(ranges), axis=0).reshape(shape),
    )


def _upward(latitude_deg: np.ndarray, longitude_deg: np.ndarray) -> np.ndarray:
    """Return the direction straight up from the ellipsoid, `[place, xyz]`."""
    latitude, longitude = np.radians(latitude_deg), np.radians(longitude_deg)
    return np.stack(
        [np.cos(latitude) * np.cos(longitude), np.cos(latitude) * np.sin(longitude), np.sin(latitude)],
        axis=-1,
    )


def _seen_from(
    places_m: np.ndarray, up: np.ndarray, positions_m: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Return the sine of the elevation and the distance in metres, both `[time, place, satellite]`."""
    to_satellite_m = positions_m[:, None, :, :] - places_m[None, :, None, :]
    range_m = np.linalg.norm(to_satellite_m, axis=-1)
    return np.einsum("tpsx,px->tps", to_satellite_m, up) / range_m, range_m


def places_served(service: Service, min_elevation_deg: float) -> np.ndarray:
    """Return where the satellite that counts never stands lower than this, `[latitude, longitude]`."""
    return service.lowest_elevation_deg >= min_elevation_deg


def share_of_earth(is_inside: np.ndarray, latitude_deg: np.ndarray) -> float:
    """Return which part of the Earth's surface a part of the grid is."""
    area = np.cos(np.radians(latitude_deg)).clip(0)[:, None] * np.ones_like(is_inside, dtype=float)
    return float((area * is_inside).sum() / area.sum())


def unevenness(service: Service) -> float:
    """Return how unlike the longitudes are at the latitudes that a system serves.

    Those are the latitudes, up to 70 degrees, that on average over their longitudes have at least half as
    many satellites in view as the best latitude. At each of them the mean number in view at the longitude
    that sees fewest is divided by that at the one that sees most, and the smallest quotient is returned. 1 is
    a service for whole bands of latitudes; 0 means that some of the band never sees a satellite. Beyond 70
    degrees all longitudes are near each other.
    """
    mean_in_view = service.mean_in_view[np.abs(service.latitude_deg) <= 70]
    of_latitude = mean_in_view.mean(axis=1)
    served = mean_in_view[of_latitude >= of_latitude.max() / 2]
    return float((served.min(axis=1) / served.max(axis=1)).min())


def delay_ms(range_m: float) -> float:
    """Return how long a signal takes for the distance, one way."""
    return 1000 * range_m / SPEED_OF_LIGHT_m_s


def loss_against_1000_km_dB(range_m: float) -> float:
    """Return how much weaker a signal arrives than from 1000 km away: 20 log10(d / 1000 km)."""
    return float(20 * np.log10(range_m / 1e6))
