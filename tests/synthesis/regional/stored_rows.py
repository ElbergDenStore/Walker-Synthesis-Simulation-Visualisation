"""The stored tables of regional designs, for the tests of the tables and of the document about them."""

from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.regional_designs import TABLES

QUESTIONS = ("cases", "places", "widths", "outlines")
"""The tables with a row for each question that was searched."""
NAMED_AT_THE_TOP = (
    ("One place at 55° north", "25.0", "15/1"),
    ("30° north", "20.0", "15/1"),
    ("Denmark", "25.0", "13/1"),
    ("New Zealand", "25.0", "15/1"),
)
"""Designs of boxes and places that the document begins with."""
ROWS = [(table, row) for table in QUESTIONS for row in read_rows(TABLES / f"{table}.csv")]
SMALLEST = read_rows(TABLES / "smallest_of_track.csv")
