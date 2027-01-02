import math
from collections.abc import Sequence

import numpy as np
import pytest

from tests.synthesis.regional_ellipses.written_out_field import uneven_potential_m2_s2
from walkersim.exact_coverage.ellipse_check import EllipseConstellation
from walkersim.exact_coverage.region_check import Region
from walkersim.geodesy import ecef_to_geodetic
from walkersim.geometry.orbit_drift import SECONDS_PER_DAY, node_drift_deg_per_day
from walkersim.geometry.repeating_ellipse import RepeatingEllipse, mean_motion_rad_s
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.regional_ellipses.flown import (
    Look,
    LOWEST_SAFE_HEIGHT_km,
    look_on_day,
    looks_of_a_year,
    sgp4_has_the_resonance,
    sgp4_of,
    sum_up,
)
from walkersim.synthesis.regional_ellipses.geostationary import GEOSTATIONARY
from walkersim.synthesis.regional_ellipses.gravity import EVEN_FIELD, FIELD, Field
from walkersim.synthesis.regional_ellipses.integrated import Forces, fly, to_earth

FLATTENING_ONLY = Forces(field=(((2, 0), EVEN_FIELD[2, 0]),), with_sun_and_moon=False)


def one_satellite(
    ellipse: RepeatingEllipse, node_deg: float, anomaly_deg: float = 0.0
) -> EllipseConstellation:
    return EllipseConstellation(ellipse, (node_deg,), (anomaly_deg,), 360.0 * ellipse.track.turns)


def longitudes_deg(flight, days: np.ndarray) -> np.ndarray:
    _, longitude_deg, _ = ecef_to_geodetic(flight.positions_ecef(days * SECONDS_PER_DAY)[:, 0])
    return np.degrees(np.unwrap(np.radians(longitude_deg)))


def test_a_year_is_flown_with_every_force_if_nobody_says_otherwise() -> None:
    assert Forces().as_field() == FIELD
    assert Forces().with_sun_and_moon


def test_around_a_round_earth_the_orbit_is_keplers() -> None:
    """A long ellipse for ten days, through the perigee every 12 hours."""
    ellipse = RepeatingEllipse(RepeatingTrack(2), 0.7, 63.4, 270.0)
    (flight,) = fly([one_satellite(ellipse, 20.0)], 10, forces=Forces(field=(), with_sun_and_moon=False))
    distance_m = np.linalg.norm(flight.positions_m[..., 0], axis=1)
    speed_squared = (flight.velocities_m_s[..., 0] ** 2).sum(axis=1)
    energy = speed_squared / 2 - 3.986004418e14 / distance_m
    momentum = np.cross(flight.positions_m[..., 0], flight.velocities_m_s[..., 0])
    # Ten times this would move the satellite by a few tenths of a degree within a year.
    assert np.abs(energy / energy[0] - 1).max() < 5e-8
    assert (
        np.linalg.norm(
            momentum / np.linalg.norm(momentum[0]) - momentum[0] / np.linalg.norm(momentum[0]), axis=1
        ).max()
        < 1e-8
    )


def test_the_flattening_alone_turns_the_plane_as_the_formula_says_and_the_track_repeats() -> None:
    """60 days of an ellipse whose apogee stays. The small change of the plane within each turn is averaged
    out."""
    ellipse = RepeatingEllipse(RepeatingTrack(2), 0.6, math.degrees(math.acos(math.sqrt(0.2))), 270.0)
    constellation = one_satellite(ellipse, 20.0, 90.0)
    (flight,) = fly([constellation], 60, forces=FLATTENING_ONLY)
    normal = np.cross(flight.positions_m[..., 0], flight.velocities_m_s[..., 0])
    node_deg = np.degrees(np.unwrap(np.arctan2(normal[:, 0], -normal[:, 1])))
    drift, _ = np.polyfit(flight.seconds[:, 0] / SECONDS_PER_DAY, node_deg, 1)
    formula = node_drift_deg_per_day(ellipse.semi_major_axis_m, 0.6, ellipse.inclination_deg)
    assert drift == pytest.approx(float(formula), rel=0.01)
    seconds = 50 * ellipse.repeat_s + np.linspace(0, ellipse.repeat_s, 50)
    design = constellation.positions_m(seconds * float(mean_motion_rad_s(ellipse.semi_major_axis_m)))
    away_m = np.linalg.norm(flight.positions_ecef(seconds) - design, axis=-1)
    assert away_m.max() < 100e3


def test_geostationary_satellites_drift_towards_the_stable_longitudes() -> None:
    """The gravity of the Earth holds a geostationary satellite only near 75 degrees east and 105 degrees west
    (255 east); from elsewhere it is drawn there. The pull is strongest about half way between, 0.002 degrees
    a day squared at most (Soop, Handbook of Geostationary Orbits)."""
    places = {30.0: 1, 120.0: -1, 210.0: 1, 300.0: -1, 75.0: 0, 255.0: 0}
    flights = fly([one_satellite(GEOSTATIONARY, place) for place in places], 60)
    days = np.arange(0, 60, 0.25)
    for (place, direction), flight in zip(places.items(), flights, strict=True):
        pull, *_ = 2 * np.polyfit(days, longitudes_deg(flight, days), 2)
        if direction:
            assert 0.0008 < direction * pull < 0.0022, place
        else:
            assert abs(pull) < 0.0004, place


def test_sgp4_and_the_integration_agree_on_the_resonance_of_a_geostationary_satellite() -> None:
    """The pull along the equator at 30 degrees east. SGP4 takes its field from the 1970s."""
    constellation, days = one_satellite(GEOSTATIONARY, 30.0), np.arange(0, 60, 0.25)
    (flight,) = fly([constellation], 60)
    ours, theirs = (
        2 * np.polyfit(days, longitudes_deg(flying, days), 2)[0]
        for flying in (flight, sgp4_of(constellation))
    )
    assert ours == pytest.approx(theirs, rel=0.1)


RESONANT_ON_A_12_HOUR_CIRCLE = ((3, 2), (4, 4))
"""The terms up to degree 4 that push a satellite the same way in every turn, if it turns twice a day on a
circle (Kaula, Theory of Satellite Geodesy, 1966, section 3.6: n - 2p = m / 2 for some whole p)."""
DAYS = np.arange(0, 40, 0.05)
TWELVE_HOURS = RepeatingEllipse(RepeatingTrack(2), 0.0, 60.0, 0.0)


def pull_along_track_by_theory(node_deg: float, terms: tuple[tuple[int, int], ...]) -> float:
    """Return by how many degrees a day squared these terms speed up a satellite on the 12-hour circle.

    The potential is averaged over one repetition of the track. Its slope against the satellite's own place on
    the orbit is what changes the height, and with the height the time of a turn: -3 / a^2 times the slope."""

    def average(anomaly_deg: float) -> float:
        satellite = one_satellite(TWELVE_HOURS, node_deg, anomaly_deg)
        phases = np.linspace(0, 2 * math.tau, 720, endpoint=False)
        return float(uneven_potential_m2_s2(satellite.positions_m(phases)[:, 0], terms).mean())

    slope = (average(1.0) - average(-1.0)) / math.radians(2.0)
    return math.degrees(-3 / TWELVE_HOURS.semi_major_axis_m**2 * slope) * SECONDS_PER_DAY**2


def twelve_hour_circles_m(nodes_deg: Sequence[float], forces: Forces) -> np.ndarray:
    """Return where the circles are within 40 days, `[circle, xyz, time]`, in axes that do not turn."""
    flights = fly([one_satellite(TWELVE_HOURS, node_deg) for node_deg in nodes_deg], 40, forces=forces)
    seconds = DAYS * SECONDS_PER_DAY
    return np.array([to_earth(one.positions_ecef(seconds)[:, 0].T, seconds, back=True) for one in flights])


def with_terms(field: Field) -> Forces:
    """Return the Earth with this field, without the Sun and the Moon."""
    return Forces(tuple(field.items()), with_sun_and_moon=False)


def pull_along_track(places_m: np.ndarray, without_m: np.ndarray) -> float:
    """Return by how many degrees a day squared a satellite speeds up against the same one without the uneven
    terms. Both `[xyz, time]`."""
    forward = without_m[:, 2:] - without_m[:, :-2]
    ahead_m = ((places_m - without_m)[:, 1:-1] * forward).sum(axis=0) / np.linalg.norm(forward, axis=0)
    ahead_deg = np.degrees(ahead_m / TWELVE_HOURS.semi_major_axis_m)
    return float(2 * np.polyfit(DAYS[1:-1], ahead_deg, 2)[0])


def test_the_uneven_earth_pulls_12_hour_circles_along_their_track_as_theory_says() -> None:
    """The reason for the integration, and what SGP4 leaves out. Of all uneven terms, (3,2) and (4,4) alone do
    it: 0.0001 degrees a day squared, which is 2 degrees after 200 days and 7 after a year."""
    nodes_deg = (0.0, 60.0, 130.0)
    uneven = tuple(term for term in FIELD if term[1] > 0)
    the_rest = {term: value for term, value in FIELD.items() if term not in RESONANT_ON_A_12_HOUR_CIRCLE}
    without = twelve_hour_circles_m(nodes_deg, with_terms(EVEN_FIELD))
    with_all = twelve_hour_circles_m(nodes_deg, Forces(with_sun_and_moon=False))  # the field of every flight
    with_the_rest = twelve_hour_circles_m(nodes_deg, with_terms(the_rest))
    for number, node_deg in enumerate(nodes_deg):
        theory = pull_along_track_by_theory(node_deg, RESONANT_ON_A_12_HOUR_CIRCLE)
        assert abs(theory) > 8e-5
        assert pull_along_track_by_theory(node_deg, uneven) == pytest.approx(theory, rel=1e-6)
        assert pull_along_track(with_all[number], without[number]) == pytest.approx(theory, rel=0.04)
        assert abs(pull_along_track(with_the_rest[number], without[number])) < 0.04 * abs(theory)


def test_sgp4_and_the_integration_agree_on_how_the_sun_and_the_moon_change_an_orbit() -> None:
    """A long 24-hour ellipse after 60 days: the direction of its plane and its lowest height. Along the track
    they are apart, because the speed is trimmed for the integration only."""
    constellation = one_satellite(RepeatingEllipse(RepeatingTrack(1), 0.7, 63.43, 270.0), 100.0, 50.0)
    (flight,) = fly([constellation], 62)
    seconds = (60 + np.linspace(0, 1, 2881)) * SECONDS_PER_DAY
    normals, heights_km = [], []
    for flying in (flight, sgp4_of(constellation)):
        places_m = np.moveaxis(flying.positions_ecef(seconds)[:, 0], 1, 0)
        heights_km.append(np.linalg.norm(places_m, axis=0).min() / 1e3)
        in_plane = to_earth(places_m, seconds, back=True)
        normal = np.cross(in_plane[:, :-120], in_plane[:, 120:], axis=0).sum(axis=1)
        normals.append(normal / np.linalg.norm(normal))
    at_first_km = constellation.ellipse.perigee_height_m / 1e3 + 6378.137
    assert abs(heights_km[1] - at_first_km) > 50  # there is something to agree on
    assert heights_km[0] == pytest.approx(heights_km[1], abs=15)
    assert math.degrees(math.acos(min(normals[0] @ normals[1], 1))) < 0.05


def test_sgp4_has_the_resonance_only_for_one_turn_and_for_long_ellipses_of_two() -> None:
    def has(turns: int, days: int, eccentricity: float) -> bool:
        return sgp4_has_the_resonance(
            RepeatingEllipse(RepeatingTrack(turns, days), eccentricity, 63.4, 270.0)
        )

    assert has(1, 1, 0.0) and has(1, 1, 0.8) and has(2, 1, 0.7)
    assert not any((has(2, 1, 0.0), has(2, 1, 0.49), has(3, 2, 0.7), has(3, 1, 0.6), has(4, 1, 0.0)))


def test_a_satellite_that_dips_to_26_km_is_lost_from_then_on() -> None:
    looks = {day: Look(50.0, 500.0) for day in range(0, 100, 5)}
    looks[100] = Look(50.0, 26.0)
    alone = sum_up(looks, 20.0)
    assert (alone.lost_day, alone.first_gap_day, alone.lowest_height_km) == (100, 100, 26.0)
    assert (alone.at_first_deg, alone.after_month_deg, alone.after_year_deg) == (50.0, 50.0, -90.0)


class Falling:
    """One satellite that stands still above a place and sinks by 4 km a day, from 300 km."""

    def positions_ecef(self, seconds_since_epoch: np.ndarray) -> np.ndarray:
        height_m = 300e3 - 4e3 * np.asarray(seconds_since_epoch) / SECONDS_PER_DAY
        return np.stack([6_378_137 + height_m, 0 * height_m, 0 * height_m], axis=-1)[:, np.newaxis]


def test_the_looks_end_when_a_satellite_is_too_low() -> None:
    constellation, place = one_satellite(GEOSTATIONARY, 0.0), Region((0.0, 0.0), (0.0, 0.0), 20.0)
    assert look_on_day(Falling(), constellation, place, 0).height_km == pytest.approx(
        296, abs=0.1
    )  # at the end of the turn
    looks = looks_of_a_year(Falling(), constellation, place)
    assert max(looks) == 45 and looks[45].height_km < LOWEST_SAFE_HEIGHT_km <= looks[40].height_km
