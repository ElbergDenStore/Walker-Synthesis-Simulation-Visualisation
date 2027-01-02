"""The stored tables of docs/regional_ellipses.md: what must hold of every row, a sample of the designs
checked again, and that the document states what the tables say."""

from collections.abc import Callable

import pytest

from tests.synthesis.regional_ellipses.document_tables import DOCUMENT_TABLES
from walkersim.exact_coverage.ellipse_check import lowest_elevation
from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.lingering_orbits import TABLES
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.synthesis.regional_ellipses.questions import MIN_ELEVATIONS_deg, questions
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
