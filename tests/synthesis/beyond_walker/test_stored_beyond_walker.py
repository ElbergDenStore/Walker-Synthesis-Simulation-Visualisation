"""The tables of docs/regional_beyond_walker.md, checked as they are stored."""

from pathlib import Path

import pytest
from walkersim._core import CircularOrbit

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.region_check import Region, worst_point_of_region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.csv_table import read_rows
from walkersim.synthesis.beyond_walker.questions import TABLES as QUESTIONS
from walkersim.synthesis.beyond_walker.questions import band_named, box_named
from walkersim.synthesis.beyond_walker.tables import orbit_of
from walkersim.synthesis.regional.band_minimum import BandSearch
from walkersim.synthesis.regional.tables import track_of

TABLES = Path("data/beyond_walker")
FOUND = {
    "irregular": [row for row in read_rows(TABLES / "irregular.csv") if row["irregular_sats"]],
    "locked": [row for row in read_rows(TABLES / "locked.csv") if row["covers"] == "yes"],
}


def satellites_of(table: str, row: dict[str, str]) -> list[CircularOrbit]:
    """Return the stored orbits of a design: the satellites with the same question and region."""
    names = ("region", "min_elevation_deg", "track", "flies", "lower_track", "higher_track", "which")
    return [
        orbit_of(one)
        for one in read_rows(TABLES / f"{table}_satellites.csv")
        if all(one[name] == row[name] for name in names if name in one)
    ]


def region_of(row: dict[str, str]) -> Region:
    """Return the region as the table gives it, without the names in the program."""
    return Region(
        (float(row["south_deg"]), float(row["north_deg"])),
        (float(row["west_deg"]), float(row["east_deg"])),
        float(row["min_elevation_deg"]),
    )


@pytest.mark.parametrize("row", FOUND["irregular"], ids=lambda row: f"{row['region']}, {row['track']}")
def test_an_irregular_design_covers_its_region_as_stored(row):
    orbits = satellites_of("irregular", row)
    assert len(orbits) == int(row["irregular_sats"]) < int(row["fewer_than"])
    assert int(row["lower_bound"]) <= len(orbits)
    region = region_of(row)
    assert region == box_named(row["region"], float(row["min_elevation_deg"]))
    worst = worst_point_of_region(orbits, track_of(row), region, tolerance_deg=1.0, stop_at_gap=True)
    assert worst.lower_bound >= 0


@pytest.mark.parametrize("row", FOUND["locked"], ids=lambda row: f"{row['region']}, {row['which']}")
def test_a_design_found_beside_the_locked_pairs_covers_as_stored(row):
    """Only designs of the lower shell alone were found, so the check for one shell decides them."""
    assert row["which"] == "lower only"
    orbits = satellites_of("locked", row)
    assert len(orbits) == int(row["lower_sats"]) < int(row["lower_alone_sats"])
    region = region_of(row)
    assert region == box_named(row["region"], float(row["min_elevation_deg"]))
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


def test_the_savings_are_those_of_the_stored_designs():
    rows = read_rows(TABLES / "savings.csv")
    assert len(rows) == len(FOUND["irregular"]) + len(FOUND["locked"])
    for row in rows:
        assert int(row["band_sats"]) >= int(row["band_sats_1_km_higher"]) >= int(row["band_sats_5_km_higher"])
        assert int(row["sats"]) < int(row["band_sats_5_km_higher"])
        assert int(row["planes"]) == int(row["sats"])


def test_the_bands_of_the_first_lines_need_as_many_as_stated():
    """Denmark and the place at 35 degrees, where the band's minimum takes some seconds."""
    for name, track, band_sats in (("Denmark", "15/1", 77), ("One place at 35° north", "15/1", 78)):
        (row,) = (
            row
            for row in FOUND["irregular"]
            if (row["region"], row["track"], row["min_elevation_deg"]) == (name, track, "20.0")
        )
        height_m = satellites_of("irregular", row)[0].radius_m - EARTH_RADIUS_EQUATOR_m
        assert BandSearch(region_of(row)).at(height_m).num_sats == band_sats == int(row["band_sats"])


def test_no_pair_that_shares_out_a_band_is_worth_it():
    for row in read_rows(TABLES / "splits.csv"):
        assert row["is_proven"] == "True"
        assert 1 < float(row["cost_at_least_if_both_slip"]) <= float(row["cost"]) + 5e-4


@pytest.mark.parametrize("table", ["mixtures", "splits", "irregular", "locked_room", "locked"])
def test_every_question_has_its_row(table):
    stored = read_rows(TABLES / f"{table}.csv")
    for question in QUESTIONS[table]():
        key = {name: str(value) for name, value in question.key.items()}
        assert sum(key.items() <= row.items() for row in stored) == 1


def test_regions_are_boxes_with_their_latitudes():
    assert band_named("Indonesia", 20.0).latitude_range_deg == (0.0, 11.0)
    assert band_named("New Zealand", 20.0) == Region((34.4, 52.6), (0.0, 360.0), 20.0)
