"""docs/regional.md says what the stored tables of the four studies say."""

import json
import re

import pytest

from tests.docs.regional_page_sentences import SENTENCES
from tests.docs.regional_page_tables import TABLES, row_of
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
    "20",  # an example of a minimum elevation
    "1 2 3 4 5 6 7",  # the lines of the answer
    "20 50 20 24 16 24 6",  # below the figure; a test below checks Michibiki's 50
    "20 500 1000 20",  # the region and the notes to its table
    "5",  # how much higher the band is compared, decision D71
    "1 2027 2025 50",  # two dates, and Yaogan-50
)


NUMBER_WORDS = r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|half|third|eighth|tenth)\b"


def test_no_number_of_the_answer_or_the_quotes_hides_in_a_word():
    answer = PAGE[PAGE.index("## The answer") : PAGE.index("![")]
    quotes = PAGE[PAGE.index("These sentences the numbers carry") : PAGE.index("These they do **not**")]
    left = " ".join((answer + quotes).replace("\n> ", "\n").split())
    for sentence in sorted(SENTENCES, key=len, reverse=True):
        left = left.replace(sentence, "")
    assert re.findall(NUMBER_WORDS, left, re.IGNORECASE) == ["Two"]  # the heading about two shells


def test_what_the_page_says_of_michibiki_and_of_earlier_satellites():
    assert row_of("real_regional/beside_walker", system="Michibiki")["min_elevation_deg"] == "50.0"
    for system, name in (("Michibiki", "QZS"), ("Meridian", "MERIDIAN")):
        held = row_of("real_regional/held_systems", name=name, state="working")
        today = row_of("real_regional/service", system=system, min_elevation_deg=20)
        assert int(held["num_sats"]) < int(today["num_sats"])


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
