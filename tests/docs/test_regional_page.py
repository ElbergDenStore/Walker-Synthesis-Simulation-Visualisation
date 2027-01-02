"""docs/regional.md says what the stored tables of the four studies say."""

import json
import re

import pytest

from tests.docs.regional_page_sentences import SENTENCES
from tests.docs.regional_page_tables import TABLES, THREE_REGIONS, row_of
from walkersim.plotting.figures.regional_overview import marks
from walkersim.plotting.figures.stored_sweeps import REPOSITORY

PAGE = (REPOSITORY / "docs/regional.md").read_text(encoding="utf-8")
TEXT = " ".join(PAGE.replace("\n> ", "\n").split())
STUDIES = (
    "regional_designs.md",
    "regional_beyond_walker.md",
    "regional_ellipses.md",
    "real_regional_constellations.md",
)


@pytest.mark.parametrize("table", TABLES, ids=lambda table: table.__name__)
def test_the_tables_are_those_stored(table):
    assert table() in PAGE


@pytest.mark.parametrize("sentence", SENTENCES, ids=lambda sentence: sentence[:40])
def test_the_sentences_say_what_the_tables_say(sentence):
    assert sentence in TEXT


def test_every_other_number_of_the_page_is_known_here():
    """What is left of the page without its tables and the sentences made from the stored ones. A number that
    is added or changed anywhere else has to be added here, by someone who looks where it comes from."""
    left = PAGE
    for table in TABLES:
        left = left.replace(table(), "")
    left = re.sub(r"\]\([^)]*\)|`[^`]*`", "", left)  # where links lead, and code
    left = " ".join(left.replace("\n> ", "\n").split())
    for sentence in sorted(SENTENCES, key=len, reverse=True):
        left = left.replace(sentence, "")
    assert re.findall(r"(?<![A-Z0-9])(?:[0-9][0-9,.]*[0-9]|[0-9])", left) == " ".join(OTHER_NUMBERS).split()


OTHER_NUMBERS = (
    "20 20 6",  # below the first figure: the minimum elevation, and the ellipses that it leaves out
    "1 2 3 4 5 6 7 8 9 10",  # the lines of the answer
    "20",  # an example of a minimum elevation
    "20 500 20 1000 20 5 1 500",  # the notes to the table: what it is for, lowest perigee, days between looks
    "374 546",  # compared in the next test
    "1 2027 2025 2016 50 14",  # the day of the orbits, the end of the year, Sirius, Yaogan-50 and its turns a day
    "35 12 12 24 40 24 12 16 24 12 16 24 24 50",  # what the pictures show
)


def test_the_two_limits_in_the_text_are_those_of_the_table():
    row = row_of(
        "regional_ellipses/walker", region=THREE_REGIONS[0], min_elevation_deg=40, orbit_height_km=550
    )
    assert f'"{row["at_least"]} to {row["num_sats"]}" are two proven limits' in TEXT


def test_the_stored_figure_shows_what_the_tables_say():
    path = REPOSITORY / "data/regional_overview/figures/regional_overview.json"
    stored = json.loads(path.read_text(encoding="utf-8"))["config"]["marks"]
    assert [(mark["kind"], mark["name"], mark["num_sats"]) for mark in stored] == [
        mark[:3] for mark in marks()
    ]
    assert [mark["farthest_km"] for mark in stored] == pytest.approx([mark.farthest_km for mark in marks()])


def test_every_picture_and_page_that_is_linked_exists():
    links = re.findall(r"\]\(([^)]+)\)", PAGE)
    assert len(links) > len(STUDIES)
    assert all((REPOSITORY / "docs" / link).exists() for link in links)


def test_the_four_studies_and_the_readme_lead_here():
    for name in STUDIES:
        assert "(regional.md)" in (REPOSITORY / "docs" / name).read_text(encoding="utf-8")
    assert "(docs/regional.md)" in (REPOSITORY / "README.md").read_text(encoding="utf-8")
