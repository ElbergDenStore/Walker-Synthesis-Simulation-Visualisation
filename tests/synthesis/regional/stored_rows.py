"""The stored tables of regional designs, for the tests of the tables and of the document about them."""

from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.regional_designs import TABLES
from walkersim.synthesis.regional.sgp4_flight import LATER_DAY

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
SAVINGS = {
    (row["table"], row["region"], row["min_elevation_deg"], row["track"]): row
    for row in read_rows(TABLES / "savings.csv")
}
EDGES = read_rows(TABLES / "edges.csv")
KINDS = {
    (row["table"], row["region"], row["min_elevation_deg"], row["track"]): row
    for row in read_rows(TABLES / "kinds.csv")
}


def saved(row: dict[str, str], km_higher: int = 0) -> int:
    """Satellites that a design of `savings.csv` saves against the band, at its height or a little higher."""
    band = row["band_sats"] if km_higher == 0 else row[f"band_sats_{km_higher}_km_higher"]
    return max(int(band) - int(row["regional_sats"]), 0)


def sgp4_spare_deg(row: dict[str, str]) -> float:
    """By how much the lowest elevation found with SGP4 is above the limit, on the worse of the two days."""
    return min(float(row["sgp4_spare_deg_day_0"]), float(row[f"sgp4_spare_deg_day_{LATER_DAY}"]))


def holds_with_sgp4(row: dict[str, str]) -> bool:
    """Whether no gap was found on those days."""
    return sgp4_spare_deg(row) >= 0
