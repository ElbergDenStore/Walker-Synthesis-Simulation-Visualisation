"""The tables of docs/regional_beyond_walker.md, checked as they are stored."""

import math
from pathlib import Path

import numpy as np
import pytest
from walkersim._core import CircularOrbit

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.margin import margin_geometry
from walkersim.exact_coverage.region_check import Region, worst_point_of_region
from walkersim.exact_coverage.worst_point import Pattern, find_worst_point
from walkersim.orbit_history.csv_table import read_rows
from walkersim.synthesis.regional.band_minimum import BandSearch
from walkersim.synthesis.regional.more_questions import TABLES as QUESTIONS
from walkersim.synthesis.regional.more_questions import band_named, box_named
from walkersim.synthesis.regional.tables import track_of

TABLES = Path("data/regional_more")
FOUND = {
    "irregular": [row for row in read_rows(TABLES / "irregular.csv") if row["irregular_sats"]],
    "band_from_lower": [row for row in read_rows(TABLES / "band_from_lower.csv") if row["irregular_from_km"]],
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


@pytest.mark.parametrize(
    "row", FOUND["band_from_lower"], ids=lambda row: f"{row['region']}, {row['num_sats']}"
)
def test_an_irregular_design_covers_its_whole_band_as_stored(row):
    orbits = satellites_of("band_from_lower", row)
    band = band_named(row["region"], float(row["min_elevation_deg"]))
    assert len(orbits) == int(row["num_sats"]) < int(row["walker_sats_there"])
    assert BandSearch(band).at(orbits[0].radius_m - EARTH_RADIUS_EQUATOR_m).num_sats == int(
        row["walker_sats_there"]
    )
    # All longitudes and a whole turn: nothing is assumed about how the design repeats.
    worst = find_worst_point(
        Pattern(orbits, np.eye(3)),
        margin_geometry(orbits[0].radius_m, band.min_elevation_deg, band.latitude_range_deg),
        latitude_range=tuple(np.radians(band.latitude_range_deg).tolist()),
        longitude_range=(0.0, 2 * math.pi),
        phase_range=(0.0, 2 * math.pi),
        tolerance=math.radians(1.0),
        stop_at_gap=True,
    )
    assert worst.lower_bound >= 0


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
