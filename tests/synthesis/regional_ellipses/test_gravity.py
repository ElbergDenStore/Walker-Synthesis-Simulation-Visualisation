import math

import erfa
import numpy as np
import pytest

from tests.synthesis.regional_ellipses.written_out_field import JGM3, uneven_potential_m2_s2
from walkersim.constants import (
    J2000_JULIAN_DATE,
    EARTH_GRAVITATIONAL_PARAMETER_m3_s2,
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


@pytest.mark.parametrize("term", JGM3, ids=str)
def test_the_pull_of_each_term_is_the_slope_of_its_potential(term) -> None:
    """Against the same term of another field, written out in `written_out_field.py`. So a wrong size, a wrong
    sign, a wrong factor and a wrong step of the recursion all show. The two fields themselves differ by up to
    0.07 % in a coefficient, and by more of the slope where the term is nearly flat."""
    random = np.random.default_rng(0)
    directions = random.normal(size=(20, 3))
    places_m = directions / np.linalg.norm(directions, axis=1, keepdims=True)
    places_m *= random.uniform(7e6, 3e7, size=(20, 1))
    steps_m = 50.0 * np.eye(3)
    slope = np.array(
        [
            uneven_potential_m2_s2(places_m + step, (term,))
            - uneven_potential_m2_s2(places_m - step, (term,))
            for step in steps_m
        ]
    ) / (2 * 50.0)
    with_term = earth_acceleration_m_s2(places_m.T, {term: FIELD[term]})
    pull = with_term - earth_acceleration_m_s2(places_m.T, {})
    wrong_by = np.linalg.norm(pull - slope, axis=0) / np.linalg.norm(slope, axis=0)
    assert wrong_by.max() < 3e-3


def test_the_field_has_every_term_to_degree_4_and_adds_them_up() -> None:
    assert set(FIELD) == set(JGM3)
    place_m = np.array([[5e6], [-4e6], [6e6]])
    point_mass = earth_acceleration_m_s2(place_m, {})
    each = [earth_acceleration_m_s2(place_m, {term: value}) - point_mass for term, value in FIELD.items()]
    np.testing.assert_allclose(earth_acceleration_m_s2(place_m) - point_mass, sum(each), rtol=1e-9)
    down = -place_m / np.linalg.norm(place_m) ** 3 * EARTH_GRAVITATIONAL_PARAMETER_m3_s2
    np.testing.assert_allclose(point_mass, down, rtol=1e-12)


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
