"""docs/regional_designs.md says what the stored tables say."""

import pytest

from tests.synthesis.regional import document_sentences as sentences
from tests.synthesis.regional import document_tables as tables
from tests.synthesis.regional.stored_rows import EDGES, ROWS, SAVINGS, SMALLEST, holds_with_sgp4
from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.regional_designs import TABLES
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.synthesis.regional.cases import REGIONS
from walkersim.synthesis.regional.outlines import MAIN_ISLANDS, OUTLINES
from walkersim.synthesis.regional.tables import is_saving

DOCUMENT = (REPOSITORY / "docs/regional_designs.md").read_text(encoding="utf-8")
TEXT = " ".join(DOCUMENT.split())


@pytest.mark.parametrize("min_elevation", tables.ELEVATIONS)
def test_the_tables_of_boxes_and_outlines_are_those_stored(min_elevation):
    assert tables.grid("outlines", tuple(OUTLINES), min_elevation) in DOCUMENT
    section = DOCUMENT[DOCUMENT.index("\n## The cases\n") :]
    lines = section[section.index(tables.ELEVATIONS[min_elevation]) :].splitlines()
    for name in REGIONS:
        line = next(line for line in lines if line.startswith(f"| {name} |"))
        stored = tables.rows_by_track("cases", name, min_elevation)
        cells = [cell.strip() for cell in line.split("|")[3:-1]]
        assert cells == [tables.cell_of_box(stored[track]) for track in tables.TRACKS]


@pytest.mark.parametrize(
    "table",
    [tables.opening_table, tables.edges_table, tables.far_ends_table, tables.smallest_table],
    ids=lambda table: table.__name__,
)
def test_the_other_tables_are_those_stored(table):
    assert table() in DOCUMENT


@pytest.mark.parametrize(
    "sentence",
    [
        sentences.to_quote(),
        f"none of {sentences.nordic_cases().split(' of ')[1]}",
        f"save something in {sentences.count_saving('outlines', MAIN_ISLANDS)} cases of twelve",
        f"saves something in {sentences.count_saving('outlines', 'New Zealand')} of its twelve cases",
        "Greenland gains nothing that can be used",
        f"more satellites than the regional design {sentences.km_range()} km higher",
        sentences.new_zealand(),
        sentences.far_islands(),
        sentences.south_of_indonesia(),
        sentences.main_islands(),
        sentences.gone(),
        sentences.planes(),
        f"{sentences.proven_smallest()} are proven",
        f"({sentences.above_90_deg()})",
        sentences.band_needs_fewer(),
        *(sentences.hold(which) for which in ("outlines", "boxes and places")),
        *(sentences.fail(which) for which in ("outlines", "boxes and places")),
        sentences.mirrored(),
    ],
    ids=lambda sentence: sentence[:40],
)
def test_the_document_says_what_the_tables_say(sentence):
    assert sentence in TEXT


def test_the_counts_in_the_text():
    assert sentences.nordic_cases() == "none of 48 cases"
    for region, number in (
        ("Greenland", "one"),
        ("Denmark", "four"),
        ("Indonesia", "two"),
        ("Uganda", "none"),
    ):
        assert sentences.count_saving("outlines", region) == number
    nordic = [
        row
        for table, row in ROWS
        if table == "outlines" and row["region"] in ("Nordic countries to the Pole", "The paper's region")
    ]
    is_open = [row["num_undecided_layouts"] != "0" for row in nordic]
    may_save_one = [row["walkers_save_at_most"] == "1" for row in nordic]
    assert (len(nordic), sum(is_open), sum(may_save_one)) == (24, 1, 1)
    narrow = [
        row
        for table, row in ROWS
        if table == "cases" and row["region"] in ("New Zealand", "Denmark", "Uganda")
    ]
    saved_pct = [float(row["saved_pct"]) for row in narrow if is_saving(row)]
    assert (len(narrow), len(saved_pct)) == (36, 4)
    assert (round(min(saved_pct)), round(max(saved_pct))) == (1, 5)
    of_places = [row for table, row in ROWS if table == "places"]
    assert (sum(map(is_saving, of_places)), len(of_places)) == (15, 36)


def test_the_numbers_named_for_single_designs():
    """Each as: satellites, those of the band, and how much higher the band needs no more."""
    named = {
        ("cases", "One place at 55° north", "25.0", "15/1"): (81, 93, 61),
        ("places", "30° north", "20.0", "15/1"): (68, 76, 49),
        ("cases", "New Zealand", "25.0", "15/1"): (226, 237, 16),
        ("cases", "New Zealand", "20.0", "15/1"): (155, 158, 7),
        ("cases", "Denmark", "25.0", "13/1"): (35, 37, 9),
        ("outlines", "Greenland", "20.0", "15/1"): (105, 111, 16),
        ("outlines", "New Zealand", "25.0", "15/1"): (198, 237, 46),
        ("outlines", "New Zealand", "25.0", "14/1"): (85, 99, 115),
    }
    for key, numbers in named.items():
        row = SAVINGS[key]
        assert tuple(int(row[name]) for name in ("regional_sats", "band_sats", "km_higher")) == numbers
    greenland = SAVINGS["outlines", "Greenland", "20.0", "15/1"]
    assert greenland["band_sats_1_km_higher"] == greenland["band_sats_5_km_higher"] == "106"
    of_boxes = [int(row["km_higher"]) for row in sentences.flown("boxes and places")]
    assert f"{min(of_boxes)} to {max(of_boxes)} km higher" in TEXT


def test_widths_and_bounds_in_the_text():
    (cut_off,) = [
        row
        for table, row in ROWS
        if (table, row["region"], row["min_elevation_deg"], row["track"])
        == ("cases", "The paper's region", "20.0", "41/3")
    ]
    assert f"The {cut_off['lower_bound']} for the paper's region on 41/3" in TEXT
    assert f"For the track at any height the bound is {cut_off['lower_bound_of_track']}" in TEXT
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
    strips = tables.rows_by_track("outlines", "Greenland", "20.0")["15/1"]
    assert f"from {strips['wide_from_deg']}° to {strips['wide_to_deg']}° north" in TEXT


def test_what_is_said_of_the_hemispheres_and_the_far_ends():
    of_new_zealand = sentences.savings_of("outlines", "New Zealand")
    only_in_the_south = [
        row for row in of_new_zealand if holds_with_sgp4(row) and float(row["sgp4_spare_deg_mirrored"]) < 0
    ]
    assert (len(only_in_the_south), len(of_new_zealand)) == (3, 7)
    of_ends = [
        int(without) <= int(row["regional_sats"])
        for region in tables.LEFT_OUT
        for row, without in tables.without_far_end(region)
    ]
    assert (sum(of_ends), len(of_ends)) == (9, 10)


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


def test_the_strips_that_a_design_covers_at_all_longitudes():
    """The latitudes that the document names, and that the strips of the region themselves are covered."""
    rows = read_rows(TABLES / "gap_latitudes.csv")
    assert all(float(row["margin_deg"]) >= 0 for row in rows)
    named = {
        ("Greenland", "15/1", "20.0"): [(59.8, 60.3)],
        ("Indonesia", "15/1", "20.0"): [(-11.0, -10.5)],
        ("Indonesia", "14/1", "25.0"): [(-11.0, -10.0)],
        ("New Zealand", "15/1", "25.0"): [(-43.1, -40.6), (-38.6, -34.4)],
        ("New Zealand", "14/1", "25.0"): [(-52.6, -52.1), (-51.1, -50.6), (-44.1, -34.4)],
        ("Denmark", "12/1", "25.0"): [(57.6, 57.8)],
    }
    for key, expected in named.items():
        open_strips = [
            (float(row["south_deg"]), float(row["north_deg"]))
            for row in rows
            if (row["region"], row["track"], row["min_elevation_deg"]) == key
            and float(row["margin_at_all_longitudes_deg"]) < 0
        ]
        joined = open_strips[:1]
        for south_deg, north_deg in open_strips[1:]:
            if joined[-1][1] == south_deg:
                joined[-1] = (joined[-1][0], north_deg)
            else:
                joined.append((south_deg, north_deg))
        assert joined == expected
