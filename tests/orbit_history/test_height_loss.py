"""Drag and pushes: the measures give back what was put into made-up satellites."""

import numpy as np
import pytest

from tests.orbit_history.made_up_shells import FIRST_DAY, fly
from walkersim.orbit_history.daily import daily_elements
from walkersim.orbit_history.element_sets import day_number
from walkersim.orbit_history.height_loss import (
    daily_loss_m,
    days_between_changes,
    fit_to_sun,
    is_left_alone,
    shared_loss,
)
from walkersim.orbit_history.solar_activity import read_solar_activity
from walkersim.propagation import walker_delta_orbits

DAYS = np.arange(FIRST_DAY, FIRST_DAY + 90)


def test_satellites_that_are_pushed_up_are_told_from_those_left_alone():
    """A satellite without drag neither falls nor rises, and is not called left alone."""
    orbits = walker_delta_orbits(547e3, 53.05, num_planes=3, sats_per_plane=2, phasing=1)
    alone = daily_elements(fly(orbits, 90, np.array([3e-4, 3e-4, 3e-4, 3e-4, 0, 0])), DAYS)
    assert is_left_alone(alone.orbit_height_m, 500).tolist() == [True] * 4 + [False] * 2

    held = daily_elements(fly(orbits, 90, 3e-4, push_up_after_m=200), DAYS)
    assert not is_left_alone(held.orbit_height_m, 500).any()


def test_the_days_between_pushes_are_found():
    """Satellites that are not pushed on the same days, because each has a little more drag than the one
    before."""
    orbits = walker_delta_orbits(547e3, 53.05, num_planes=4, sats_per_plane=5, phasing=1)
    drag = np.linspace(2.5e-4, 3.5e-4, 20)
    alone = daily_elements(fly(orbits, 90, drag), DAYS)
    loss_m_per_day = np.median(daily_loss_m(alone.orbit_height_m)[:10])
    assert days_between_changes(alone.orbit_height_m).rises == np.inf

    held = daily_elements(fly(orbits, 90, drag, push_up_after_m=10 * loss_m_per_day), DAYS)
    # The satellite is raised at the first element set below the limit, so up to a day late; and a push
    # between two sets shows on the two days beside it if a midnight lies between them.
    found = days_between_changes(held.orbit_height_m)
    assert 5 < found.rises < 12
    assert found.falls > 3 * found.rises


def test_what_a_whole_shell_does_is_not_a_push():
    """All heights scatter together, as if the published orbits of a day were all a little too high."""
    random = np.random.default_rng(2)
    height_m = 540e3 + random.normal(0, 50, (200, 1)) + random.normal(0, 3, (200, 30))
    assert days_between_changes(height_m).rises == np.inf


def test_scatter_shows_as_many_falls_as_rises():
    random = np.random.default_rng(2)
    found = days_between_changes(540e3 + random.normal(0, 30, (300, 50)))
    assert found.rises == pytest.approx(found.falls, rel=0.05)


def test_a_satellite_with_more_drag_is_found_and_the_rest_is_common():
    random = np.random.default_rng(3)
    common_m = 100 + 60 * random.random(200)
    rate = np.array([0.9, 1.0, 1.0, 1.0, 1.2])
    loss = shared_loss(common_m[:, None] * rate + random.normal(0, 3, (200, 5)))
    assert loss.common_m == pytest.approx(common_m, abs=12)
    assert loss.relative_rate == pytest.approx(rate, abs=0.01)
    assert loss.explained.min() > 0.9


def test_what_has_nothing_in_common_is_not_explained():
    random = np.random.default_rng(3)
    assert shared_loss(100 + 30 * random.normal(size=(300, 40))).explained.max() < 0.2


def test_the_fit_to_the_sun_finds_its_factors():
    random = np.random.default_rng(5)
    f107, ap = random.uniform(130, 300, 200), random.exponential(15, 200)
    height_m = np.linspace(510e3, 480e3, 200)
    loss_m = 50 * 2 ** (f107 / 100) * 3 ** (ap / 100) * 1.2 ** (-(height_m - 510e3) / 10e3)
    fit = fit_to_sun(loss_m, height_m, f107, ap)
    assert [fit.per_100_f107, fit.per_100_ap, fit.per_10_km_lower] == pytest.approx([2, 3, 1.2])
    assert fit.explained == pytest.approx(1)


def test_the_record_of_the_sun_is_read_by_date(tmp_path):
    path = tmp_path / "SW-All.csv"
    path.write_text(
        "DATE,AP_AVG,F10.7_OBS,F10.7_DATA_TYPE\n"
        "2024-05-10,105,223.4,OBS\n2024-05-11,271,213.7,OBS\n2027-01-05,8,150,PRD\n"
    )
    sun = read_solar_activity(path, np.array([day_number("2024-05-11")]))
    with pytest.raises(KeyError):
        read_solar_activity(path, np.array([day_number("2027-01-05")]))
    assert (sun.f107_sfu.tolist(), sun.ap.tolist()) == ([213.7], [271.0])
