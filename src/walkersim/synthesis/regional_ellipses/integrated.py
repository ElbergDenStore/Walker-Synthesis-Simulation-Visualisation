"""Designs flown for a year by adding up what pulls on them, step by step, and left alone.

SGP4 leaves something out that matters here. It has the resonance with the uneven gravity of the Earth only
for orbits of one turn a day, and for two turns a day only from an eccentricity of 0.5 on (Hujsak's deep-space
part of SGP4; in Vallado's code the variable `irez`). On circles of 12 hours, and on all orbits of 16, 8 and 6
hours, SGP4 says nothing about it. So this file integrates the motion itself, with the forces of `gravity.py`.

**Steps.** Newton's equations are integrated by an eighth-order Runge-Kutta method (Dormand and Prince,
`DOP853` of SciPy). A long ellipse needs short steps near the Earth and long ones far away. So the independent
variable is not the time but s, with dt/ds = sqrt(r^3 / mu): equal steps in s then take about the same part of
a turn everywhere. Time becomes one more unknown of each satellite. That also lets satellites of different
orbits share their steps, which is what makes this fast in NumPy.

**The start.** A design is given by mean elements, without the small waves that the flattening makes within
each turn. Each satellite begins where SGP4 has it, with those waves. Then its speed is trimmed until it keeps
the time of the design over the first `TRIM_DAYS` days, as an operator would do. A hundred metres too much in
height would already let it run away by a degree or two in a year.

**How rough the days are.** Another starting date, a trim over other days, drag or sunlight change them.
Between this calculation, SGP4 and that of an independent referee, first gaps differ by days to weeks.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy.integrate import DOP853

from walkersim.constants import (
    J2000_JULIAN_DATE,
    EARTH_GRAVITATIONAL_PARAMETER_m3_s2,
)
from walkersim.exact_coverage.ellipse_check import EllipseConstellation
from walkersim.geometry.orbit_drift import SECONDS_PER_DAY
from walkersim.geometry.repeating_ellipse import mean_motion_rad_s
from walkersim.propagation import earth_frame_at, utc_epoch
from walkersim.synthesis.regional_ellipses.flown import EPOCH, sgp4_of
from walkersim.synthesis.regional_ellipses.gravity import (
    FIELD,
    Field,
    MOON_mu_m3_s2,
    SUN_mu_m3_s2,
    earth_acceleration_m_s2,
    moon_m,
    sun_m,
    third_body_acceleration_m_s2,
)

RELATIVE_TOLERANCE = 1e-10
TRIM_DAYS, NUM_TRIMS, MOMENTS_TO_TRIM = 10.0, 3, 200
SHORT_TIME_s = 0.5
"""Before and after a moment, to get a speed from two places."""
LENGTH_m, TIME_s = 1e7, 1e4
SPEED_m_s = LENGTH_m / TIME_s
"""Units in which all unknowns are of the order of 1 to 10, so that one tolerance fits them. Time grows to
3000, and is then the least exact: a hundred-thousandth of a second."""


@dataclass(frozen=True)
class Forces:
    """What is taken into account."""

    field: tuple[tuple[tuple[int, int], tuple[float, float]], ...] = tuple(FIELD.items())
    with_sun_and_moon: bool = True

    def as_field(self) -> Field:
        """The gravity field by (degree, order)."""
        return dict(self.field)


@dataclass(frozen=True)
class Flight:
    """Where the satellites of one constellation were, at the steps of the integration."""

    seconds: np.ndarray
    """`[step, satellite]`, since `EPOCH`: each satellite has times of its own."""
    positions_m: np.ndarray
    """`[step, xyz, satellite]`, in axes that do not turn with the Earth."""
    velocities_m_s: np.ndarray

    def positions_ecef(self, seconds_since_epoch: np.ndarray) -> np.ndarray:
        """Return Earth-fixed positions `[time, satellite, xyz]`, like a propagator, for times within the
        looks that were kept. Between two steps, the cubic curve that has their places and speeds: good to
        some tens of metres."""
        moments = np.asarray(seconds_since_epoch)
        inertial = np.stack([self._positions_of(number, moments) for number in range(self.seconds.shape[1])])
        return np.moveaxis(to_earth(np.moveaxis(inertial, 2, 0), moments), 0, 2).swapaxes(0, 1)

    def _positions_of(self, number: int, moments: np.ndarray) -> np.ndarray:
        """Return the positions of one satellite, `[time, xyz]`, in axes that do not turn."""
        times = self.seconds[:, number]
        step = np.clip(np.searchsorted(times, moments, side="right") - 1, 0, len(times) - 2)
        length = times[step + 1] - times[step]
        part = ((moments - times[step]) / length)[:, np.newaxis]
        first, last = self.positions_m[step, :, number], self.positions_m[step + 1, :, number]
        leaving = self.velocities_m_s[step, :, number] * length[:, np.newaxis]
        arriving = self.velocities_m_s[step + 1, :, number] * length[:, np.newaxis]
        return (
            first * (1 + 2 * part) * (1 - part) ** 2
            + leaving * part * (1 - part) ** 2
            + last * part**2 * (3 - 2 * part)
            - arriving * part**2 * (1 - part)
        )


def fly(
    constellations: Sequence[EllipseConstellation],
    days: float,
    look_every_days: float | None = None,
    forces: Forces | None = None,
) -> list[Flight]:
    """Fly all satellites together and return one flight for each constellation.

    With `look_every_days` only the steps around one repetition of the track from each of these days on are
    kept, to save memory.
    """
    forces = forces or Forces()
    repeat_days = max(one.ellipse.repeat_s for one in constellations) / SECONDS_PER_DAY
    positions_m, velocities_m_s = _trimmed_start(constellations, forces)
    steps = _integrate(positions_m, velocities_m_s, days + repeat_days, forces, look_every_days, repeat_days)
    ends = np.cumsum([one.num_sats for one in constellations])[:-1]
    of_each = zip(*(np.split(array, ends, axis=-1) for array in steps), strict=True)
    return [Flight(*arrays) for arrays in of_each]


def _integrate(
    positions_m: np.ndarray,
    velocities_m_s: np.ndarray,
    days: float,
    forces: Forces,
    look_every_days: float | None,
    repeat_days: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return times `[step, satellite]`, positions and velocities `[step, xyz, satellite]` until the slowest
    satellite is past the last day."""
    num_sats = positions_m.shape[1]
    field = forces.as_field()
    start = np.concatenate([np.zeros((1, num_sats)), positions_m / LENGTH_m, velocities_m_s / SPEED_m_s])

    def rates(_: float, unknowns: np.ndarray) -> np.ndarray:
        seconds, position, velocity = _with_units(unknowns.reshape(7, num_sats))
        seconds_per_s = np.sqrt((position**2).sum(axis=0) ** 1.5 / EARTH_GRAVITATIONAL_PARAMETER_m3_s2)
        acceleration = _acceleration_m_s2(seconds, position, field, forces.with_sun_and_moon)
        return np.concatenate(
            [
                seconds_per_s[np.newaxis] / TIME_s,
                velocity * seconds_per_s / LENGTH_m,
                acceleration * seconds_per_s / SPEED_m_s,
            ]
        ).ravel()

    solver = DOP853(rates, 0.0, start.ravel(), np.inf, rtol=RELATIVE_TOLERANCE, atol=RELATIVE_TOLERANCE)
    kept = [start]
    while _with_units(solver.y.reshape(7, num_sats))[0].min() < days * SECONDS_PER_DAY:
        solver.step()
        state = solver.y.reshape(7, num_sats).copy()
        if look_every_days is None or _is_in_a_look(state[0] * TIME_s, look_every_days, repeat_days):
            kept.append(state)
    steps = np.array(kept)
    return steps[:, 0] * TIME_s, steps[:, 1:4] * LENGTH_m, steps[:, 4:] * SPEED_m_s


def _with_units(unknowns: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    return unknowns[0] * TIME_s, unknowns[1:4] * LENGTH_m, unknowns[4:] * SPEED_m_s


def _is_in_a_look(seconds: np.ndarray, every_days: float, repeat_days: float) -> bool:
    """Say whether some satellite is within a look, or a day beside it: steps before and after it are needed
    too."""
    days = seconds / SECONDS_PER_DAY
    after_look = (days + 1) % every_days - 1
    return bool((after_look < repeat_days + 1).any())


def _acceleration_m_s2(
    seconds: np.ndarray, position_m: np.ndarray, field: Field, with_sun_and_moon: bool
) -> np.ndarray:
    """Return the acceleration in axes that do not turn, `[xyz, satellite]`, each satellite at its own
    time."""
    over_earth = to_earth(position_m, seconds)
    acceleration = to_earth(earth_acceleration_m_s2(over_earth, field), seconds, back=True)
    if with_sun_and_moon:
        days = _DAYS_TO_EPOCH + seconds / SECONDS_PER_DAY
        acceleration += third_body_acceleration_m_s2(position_m, sun_m(days), SUN_mu_m3_s2)
        acceleration += third_body_acceleration_m_s2(position_m, moon_m(days), MOON_mu_m3_s2)
    return acceleration


_FRAME = earth_frame_at(EPOCH, "equator_of_date")
_DAYS_TO_EPOCH = (utc_epoch(EPOCH).julian_day - J2000_JULIAN_DATE) + utc_epoch(EPOCH).day_fraction


def to_earth(vectors: np.ndarray, seconds: np.ndarray, back: bool = False) -> np.ndarray:
    """Turn `[xyz, ...]` from the axes that do not turn into the Earth's at these times, or back."""
    angle = _FRAME.angle_at_epoch_rad + _FRAME.rate_rad_s * seconds
    cosine, sine = np.cos(angle), -np.sin(angle) if back else np.sin(angle)
    x, y, z = vectors
    return np.array([cosine * x + sine * y, cosine * y - sine * x, z])


def _trimmed_start(
    constellations: Sequence[EllipseConstellation], forces: Forces
) -> tuple[np.ndarray, np.ndarray]:
    """Return positions and velocities at the epoch, `[xyz, satellite]`, with speeds that keep the time of the
    design."""
    around = np.array([-SHORT_TIME_s, 0.0, SHORT_TIME_s])
    before, positions_m, after = np.moveaxis(
        np.concatenate(
            [to_earth(_sgp4_ecef(one, around), around[:, np.newaxis], back=True) for one in constellations],
            axis=2,
        ),
        1,
        0,
    )
    velocities_m_s = (after - before) / (2 * SHORT_TIME_s)
    for _ in range(NUM_TRIMS):
        early = _clock_ahead_s(constellations, positions_m, velocities_m_s, forces) / (
            TRIM_DAYS * SECONDS_PER_DAY
        )
        # A satellite that is ahead by this part of the time turns too fast by it. The rate of turning goes
        # with a^(-3/2), and a changes with the speed v by 2 a v^2 / mu times the relative change of v.
        mu = EARTH_GRAVITATIONAL_PARAMETER_m3_s2
        speed_squared = (velocities_m_s**2).sum(axis=0)
        axis_m = 1 / (2 / np.linalg.norm(positions_m, axis=0) - speed_squared / mu)
        velocities_m_s = velocities_m_s * (1 + early / (3 * axis_m * speed_squared / mu))
    return positions_m, velocities_m_s


def _sgp4_ecef(constellation: EllipseConstellation, seconds: np.ndarray) -> np.ndarray:
    """Return `[xyz, time, satellite]`."""
    return np.moveaxis(sgp4_of(constellation).positions_ecef(seconds), 2, 0)


def _clock_ahead_s(
    constellations: Sequence[EllipseConstellation],
    positions_m: np.ndarray,
    velocities_m_s: np.ndarray,
    forces: Forces,
) -> np.ndarray:
    """Return by how many seconds each satellite is ahead of the design after `TRIM_DAYS` days, more than at
    the start, `[satellite]`.

    From the distance along the path, on average over one repetition of the track."""
    repeat_days = max(one.ellipse.repeat_s for one in constellations) / SECONDS_PER_DAY
    steps = _integrate(positions_m, velocities_m_s, TRIM_DAYS + repeat_days + 1, forces, None, repeat_days)
    ends = np.cumsum([one.num_sats for one in constellations])[:-1]
    ahead = []
    for constellation, *arrays in zip(
        constellations, *(np.split(array, ends, axis=-1) for array in steps), strict=True
    ):
        flight, repeat_s = Flight(*arrays), constellation.ellipse.repeat_s
        from_start, later = (
            _ahead_s(flight, constellation, start + np.linspace(0, repeat_s, MOMENTS_TO_TRIM, endpoint=False))
            for start in (0.0, TRIM_DAYS * SECONDS_PER_DAY)
        )
        ahead.append(later - from_start)
    return np.concatenate(ahead)


def _ahead_s(flight: Flight, constellation: EllipseConstellation, moments: np.ndarray) -> np.ndarray:
    """Return the time by which the satellites are ahead of the design, `[satellite]`: the sum of (x -
    x_design) . v over the sum of v . v, in axes that do not turn."""
    rate = float(mean_motion_rad_s(constellation.ellipse.semi_major_axis_m))

    def design_m(seconds: np.ndarray) -> np.ndarray:
        return to_earth(
            np.moveaxis(constellation.positions_m(seconds * rate), 2, 0), seconds[:, np.newaxis], back=True
        )

    velocity = (design_m(moments + SHORT_TIME_s) - design_m(moments - SHORT_TIME_s)) / (2 * SHORT_TIME_s)
    flown = to_earth(np.moveaxis(flight.positions_ecef(moments), 2, 0), moments[:, np.newaxis], back=True)
    return ((flown - design_m(moments)) * velocity).sum(axis=(0, 1)) / (velocity**2).sum(axis=(0, 1))
