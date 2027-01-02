"""The tables of docs/regional_beyond_walker.md, checked as they are stored."""

import math
from pathlib import Path

import pytest
from walkersim._core import CircularOrbit

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.region_check import Region, worst_point_of_region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.csv_table import read_rows
from walkersim.synthesis.regional.band_minimum import BandSearch
from walkersim.synthesis.regional.more_questions import TABLES as QUESTIONS
from walkersim.synthesis.regional.more_questions import band_named, box_named
from walkersim.synthesis.regional.tables import track_of

TABLES = Path("data/regional_more")
FOUND = {
    "irregular": [row for row in read_rows(TABLES / "irregular.csv") if row["irregular_sats"]],
    "locked": [row for row in read_rows(TABLES / "locked.csv") if row["covers"] == "yes"],
}


def satellites_of(table: str, row: dict[str, str]) -> list[CircularOrbit]:
    """Return the stored orbits of a design: the rows that begin with the same question."""
    satellites = read_rows(TABLES / f"{table}_satellites.csv")
    key = [
        name
        for name in satellites[0]
        if not name.endswith(("radius_m", "inclination_deg", "node_deg", "orbit_deg"))
    ]
    return [
        CircularOrbit(
            float(one["orbit_radius_m"]),
            *(math.radians(float(one[name])) for name in ("inclination_deg", "node_deg", "along_orbit_deg")),
        )
        for one in satellites
        if all(one[name] == row[name] for name in key)
    ]


@pytest.mark.parametrize("row", FOUND["irregular"], ids=lambda row: f"{row['region']}, {row['track']}")
def test_an_irregular_design_covers_its_region_as_stored(row):
    orbits = satellites_of("irregular", row)
    assert len(orbits) == int(row["irregular_sats"]) < int(row["fewer_than"])
    assert int(row["lower_bound"]) <= len(orbits)
    region = box_named(row["region"], float(row["min_elevation_deg"]))
    worst = worst_point_of_region(orbits, track_of(row), region, tolerance_deg=1.0, stop_at_gap=True)
    assert worst.lower_bound >= 0
    height_m = orbits[0].radius_m - EARTH_RADIUS_EQUATOR_m
    if height_m > 800e3:  # quick there
        assert BandSearch(region).at(height_m).num_sats == int(row["band_sats"])


@pytest.mark.parametrize("row", FOUND["locked"], ids=lambda row: f"{row['region']}, {row['which']}")
def test_a_design_found_beside_the_locked_pairs_covers_as_stored(row):
    """Only designs of the lower shell alone were found, so the check for one shell decides them."""
    assert row["which"] == "lower only"
    orbits = satellites_of("locked", row)
    assert len(orbits) == int(row["lower_sats"]) < int(row["lower_alone_sats"])
    region = box_named(row["region"], float(row["min_elevation_deg"]))
    track = RepeatingTrack(*map(int, row["lower_track"].split("/")))
    worst = worst_point_of_region(
        orbits, track, region, sats_per_track=1, tolerance_deg=1.0, stop_at_gap=True
    )
    assert worst.lower_bound >= 0


def test_no_irregular_design_for_a_whole_band_was_found():
    """If this changes, the document has to say so."""
    rows = read_rows(TABLES / "band_from_lower.csv")
    assert len(rows) == 28
    assert not any(row["irregular_from_km"] for row in rows)


def test_no_pair_that_shares_out_a_band_is_worth_it():
    for row in read_rows(TABLES / "splits.csv"):
        assert row["is_proven"] == "True"
        assert 1 < float(row["cost_at_least"]) <= float(row["cost"]) + 5e-4


@pytest.mark.parametrize("table", ["mixtures", "splits", "irregular", "locked_room", "locked"])
def test_every_question_has_its_row(table):
    stored = read_rows(TABLES / f"{table}.csv")
    for question in QUESTIONS[table]():
        key = {name: str(value) for name, value in question.key.items()}
        assert sum(key.items() <= row.items() for row in stored) == 1


def test_regions_are_boxes_with_their_latitudes():
    assert band_named("Indonesia", 20.0).latitude_range_deg == (0.0, 11.0)
    assert band_named("New Zealand", 20.0) == Region((34.4, 52.6), (0.0, 360.0), 20.0)
