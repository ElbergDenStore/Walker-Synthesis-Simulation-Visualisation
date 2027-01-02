"""Orbital mechanics 101: every word has an entry, the words lead there, and the numbers in it are right."""

import math
import re
from dataclasses import astuple
from itertools import pairwise
from pathlib import Path

import pytest
from markupsafe import Markup

from walkersim.constants import (
    EARTH_GRAVITATIONAL_PARAMETER_m3_s2,
    EARTH_RADIUS_EQUATOR_m,
    EARTH_RADIUS_POLE_m,
)
from walkersim.exact_coverage.exact_check import ZoneRequirement
from walkersim.geometry.orbit_drift import (
    EARTH_J2,
    EARTH_J3,
    apogee_drift_deg_per_day,
    frozen_shift_m,
    geostationary_elevation_deg,
    node_drift_deg_per_day,
    shift_south_m,
    synchronous_semi_major_axis_m,
)
from walkersim.geometry.satellite_view import earth_central_angle_deg
from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures import (
    apogee_stays,
    earth_turns,
    geostationary_view,
    north_lower,
    planes_drift,
)
from walkersim.plotting.plain_words import TERMS
from walkersim.synthesis.best_elevation.search import best_elevations
from walkersim.synthesis.smallest.layouts import STAR_FAMILIES, DeltaFamily
from walkersim.synthesis.smallest.lower_orbits import LOWER_BY_m, margin_lost_deg, rounded_loss
from walkersim.web import drawings, orbital_mechanics
from walkersim.web.moving_pictures import APOGEE_STAYS, EARTH_TURNS, GEOSTATIONARY, NORTH_LOWER, PLANES_DRIFT
from walkersim.web.orbital_mechanics import ENTRIES
from walkersim.web.page_setup import make_templates
from walkersim.web.real_orbits import ABOUT_NO_ROOM
from walkersim.web.settings import ServerSettings
from walkersim.web.term_links import ANCHORS, with_links

SIDEREAL_DAY_s = 86164.1
REAL = Path(__file__).parents[2] / "data/real_constellations"


def text_of(anchor: str) -> str:
    (entry,) = [entry for entry in ENTRIES if entry.anchor == anchor]
    return " ".join(entry.text)


def period_s(height_km: float) -> float:
    radius_m = EARTH_RADIUS_EQUATOR_m + height_km * 1e3
    return 2 * math.pi * math.sqrt(radius_m**3 / EARTH_GRAVITATIONAL_PARAMETER_m3_s2)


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
    assert "more than 7 km every second if it flies low" in text_of("orbit")
    far_up_m = EARTH_RADIUS_EQUATOR_m + 35_786e3
    assert f"about {2 * math.pi * far_up_m / period_s(35_786) / 1e3:.0f} km on the geost" in text_of("orbit")
    assert "traces of air" in text_of("proven")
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
    first, second = (node_drift_deg_per_day(EARTH_RADIUS_EQUATOR_m + 550e3, 0, i) for i in (53, 70))
    text = text_of("why-one-inclination")
    assert f"53° turns by {-first:.1f}° a day and one with 70° by {-second:.1f}° a day" in text
    assert f"After {90 / (second - first):.0f} days they have moved 90° against each other" in text


def rows_of(table: str, **wanted: str) -> list[dict[str, str]]:
    """Return the rows of a table of real constellations whose columns have these values."""
    rows = read_rows(REAL / f"{table}.csv")
    return [row for row in rows if all(row[name] == value for name, value in wanted.items())]


def test_what_is_said_of_real_shells_is_in_the_tables() -> None:
    text = text_of("why-one-inclination")
    shells = rows_of("shells_year", constellation="STARLINK")
    middles = [float(row["moved_all_year_median_deg"]) for row in shells]
    assert f"the middle one was {min(middles):.2f}° to {max(middles) + 0.001:.2f}° from its place" in text
    (alone,) = rows_of("left_alone_days", group="Flock 4Q", date="2024-06-01")
    assert f"28 small ones without an engine were {float(alone['moved_median_deg']):.0f}° off" in text
    assert alone["num_sats"] == "28"

    (pair,) = rows_of("shell_pairs", first="540.0 km, 53.22°", second="547.4 km, 53.05°")
    heights = [
        float(row["orbit_height_km"]) for row in shells if row["shell"] in (pair["first"], pair["second"])
    ]
    apart_km, slip_deg = heights[1] - heights[0], abs(float(pair["slip_along_orbit_deg_per_day"]))
    assert f"{apart_km:.1f} km apart" in text
    assert f"by only {abs(float(pair['planes_moved_deg'])):.2f}° in eleven months" in text
    assert f"{apart_km:.1f} km made {slip_deg:.2f}° a day" in text
    (ten_degrees,) = rows_of("matching_planes", orbit_height_km="547.44", other_inclination_deg="43.054")
    assert round(float(ten_degrees["higher_by_km"]), -2) == 400 and "would take about 400 km" in text


def test_what_is_said_of_oneweb_is_in_the_tables() -> None:
    planes = rows_of("shells_year", constellation="ONEWEB")
    eastward = sorted(planes, key=lambda row: float(row["node_of_first_plane_deg"]))
    slips = {
        frozenset((row["first"], row["second"])): abs(float(row["slip_along_orbit_deg_per_day"]))
        for row in rows_of("shell_pairs", constellation="ONEWEB")
    }
    to_next = [slips[frozenset((one["shell"], other["shell"]))] for one, other in pairwise(eastward)]
    assert len(planes) == 12 and "each of its twelve planes at a height of its own" in (
        text_of("why-one-inclination")
    )
    assert sum(18 < slip < 23 for slip in to_next) == 10
    assert "in most planes they pass those of the next by about 20° a day" in text_of("why-one-inclination")


def test_what_a_repeating_track_gains_is_in_the_table() -> None:
    text = text_of("zonal-coverage")
    daily = rows_of("repeating_tracks", days="1")
    largest_pct = 100 * (max(float(row["gain_of_place"]) for row in daily) - 1)
    assert f"at most {largest_pct:.1f} % longer" in text
    turns = {int(row["turns"]) for row in daily}
    assert f"{360 / max(turns):.0f}° to {360 / min(turns):.0f}°, has the good longitudes and the bad" in text


def test_an_entry_from_real_orbits_leads_to_the_document() -> None:
    (entry,) = [entry for entry in ENTRIES if entry.source]
    assert (REAL.parents[1] / entry.source.path).is_file()
    settings = ServerSettings()
    page = make_templates(settings).env.get_template("orbital_mechanics.html").render()
    assert f'<a href="{settings.repository_address}/blob/HEAD/{entry.source.path}">' in page


def test_an_ellipse_stays_only_at_the_critical_inclination() -> None:
    molniya_m = synchronous_semi_major_axis_m(2)
    turned = {i: apogee_drift_deg_per_day(molniya_m, 0.74, i) for i in (53, 63.4, 63.435, 70, 116.565)}
    assert turned[53] > 0.1 and turned[70] < -0.05
    assert abs(turned[63.4]) < 1e-3
    assert max(abs(turned[63.435]), abs(turned[116.565])) < 1e-5
    assert "63.4° (or 116.6°)" in text_of("elliptical-orbits")


def test_the_flattening_is_the_same_in_north_and_south() -> None:
    text = text_of("north-and-south")
    flattened_km = (EARTH_RADIUS_EQUATOR_m - EARTH_RADIUS_POLE_m) / 1e3
    assert (
        f"it is {EARTH_RADIUS_EQUATOR_m / 1e3:.0f} km to the equator, but {flattened_km:.0f} km less" in text
    )
    assert f"{flattened_km:.0f} km higher above the ground at the poles" in text
    # J2 R^2 / (4 r) sin^2(i), over the poles: lower_orbits.py
    swing_km = EARTH_J2 * EARTH_RADIUS_EQUATOR_m**2 / (4 * (EARTH_RADIUS_EQUATOR_m + 1000e3)) / 1e3
    assert f"by up to about {swing_km:.1f} km, twice" in text


def test_orbits_are_lower_in_the_north_and_how_long_that_takes() -> None:
    """The direction and the size are those of SGP4 in tests/geometry/test_orbit_drift.py."""
    text = text_of("north-and-south")
    assert -EARTH_J2 / EARTH_J3 > 400 and "more than 400 times weaker than J2" in text
    frozen_km = float(frozen_shift_m(75)) / 1e3
    assert (
        f"about {frozen_km:.0f} km lower in the far north, and {frozen_km:.0f} km higher in the far" in text
    )
    half_way_days = 180 / abs(apogee_drift_deg_per_day(EARTH_RADIUS_EQUATOR_m + 1000e3, 0, 75))
    assert round(half_way_days / 30.44) == 3 and "after three months. Then it slides back" in text
    assert "After six months it is where it began" in text
    greatest_km = float(shift_south_m(1000e3, 75, half_way_days)) / 1e3
    assert f"is {greatest_km:.0f} km lower in the far north" in text
    assert float(shift_south_m(1000e3, 75, 1)) < 10  # metres, in a single day


def test_what_lower_orbits_cost_is_what_the_results_say() -> None:
    text = text_of("north-and-south")
    lost_km, radius_km = (
        math.radians(angle_deg) * EARTH_RADIUS_EQUATOR_m / 1e3
        for angle_deg in (margin_lost_deg(1000e3, 20), float(earth_central_angle_deg(1000e3, 20)))
    )
    assert f"its radius is {radius_km:.0f} km. If the satellite flies {LOWER_BY_m / 1e3:g} km lower" in text
    assert f"it is about {rounded_loss(lost_km, 1):g} km less" in text


def test_what_is_said_of_real_orbits_and_of_j3_leads_to_north_and_south() -> None:
    for sentence in (
        ABOUT_NO_ROOM,
        *map(text_of, ("proven", "why-one-inclination", "mirror-band", "sgp4")),
    ):
        assert '<a class="term" href="#north-and-south">' in with_links(sentence)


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
    page = make_templates(ServerSettings()).env.get_template("orbital_mechanics.html").render()
    assert [entry.moving_picture.name for entry in entries] == [
        "earth-turns",
        "planes-drift",
        "north-lower",
        "apogee-stays",
    ]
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
    lower = north_lower.numbers()
    assert f"at {lower['orbit_height_km']:.0f} km" in NORTH_LOWER.caption
    assert f"{lower['inclination_deg']:.0f}°" in NORTH_LOWER.caption
    assert round(lower["days_per_second"]) == 15 and "Half a month" in NORTH_LOWER.caption
    assert f"{lower['shift_enlarged']} times too large" in NORTH_LOWER.caption
    assert f"after {lower['days_shown'] / 2:.0f} days" in NORTH_LOWER.seen
    assert f"is {lower['greatest_shift_km']:.0f} km lower in the north" in NORTH_LOWER.seen
    assert f"stays {lower['frozen_shift_km']:.0f} km lower in the north" in NORTH_LOWER.seen
    assert round(apogee["days_per_second"] / 30.44) == 4 and "Four months" in APOGEE_STAYS.caption
    assert round(apogee["days_shown"] / 365.25, 1) == 4 and "four years" in APOGEE_STAYS.seen
    for elevation_deg in list(geostationary_view.numbers().values())[1:]:
        assert f"{elevation_deg:.0f}°" in GEOSTATIONARY.seen


@pytest.mark.parametrize(("num_sats", "guaranteed"), [(44, None), (45, 20.43), (60, 24.99)])
def test_what_so_many_satellites_guarantee_over_greenland(num_sats: int, guaranteed: float | None) -> None:
    zone = ZoneRequirement((59.8, 83.6), min_elevation_deg=0.0 if guaranteed else 20.0)
    families = DeltaFamily(), STAR_FAMILIES["half-stagger"]
    found = [best_elevations(zone, 1000e3, family, num_sats).best for family in families]
    if guaranteed is None:
        assert found == [None, None]  # so 20 degrees take 45
        return
    assert max(rated.min_elevation_deg for rated in found if rated) == guaranteed
    assert f"{guaranteed}°" in text_of("guaranteed-elevation")
