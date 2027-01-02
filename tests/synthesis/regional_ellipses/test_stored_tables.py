"""The stored tables of docs/regional_ellipses.md: what must hold of every row, a sample of the designs
checked again, and that the document states what the tables say."""

import re
from collections.abc import Callable

import pytest

from tests.synthesis.regional_ellipses.document_tables import DOCUMENT_TABLES, KINDS_IN_DOCUMENT
from walkersim.exact_coverage.ellipse_check import lowest_elevation, regular_constellation
from walkersim.exact_coverage.ellipse_pattern import Layout
from walkersim.geometry.repeating_ellipse import RepeatingEllipse
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.lingering_orbits import TABLES
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.synthesis.regional_ellipses.questions import REGIONS, MIN_ELEVATIONS_deg, questions
from walkersim.synthesis.regional_ellipses.tables import constellation_of, region_of

ROWS = {table: read_rows(TABLES / f"{table}.csv") for table in ("fewest", "widths", "gentlest", "irregular")}
DESIGNS = [row for table in ROWS for row in ROWS[table] if row["always_above_deg"]]


def test_every_question_has_its_answer() -> None:
    for table in ("fewest", "widths"):
        asked = {
            (question.name, question.region.width_deg, question.orbit, elevation_deg)
            for question in questions()
            if question.table == table
            for elevation_deg in MIN_ELEVATIONS_deg
        }
        answered = {
            (
                row["region"],
                float(row["east_deg"]) - float(row["west_deg"]),
                row["orbit"],
                float(row["min_elevation_deg"]),
            )
            for row in ROWS[table]
        }
        assert answered == asked


@pytest.mark.parametrize("row", DESIGNS[::12], ids=lambda row: f"{row['region']}, {row['orbit']}")
def test_a_stored_design_keeps_a_satellite_as_high_as_stated(row: dict[str, str]) -> None:
    lowest = lowest_elevation(constellation_of(row), region_of(row))
    assert lowest.proven_deg == pytest.approx(float(row["always_above_deg"]), abs=0.011)


def test_every_design_that_is_said_to_serve_stands_high_enough() -> None:
    """By what is stored. A sample is proven again in the test above."""
    for table in ("fewest", "widths", "gentlest"):
        for row in ROWS[table]:
            if row["always_above_deg"]:
                # The stored elevation is rounded down to a hundredth of a degree.
                assert float(row["always_above_deg"]) >= float(row["min_elevation_deg"]) - 0.01
                assert constellation_of(row).num_sats == int(row["num_sats"])


def test_sgp4_never_sees_a_design_much_lower_than_proven() -> None:
    """On the first days. The Sun, the Moon and the small waves of the flattening can take 0.3 degrees.
    Upwards there is no limit, because random places and moments can miss the lowest."""
    for row in DESIGNS:
        assert float(row["sgp4_first_deg"]) >= float(row["always_above_deg"]) - 0.3, row


def test_a_higher_elevation_never_needs_fewer_satellites() -> None:
    for table in ("fewest", "widths"):
        rows = ROWS[table]
        for earlier, later in zip(rows, rows[1:], strict=False):
            is_higher = float(later["min_elevation_deg"]) > float(earlier["min_elevation_deg"])
            if is_higher and earlier["num_sats"]:
                assert int(later["num_sats"] or 100) >= int(earlier["num_sats"])


@pytest.mark.parametrize("table", DOCUMENT_TABLES, ids=lambda table: table.__name__)
def test_a_table_of_the_document_is_what_the_files_say(table: Callable[[], str]) -> None:
    text = (REPOSITORY / "docs/regional_ellipses.md").read_text(encoding="utf-8")
    assert table() in text, "make it again: python -m tests.synthesis.regional_ellipses.document_tables"


CIRCLE, HELD_24_h, HELD_12_h = "24 h, circle", "24 h, held apogee", "12 h, held apogee"
NEAR_MISSES = [
    ("One place at 35° north", HELD_12_h, "25.0", Layout(1, 2, 0), (0.7411, 91.35, 269.89, 3.87), 24.57),
    ("Greenland", HELD_12_h, "60.0", Layout(3, 1, 1), (0.7411, 79.45, 269.4, 138.79), 59.25),
    ("New Zealand", HELD_12_h, "25.0", Layout(1, 2, 0), (0.7411, 91.35, 90.02, 83.48), 23.86),
    (
        "Nordic countries to the Pole",
        HELD_24_h,
        "60.0",
        Layout(2, 1, 1),
        (0.7002, 76.09, 269.61, 71.96),
        57.9,
    ),
    ("The paper's region", HELD_24_h, "60.0", Layout(2, 1, 1), (0.6605, 75.04, 270.0, 70.17), 58.33),
    ("Denmark", CIRCLE, "25.0", Layout(2, 1, 1), (0.0, 0.01, 0.0, 11.6), 24.22),
    ("Denmark", HELD_24_h, "25.0", Layout(1, 1, 0), (0.0, 0.0, 0.0, 11.6), 24.22),
]
"""The best orbits known for the patterns with a star in the document: region, kind of orbit, minimum
elevation, pattern, orbit (eccentricity, inclination, argument of perigee and the node of the first satellite
in degrees), and the elevation that it always keeps. An optimiser found them, begun from orbits of an
independent referee."""


@pytest.mark.parametrize("near_miss", NEAR_MISSES, ids=lambda one: f"{one[0]}, {one[1]}")
def test_an_open_case_falls_short_by_as_much_as_the_document_says(near_miss) -> None:
    """These orbits come as close as those in `undecided` or closer, and still fall short, by 0.4 to 2.1
    degrees: the document says that these cases may be decided either way."""
    name, orbit, elevation, layout, angles, reached_deg = near_miss
    eccentricity, inclination_deg, perigee_deg, node_deg = angles
    track = RepeatingTrack(2 if orbit == HELD_12_h else 1)
    ellipse = RepeatingEllipse(track, eccentricity, inclination_deg, perigee_deg)
    lowest = lowest_elevation(regular_constellation(ellipse, layout, node_deg), REGIONS[name])
    assert lowest.proven_deg == pytest.approx(reached_deg, abs=0.02)
    assert 0.4 <= float(elevation) - lowest.proven_deg <= 2.11
    (row,) = [
        row
        for row in ROWS["fewest"]
        if (row["region"], row["orbit"], row["min_elevation_deg"]) == (name, orbit, elevation)
    ]
    (by_search,) = re.findall(r"\((.*?)\)", row["undecided"])
    assert float(by_search) <= reached_deg + 0.01


def test_every_star_of_the_document_is_among_the_near_misses() -> None:
    """A star stands beside a number of `fewest.csv`. And by the file alone they fall short by 0.5 to 2.5
    degrees, which the document says too."""
    shown = set(KINDS_IN_DOCUMENT.values())
    starred = [
        row
        for row in ROWS["fewest"]
        if row["num_sats"] and row["undecided"] and row["orbit"] in shown and row["orbit"][:4] != "16 h"
    ]
    cases = {(row["region"], row["orbit"], row["min_elevation_deg"]) for row in starred}
    assert cases == {near_miss[:3] for near_miss in NEAR_MISSES}
    short = [
        float(row["min_elevation_deg"]) - float(re.findall(r"\((.*?)\)", row["undecided"])[0])
        for row in starred
    ]
    assert (round(min(short), 1), round(max(short), 1)) == (0.5, 2.5)
