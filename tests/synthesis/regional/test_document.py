"""docs/regional_designs.md and the README of the tables say what the stored tables say."""

import re

import pytest

from tests.synthesis.regional import document_sentences as sentences
from tests.synthesis.regional import document_tables as tables
from tests.synthesis.regional.stored_rows import EDGES, ROWS, SMALLEST
from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.regional_designs import TABLES
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.synthesis.regional.cases import REGIONS
from walkersim.synthesis.regional.outlines import BOXES, MAIN_ISLANDS, OUTLINES, outline
from walkersim.synthesis.regional.tables import is_saving

DOCUMENT = (REPOSITORY / "docs/regional_designs.md").read_text(encoding="utf-8")
TEXT = " ".join(DOCUMENT.split())
README = (TABLES / "README.md").read_text(encoding="utf-8")

ANSWER = [
    sentences.what_is_left(),
    sentences.new_zealand(),
    sentences.main_islands(),
    sentences.greenland(),
    sentences.nordic_cases(),
    sentences.one_place(),
    f"{sentences.km_range(MAIN_ISLANDS)} for the main islands of New Zealand, "
    f"{sentences.km_range(*OUTLINES)} for all outlines",
    f"in the north {sentences.lost_in_the_north()} of its "
    f"{len(sentences.savings_of(*sentences.NEW_ZEALAND))} designs would have a gap",
    sentences.to_quote(),
]
"""All of "The answer" that holds a number from the tables."""


@pytest.mark.parametrize("min_elevation", tables.ELEVATIONS)
def test_the_tables_of_outlines_and_boxes_are_those_stored(min_elevation):
    assert tables.grid("outlines", tuple(OUTLINES), min_elevation) in DOCUMENT
    assert tables.grid("cases", tables.BOXES_SHOWN, min_elevation) in DOCUMENT


@pytest.mark.parametrize(
    "table",
    [tables.opening_table, tables.kinds_table, tables.far_ends_table],
    ids=lambda table: table.__name__,
)
def test_the_other_tables_are_those_stored(table):
    assert table() in DOCUMENT


@pytest.mark.parametrize(
    "sentence",
    [
        *ANSWER,
        sentences.kinds(),
        sentences.gone(),
        sentences.planes(),
        sentences.few_planes(),
        sentences.far_ends(),
        sentences.south_of_greenland(),
        sentences.places(),
        sentences.smallest_of_track(),
        f"{sentences.flown('outlines')} and {sentences.flown('boxes and places')} show no gap",
        sentences.hemispheres(),
    ],
    ids=lambda sentence: sentence[:40],
)
def test_the_document_says_what_the_tables_say(sentence):
    assert sentence in TEXT


def test_every_other_number_of_the_answer_is_checked_here():
    """What is left of "The answer" without the sentences made from the tables."""
    answer = TEXT[TEXT.index("## The answer") : TEXT.index("## Words")]
    for sentence in sorted(ANSWER, key=len, reverse=True):
        assert sentence in answer
        answer = answer.replace(sentence, "")
    assert re.findall(r"(?<![A-Z])[0-9]+", answer) == ["3", "5", "4", "5"]
    (south_of_main, _), _ = BOXES[MAIN_ISLANDS]
    strips = outline("New Zealand", 20.0).strips
    far = [south_of_main - strip.latitude_range_deg[1] for strip in strips[:3]]  # the two groups of islands
    assert "3 to 5° further south" in answer
    assert 2.5 < min(far) < 3.5
    assert 4.5 < south_of_main - strips[0].latitude_range_deg[0] < 5.5
    widths_deg = sorted(strip.width_deg for strip in outline("Uganda", 20.0).strips)
    assert "Uganda is 4 to 5° wide at most latitudes" in answer
    assert sum(3.5 < width_deg < 5.5 for width_deg in widths_deg) > 0.8 * len(widths_deg)


def test_no_box_saves_but_those_shown():
    saving = {row["region"] for table, row in ROWS if table == "cases" and is_saving(row)}
    assert saving == set(tables.BOXES_SHOWN)


def test_widths_in_the_text():
    widths = {
        float(row["latitude_deg"]): float(row["west_to_east_deg"])
        for row in read_rows(TABLES / "outline_widths.csv")
        if row["country"] == "Greenland"
    }
    wide = [latitude for latitude, width in widths.items() if width >= 24]
    assert len(wide) == round((max(wide) - min(wide)) * 10) + 1  # no narrow latitude between them
    assert (
        f"Greenland is {widths[60.0]:g}° wide at 60° north and wider than 24° only from {min(wide):g}° to "
        f"{max(wide):g}° north" in TEXT
    )


def test_the_readme_has_the_place_of_every_region():
    for name, ranges_deg in REGIONS.items():
        cells = next(line for line in README.splitlines() if line.startswith(f"| {name} |")).split("|")[2:4]
        written = [[float(edge) for edge in cell.split(" to ")] for cell in cells]
        assert written == [pytest.approx(list(edges), abs=1e-4) for edges in ranges_deg]


def test_the_counts_in_the_readme():
    of_cases = [row for table, row in ROWS if table == "cases" and not is_saving(row)]
    at_most = [row["walkers_save_at_most"] for row in of_cases]
    assert (at_most.count("0"), at_most.count("1"), len(at_most)) == (89, 3, 92)
    names = ("Nordic countries to the Pole", "The paper's region")
    nordic = [row for table, row in ROWS if table == "outlines" and row["region"] in names]
    is_open = {
        (row["region"], row["track"], row["min_elevation_deg"])
        for row in nordic
        if row["walkers_save_at_most"] != "0" or row["num_undecided_layouts"] != "0"
    }
    assert is_open == {("The paper's region", "15/1", "20.0"), ("The paper's region", "12/1", "25.0")}
    assert len(nordic) == 24
    (cut_off,) = [
        row
        for table, row in ROWS
        if (table, row["region"], row["min_elevation_deg"], row["track"])
        == ("cases", "The paper's region", "20.0", "41/3")
    ]
    assert (cut_off["lower_bound"], cut_off["lower_bound_of_track"]) == ("46", "37")
    assert f"in any of the {len(ROWS)} rows" in " ".join(README.split())


def test_every_minimum_for_fewer_latitudes_is_proven():
    assert all(row["is_proven"] == "True" for row in EDGES)


def test_only_the_nordic_star_is_smaller_than_the_smallest_delta():
    smaller = {
        (row["region"], row["track"], row["star_sats_at_90_deg"], row["smallest_sats"])
        for row in SMALLEST
        if int(row["star_sats_at_90_deg"]) < int(row["smallest_sats"])
    }
    name = "Nordic countries to the Pole"
    assert smaller == {(name, "15/1", "140", "144"), (name, "15/1", "200", "209")}
