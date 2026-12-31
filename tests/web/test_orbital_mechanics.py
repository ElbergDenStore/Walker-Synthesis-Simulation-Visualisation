"""Orbital mechanics 101: every word has an entry, the words lead there, and the numbers in it are right."""

import math
import re
from dataclasses import astuple
from pathlib import Path

import numpy as np
import pytest
from markupsafe import Markup

from walkersim.constants import EARTH_RADIUS_EQUATOR_m, EARTH_RADIUS_POLE_m
from walkersim.geometry.plane_spacing import geocentric_latitude
from walkersim.geometry.satellite_view import earth_central_angle_deg
from walkersim.plotting.figures import apogee_stays, earth_turns, geostationary_view, planes_drift
from walkersim.plotting.plain_words import TERMS
from walkersim.web import drawings, orbital_mechanics
from walkersim.web.moving_pictures import APOGEE_STAYS, EARTH_TURNS, GEOSTATIONARY, PLANES_DRIFT
from walkersim.web.orbital_mechanics import ENTRIES
from walkersim.web.page_setup import make_templates
from walkersim.web.term_links import ANCHORS, with_links

GM_m3_s2 = 3.986004418e14
J2 = 1.08263e-3
SIDEREAL_DAY_s = 86164.1


def text_of(anchor: str) -> str:
    (entry,) = [entry for entry in ENTRIES if entry.anchor == anchor]
    return " ".join(entry.text)


def period_s(height_km: float) -> float:
    return 2 * math.pi * math.sqrt((EARTH_RADIUS_EQUATOR_m + height_km * 1e3) ** 3 / GM_m3_s2)


def j2_rates_deg_day(semi_major_axis_m: float, eccentricity: float, inclination_deg: float) -> np.ndarray:
    """Return how fast the flattening of the Earth turns the orbital plane, and the ellipse within it: the
    secular rates of the ascending node and of the perigee (Vallado, Fundamentals of Astrodynamics)."""
    cosine = math.cos(math.radians(inclination_deg))
    motion_rad_s = math.sqrt(GM_m3_s2 / semi_major_axis_m**3)
    common = J2 * motion_rad_s * (EARTH_RADIUS_EQUATOR_m / (semi_major_axis_m * (1 - eccentricity**2))) ** 2
    return np.degrees(np.array([-1.5 * common * cosine, 0.75 * common * (5 * cosine**2 - 1)])) * 86_400


def geostationary_elevation_deg(latitude_deg: float) -> float:
    """Return how high a geostationary satellite stands at best, over the WGS84 ellipsoid."""
    latitude = math.radians(latitude_deg)
    geocentric = geocentric_latitude(latitude)
    a, b = EARTH_RADIUS_EQUATOR_m, EARTH_RADIUS_POLE_m
    radius_m = a * b / math.hypot(b * math.cos(geocentric), a * math.sin(geocentric))
    satellite_m = np.array([a + 35_786e3, 0.0])
    sight_m = satellite_m - radius_m * np.array([math.cos(geocentric), math.sin(geocentric)])
    up = np.array([math.cos(latitude), math.sin(latitude)])
    return math.degrees(math.asin(sight_m @ up / np.linalg.norm(sight_m)))


def test_every_word_of_the_field_has_one_entry() -> None:
    assert {word.lower() for word in astuple(TERMS)} <= ANCHORS.keys()
    assert len(ANCHORS) == sum(len(entry.terms) for entry in ENTRIES)
    assert len({entry.anchor for entry in ENTRIES}) == len(ENTRIES)


def test_no_entry_uses_the_words_that_were_retired() -> None:
    for entry in ENTRIES:
        text = " ".join((entry.title, *entry.text))
        assert not re.search(r"\brings?\b|tilt|criss|side-by-side|\bstrips?\b|\breach", text), entry.title


def test_how_long_an_orbit_takes_and_how_far_the_earth_turns() -> None:
    minutes = period_s(1000) / 60
    turned_deg = 360 * period_s(1000) / SIDEREAL_DAY_s
    assert f"takes {minutes:.0f} minutes" in text_of("orbit")
    assert 2 * math.pi * (EARTH_RADIUS_EQUATOR_m + 1200e3) / period_s(1200) > 7000
    assert f"turns by {turned_deg:.0f}° below it" in text_of("zonal-coverage")
    assert pytest.approx(turned_deg, abs=0.01) == drawings.EARTH_TURNS_PER_ORBIT_deg


def test_the_size_of_a_footprint() -> None:
    radius = math.radians(float(earth_central_angle_deg(1000e3, 20.0)))
    across_km = 2 * radius * EARTH_RADIUS_EQUATOR_m / 1e3
    assert round(across_km, -2) == 3500 and "about 3500 km across" in text_of("footprint")


def test_the_geostationary_orbit_is_low_in_the_sky_of_the_north() -> None:
    text = text_of("zonal-coverage")
    assert period_s(35_786) == pytest.approx(SIDEREAL_DAY_s, abs=1)
    at_60_deg, at_70_deg = geostationary_elevation_deg(60), geostationary_elevation_deg(70)
    assert f"from 60° north it is never higher than {at_60_deg:.0f}° in the sky" in text
    assert f"from 70° north {at_70_deg:.0f}°" in text
    assert geostationary_elevation_deg(81) > 0 > geostationary_elevation_deg(81.5) and "beyond 81°" in text


def test_planes_of_two_inclinations_drift_apart() -> None:
    first, second = (j2_rates_deg_day(EARTH_RADIUS_EQUATOR_m + 550e3, 0, i)[0] for i in (53, 70))
    text = text_of("why-one-inclination")
    assert f"53° turns by {-first:.1f}° a day and one with 70° by {-second:.1f}° a day" in text
    assert f"After {90 / (second - first):.0f} days they have moved 90° against each other" in text


def test_an_ellipse_stays_only_at_the_critical_inclination() -> None:
    molniya_m = (GM_m3_s2 * (SIDEREAL_DAY_s / 2 / (2 * math.pi)) ** 2) ** (1 / 3)
    turned = {i: j2_rates_deg_day(molniya_m, 0.74, i)[1] for i in (53, 63.4, 63.435, 70, 116.565)}
    assert turned[53] > 0.1 and turned[70] < -0.05
    assert abs(turned[63.4]) < 1e-3
    assert max(abs(turned[63.435]), abs(turned[116.565])) < 1e-5
    assert "63.4° (or 116.6°)" in text_of("elliptical-orbits")


def page_with_links(page: str) -> str:
    """Return a page from a template with its links written short: [word]."""
    return re.sub(r'<a class="term" href="[^"]+">(.*?)</a>', r"[\1]", with_links(Markup(page)))


def test_a_word_is_a_link_where_it_comes_first_under_a_heading() -> None:
    assert page_with_links("<h2>An orbit</h2><p>Two orbits, one orbit.</p><h2>x</h2><b>orbit</b>") == (
        "<h2>An orbit</h2><p>Two [orbits], one orbit.</p><h2>x</h2><b>[orbit]</b>"
    )


def test_buttons_links_and_the_part_for_engineers_have_none() -> None:
    for untouched in (
        "<button>More planes</button>",
        '<a href="/">My planes</a>',
        '<details class="engineers"><details><p>plane</p></details><p>plane</p></details>',
        '<p id="x" hidden>plane</p>',
    ):
        assert page_with_links(f"{untouched} plane") == f"{untouched} [plane]"
    assert page_with_links('<p title="plane">x</p>') == '<p title="plane">x</p>'


def test_text_is_escaped_and_the_longest_word_wins() -> None:
    assert with_links("<b> Latitude bands & bands") == (
        '&lt;b&gt; <a class="term" href="#latitude-band">Latitude bands</a> &amp; bands'
    )


def test_every_loop_has_a_still_picture_for_people_who_want_no_motion() -> None:
    folder = Path(orbital_mechanics.__file__).parent / "static/loops"
    entries = [entry for entry in ENTRIES if entry.moving_picture]
    page = make_templates().env.get_template("orbital_mechanics.html").render()
    assert [entry.moving_picture.name for entry in entries] == ["earth-turns", "planes-drift", "apogee-stays"]
    for shown in (entry.moving_picture for entry in entries):
        assert shown.file != shown.still
        assert (folder / shown.file).is_file() and (folder / shown.still).is_file()
        place = page.partition(f'<figure class="picture" id="{shown.name}">')[2].partition("</figure>")[0]
        asks_for_no_motion, moving, fallback = re.findall(r"<(?:source|img)[^>]*>", place)
        assert "(prefers-reduced-motion: reduce), (scripting: none)" in asks_for_no_motion
        assert f'srcset="/static/loops/{shown.still}"' in asks_for_no_motion
        assert f'srcset="/static/loops/{shown.file}"' in moving
        assert f'src="/static/loops/{shown.still}"' in fallback and 'alt="' in fallback


def test_the_words_with_the_pictures_say_what_the_pictures_show() -> None:
    earth, planes, apogee = (loop.numbers() for loop in (earth_turns, planes_drift, apogee_stays))
    assert f"{round(earth['speed_up'], -2):.0f} times as fast" in EARTH_TURNS.caption
    assert f"{earth['min_elevation_deg']:.0f}° or more" in EARTH_TURNS.caption
    assert f"{planes['angle_after_46_days_deg']:.0f}° apart after 46 days" in PLANES_DRIFT.seen
    assert round(planes["days_per_second"]) == 6 and "Six days" in PLANES_DRIFT.caption
    assert round(apogee["days_per_second"] / 30.44) == 4 and "Four months" in APOGEE_STAYS.caption
    assert round(apogee["days_shown"] / 365.25, 1) == 4 and "four years" in APOGEE_STAYS.seen
    for name, latitude_deg, _ in geostationary_view.PLACES:
        # The drawing takes a round Earth. On the ellipsoid the whole degrees are the same.
        degrees = f"{geostationary_elevation_deg(latitude_deg):.0f}°"
        assert degrees == f"{geostationary_view.numbers()[f'elevation_{name}_deg']:.0f}°"
        assert degrees in GEOSTATIONARY.seen
