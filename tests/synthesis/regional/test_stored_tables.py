"""The stored tables of docs/regional_designs.md: what must hold of every row, and a sample of the designs
checked again."""

import math
from dataclasses import replace
from datetime import UTC, datetime

import numpy as np
import pytest
from walkersim._core import inertial_to_ecef

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.coverage import simulate_coverage
from walkersim.exact_coverage.region_check import Region, worst_point_of_region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.regional_designs import TABLES
from walkersim.propagation import CircularOrbit, earth_frame_at, sgp4_propagator
from walkersim.synthesis.regional.band_minimum import BandSearch
from walkersim.synthesis.regional.cases import REGIONS
from walkersim.synthesis.regional.command import questions
from walkersim.synthesis.regional.designs import RegionalWalker

ROWS = [(table, row) for table in ("cases", "places", "widths") for row in read_rows(TABLES / f"{table}.csv")]


def region_of(row: dict[str, str]) -> Region:
    west_deg, _ = REGIONS.get(row["region"], ((), (10.0, 10.0)))[1]
    return Region(
        (float(row["south_deg"]), float(row["north_deg"])),
        (west_deg, west_deg + float(row["width_deg"])),
        float(row["min_elevation_deg"]),
    )


def track_of(row: dict[str, str]) -> RepeatingTrack:
    return RepeatingTrack(*map(int, row["track"].split("/")))


def design_of(row: dict[str, str]) -> RegionalWalker:
    num_sats, num_planes, phasing = map(int, row["walker"].split("/"))
    return RegionalWalker(
        track_of(row),
        num_planes,
        num_sats // num_planes,
        phasing,
        float(row["inclination_deg"]),
        float(row["first_node_deg"]),
    )


def test_every_question_has_its_answer():
    asked = {(question.table, *question.key) for question in questions()}
    answered = {
        (table, row["region"], float(row["width_deg"]), float(row["min_elevation_deg"]), row["track"])
        for table, row in ROWS
    }
    assert answered == asked


def test_no_row_is_above_the_band_or_below_the_lower_bound():
    for _, row in ROWS:
        regional, band = int(row["regional_sats"]), int(row["band_sats"])
        assert int(row["lower_bound"]) <= regional <= band
        assert int(row["saved_sats"]) == band - regional <= int(row["walkers_save_at_most"])
        assert row["band_is_proven"] == "True"


def test_a_region_as_wide_as_the_distance_between_tracks_saves_nothing():
    for _, row in ROWS:
        if float(row["width_deg"]) >= track_of(row).crossing_distance_deg:
            assert int(row["saved_sats"]) == 0


SAVING = [row for _, row in ROWS if int(row["saved_sats"]) > 0]


@pytest.mark.parametrize("row", SAVING[::4], ids=lambda row: f"{row['region']}, {row['track']}")
def test_a_design_that_saves_satellites_covers_as_stored(row):
    design = design_of(row)
    worst = design.worst_point(region_of(row))
    assert math.degrees(worst.lower_bound) >= float(row["margin_deg"]) - 1e-3 >= -1e-3
    assert worst.lower_bound >= 0
    if design.orbit_height_m > 800e3:  # quick there
        assert BandSearch(region_of(row)).at(design.orbit_height_m).num_sats == int(row["band_sats"])


@pytest.mark.parametrize("table", ["cases", "places"])
def test_irregular_designs_cover_as_stored(table):
    satellites = read_rows(TABLES / f"{table}_irregular.csv")
    rows = [row for name, row in ROWS if name == table and row["irregular_sats"]]
    smaller = [row for row in rows if int(row["irregular_saved_sats"]) > 0]
    assert smaller
    for row in smaller[::3]:
        names = ("region", "width_deg", "min_elevation_deg", "track")
        orbits = [
            CircularOrbit(
                EARTH_RADIUS_EQUATOR_m + track_of(row).orbit_height_m(float(one["inclination_deg"])),
                *(
                    math.radians(float(one[name]))
                    for name in ("inclination_deg", "node_deg", "along_orbit_deg")
                ),
            )
            for one in satellites
            if all(one[name] == row[name] for name in names)
        ]
        assert len(orbits) == int(row["irregular_sats"])
        worst = worst_point_of_region(
            orbits, track_of(row), region_of(row), tolerance_deg=1.0, stop_at_gap=True
        )
        assert worst.lower_bound >= 0


@pytest.mark.parametrize(
    ("table", "region", "min_elevation", "track"),
    [
        ("cases", "One place at 55° north", "25.0", "15/1"),
        ("places", "30° north", "20.0", "15/1"),
        ("cases", "Denmark", "25.0", "13/1"),
        ("cases", "New Zealand", "25.0", "15/1"),
    ],
)
def test_it_still_serves_its_region_when_flown_with_sgp4(table, region, min_elevation, track):
    """For a day, and for a day a month later. 6 degrees further east, half-way to a place that it does not
    serve, it leaves gaps: so it is the place over the Earth that saves the satellites."""
    (row,) = [
        row
        for name, row in ROWS
        if (name, row["region"], row["min_elevation_deg"], row["track"])
        == (table, region, min_elevation, track)
    ]
    design, place = design_of(row), region_of(row)
    assert uncovered_with_sgp4(design, place, day=0) == 0
    assert uncovered_with_sgp4(design, place, day=30) == 0
    beside_it = replace(design, first_node_deg=design.first_node_deg + 6)
    assert uncovered_with_sgp4(beside_it, place, day=0) > 0


def uncovered_with_sgp4(design: RegionalWalker, region: Region, day: int) -> int:
    """Count the samples without a satellite, on a day after the start, at random moments and at places from
    edge to edge."""
    start = datetime(2025, 6, 1, tzinfo=UTC)
    to_earth = inertial_to_ecef(earth_frame_at(start, "equator_of_date"), 0.0)
    greenwich = math.atan2(to_earth[0][1], to_earth[0][0])  # from the axes of the orbits
    orbits = [
        CircularOrbit(
            orbit.radius_m,
            orbit.inclination_rad,
            orbit.ascending_node_rad + greenwich,
            orbit.argument_of_latitude_rad,
        )
        for orbit in design.orbits
    ]
    latitude_deg, longitude_deg = np.meshgrid(
        np.linspace(*region.latitude_range_deg, 5), np.linspace(*region.longitude_range_deg, 5)
    )
    coverage = simulate_coverage(
        sgp4_propagator(orbits, start),
        latitude_deg.ravel(),
        longitude_deg.ravel(),
        86400 * (day + np.sort(np.random.default_rng(4).random(10_000))),
        region.min_elevation_deg,
    )
    return int(coverage.num_uncovered_steps.sum())
