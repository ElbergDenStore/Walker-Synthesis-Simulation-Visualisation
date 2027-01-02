import math

import erfa
import numpy as np
import pytest

from walkersim.constants import (
    J2000_JULIAN_DATE,
    EARTH_GRAVITATIONAL_PARAMETER_m3_s2,
    EARTH_RADIUS_EQUATOR_m,
)
from walkersim.geometry.orbit_drift import EARTH_J2, EARTH_J3
from walkersim.synthesis.regional_ellipses.gravity import (
    FIELD,
    ASTRONOMICAL_UNIT_m,
    MOON_mu_m3_s2,
    earth_acceleration_m_s2,
    moon_m,
    sun_m,
    third_body_acceleration_m_s2,
)


def test_the_field_has_the_flattening_of_the_package() -> None:
    assert -FIELD[2, 0][0] == pytest.approx(EARTH_J2, rel=1e-6)
    assert -FIELD[3, 0][0] == pytest.approx(EARTH_J3, rel=1e-5)


@pytest.mark.parametrize(
    ("term", "of_sgp4"), [((2, 2), 1.7891679e-6), ((3, 1), 2.1460748e-6), ((3, 3), 2.2123015e-7)]
)
def test_the_uneven_terms_are_about_those_of_sgp4(term, of_sgp4) -> None:
    """`q22`, `q31` and `q33` in third_party/sgp4/SGP4.cpp, the size of each term, from a field of the
    1970s."""
    assert math.hypot(*FIELD[term]) == pytest.approx(of_sgp4, rel=0.04)


def potential(position_m: np.ndarray) -> float:
    """The sum of spherical harmonics as the textbooks write it, with Legendre's functions written out."""
    distance = np.linalg.norm(position_m)
    s, longitude = position_m[2] / distance, math.atan2(position_m[1], position_m[0])
    c = math.sqrt(1 - s * s)
    legendre = {
        (2, 0): (3 * s**2 - 1) / 2,
        (2, 1): 3 * s * c,
        (2, 2): 3 * c**2,
        (3, 0): (5 * s**3 - 3 * s) / 2,
        (3, 1): 3 / 2 * c * (5 * s**2 - 1),
        (3, 2): 15 * s * c**2,
        (3, 3): 15 * c**3,
        (4, 0): (35 * s**4 - 30 * s**2 + 3) / 8,
        (4, 1): 5 / 2 * c * (7 * s**3 - 3 * s),
        (4, 2): 15 / 2 * c**2 * (7 * s**2 - 1),
        (4, 3): 105 * s * c**3,
        (4, 4): 105 * c**4,
    }
    uneven = sum(
        (EARTH_RADIUS_EQUATOR_m / distance) ** n
        * legendre[n, m]
        * (cosine * math.cos(m * longitude) + sine * math.sin(m * longitude))
        for (n, m), (cosine, sine) in FIELD.items()
    )
    return EARTH_GRAVITATIONAL_PARAMETER_m3_s2 / distance * (1 + uneven)


def test_the_pull_is_the_slope_of_the_potential() -> None:
    """Each term for itself is above the error of the slope near the ground."""
    random = np.random.default_rng(0)
    for _ in range(20):
        place = random.normal(size=3)
        place *= random.uniform(7e6, 9e6) / np.linalg.norm(place)
        steps = 50.0 * np.eye(3)
        slope = np.array([(potential(place + step) - potential(place - step)) / 100 for step in steps])
        pull = earth_acceleration_m_s2(place[:, np.newaxis])[:, 0]
        np.testing.assert_allclose(pull, slope, atol=2e-9)


def test_the_sun_and_the_moon_stand_where_erfa_has_them() -> None:
    days = np.linspace(9861, 9861 + 365, 400)  # the year 2027
    earth = erfa.epv00(J2000_JULIAN_DATE, days)[0]["p"]
    theirs = {
        "sun": -earth * ASTRONOMICAL_UNIT_m,
        "moon": erfa.moon98(J2000_JULIAN_DATE, days)["p"] * ASTRONOMICAL_UNIT_m,
    }
    precession = erfa.pmat76(J2000_JULIAN_DATE, days)  # from the axes of 2000 to those of the date
    for name, ours, allowed_deg, allowed_distance in (
        ("sun", sun_m(days), 0.03, 1e-3),
        ("moon", moon_m(days), 0.5, 5e-3),
    ):
        of_date = np.einsum("tij,tj->it", precession, theirs[name])
        cosine = (ours * of_date).sum(axis=0) / np.linalg.norm(ours, axis=0) / np.linalg.norm(of_date, axis=0)
        assert np.degrees(np.arccos(np.minimum(cosine, 1))).max() < allowed_deg, name
        ratio = np.linalg.norm(ours, axis=0) / np.linalg.norm(of_date, axis=0)
        assert np.abs(ratio - 1).max() < allowed_distance, name


def test_a_body_stretches_orbits_along_its_line_and_squeezes_them_across() -> None:
    """The tide of a far body: 2 mu r / d^3 away from the Earth on its line, half as much towards it
    across."""
    body = np.array([[3.844e8], [0.0], [0.0]])
    tide = MOON_mu_m3_s2 * 4.2e7 / 3.844e8**3
    along = third_body_acceleration_m_s2(np.array([[-4.2e7], [0.0], [0.0]]), body, MOON_mu_m3_s2)[0, 0]
    across = third_body_acceleration_m_s2(np.array([[0.0], [4.2e7], [0.0]]), body, MOON_mu_m3_s2)[1, 0]
    assert along == pytest.approx(-2 * tide, rel=0.2)
    assert across == pytest.approx(-tide, rel=0.05)
