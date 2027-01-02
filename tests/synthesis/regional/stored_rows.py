"""The stored tables of regional designs, for the tests of the tables and of the document about them."""

from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.regional_designs import TABLES

QUESTIONS = ("cases", "places", "widths", "outlines")
"""The tables with a row for each question that was searched."""
NAMED_AT_THE_TOP = (
    ("cases", "One place at 55° north", "25.0", "15/1"),
    ("places", "30° north", "20.0", "15/1"),
    ("cases", "Denmark", "25.0", "13/1"),
    ("cases", "New Zealand", "25.0", "15/1"),
    ("outlines", "New Zealand", "25.0", "14/1"),
)
"""Designs that the document begins with: table, region, elevation and track."""
ROWS = [(table, row) for table in QUESTIONS for row in read_rows(TABLES / f"{table}.csv")]
SMALLEST = read_rows(TABLES / "smallest_of_track.csv")
