"""The stored tables of docs/regional_ellipses.md: what must hold of every row, a sample of the designs
checked again, and that the document states what the tables say."""

import re

import numpy as np
import pytest

from walkersim.exact_coverage.ellipse_check import lowest_elevation
from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.lingering_orbits import TABLES
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.synthesis.regional_ellipses.questions import MIN_ELEVATIONS_deg, questions
from walkersim.synthesis.regional_ellipses.tables import constellation_of, region_of

ROWS = {table: read_rows(TABLES / f"{table}.csv") for table in ("fewest", "widths", "gentlest", "irregular")}
DESIGNS = [row for table in ROWS for row in ROWS[table] if row["always_above_deg"]]
COLUMNS_OF_DOCUMENT = {
    "GEO": "geostationary",
    "24 h circle": "24 h, circle",
    "24 h": "24 h, still apogee",
    "16 h": "16 h, still apogee",
    "12 h": "12 h, still apogee",
    "8 h": "8 h, still apogee",
    "24 h held": "24 h, held apogee",
    "12 h held": "12 h, held apogee",
    "12 h circle": "12 h, circle",
    "6 h circle": "6 h, circle",
}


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


def test_every_design_that_is_said_to_serve_does() -> None:
    for table in ("fewest", "widths", "gentlest"):
        for row in ROWS[table]:
            if row["always_above_deg"]:
                # The stored elevation is rounded down to a hundredth of a degree.
                assert float(row["always_above_deg"]) >= float(row["min_elevation_deg"]) - 0.01
                assert constellation_of(row).num_sats == int(row["num_sats"])


def test_sgp4_sees_every_design_as_high_as_proven() -> None:
    """On the first days. The Sun, the Moon and the small waves of the flattening move the lowest elevation by
    less than a degree; random places and moments can also miss the lowest."""
    for row in DESIGNS:
        assert float(row["sgp4_first_deg"]) > float(row["always_above_deg"]) - 0.5


def test_a_higher_elevation_never_needs_fewer_satellites() -> None:
    for table in ("fewest", "widths"):
        rows = ROWS[table]
        for earlier, later in zip(rows, rows[1:], strict=False):
            is_higher = float(later["min_elevation_deg"]) > float(earlier["min_elevation_deg"])
            if is_higher and earlier["num_sats"]:
                assert int(later["num_sats"] or 100) >= int(earlier["num_sats"])


def cell_of(row: dict[str, str]) -> str:
    """A number, with a dagger if it is that of an irregular arrangement and a star if smaller layouts are
    open, or how far the search went."""
    fewer = [
        int(other["num_sats"])
        for other in ROWS["irregular"]
        if other["serves"] == "True"
        and all(other[name] == row[name] for name in ("region", "min_elevation_deg", "orbit"))
    ]
    if fewer:
        return f"{min(fewer)}†"
    if row["num_sats"]:
        return row["num_sats"] + ("*" if row["undecided"] else "")
    return "–" if row["orbit"] == "geostationary" else f">{int(row['at_least']) - 1}"


def test_the_table_of_the_document_is_that_of_the_file() -> None:
    text = (REPOSITORY / "docs/regional_ellipses.md").read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if line.startswith("| ")]
    header = next(line for line in lines if line.startswith("| Region | GEO"))
    columns = [name.strip() for name in header.strip("|").split("|")]
    stored = {
        (row["region"], float(row["min_elevation_deg"]), row["orbit"]): cell_of(row) for row in ROWS["fewest"]
    }
    compared, elevation_deg = 0, np.nan
    for line in lines[lines.index(header) + 1 :]:
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if heading := re.fullmatch(r"\*\*Elevation (\d+)°\*\*", cells[0]):
            elevation_deg = float(heading[1])
        elif (cells[0], elevation_deg, "geostationary") in stored and len(cells) == len(columns):
            for name, cell in zip(columns, cells, strict=True):
                if name in COLUMNS_OF_DOCUMENT:
                    assert cell == stored[cells[0], elevation_deg, COLUMNS_OF_DOCUMENT[name]], line
                    compared += 1
    assert compared == 4 * 8 * len(COLUMNS_OF_DOCUMENT)
