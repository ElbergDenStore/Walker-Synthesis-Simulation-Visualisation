"""The stored tables of docs/regional_designs.md: what must hold of every row, and a sample of the designs
checked again."""

import math
from dataclasses import replace

import numpy as np
import pytest

from tests.exact_coverage.test_region_check import elevations_deg
from tests.synthesis.regional.stored_rows import NAMED_AT_THE_TOP, ROWS, SMALLEST
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.exact_check import ZoneRequirement, check_exactly
from walkersim.exact_coverage.region_check import Region, worst_point_of_region
from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.regional_designs import TABLES
from walkersim.propagation import CircularOrbit
from walkersim.synthesis.regional.band_minimum import BandSearch
from walkersim.synthesis.regional.cases import REGIONS, OnTrack
from walkersim.synthesis.regional.command import questions
from walkersim.synthesis.regional.sgp4_flight import LATER_DAY, lowest_elevation_deg
from walkersim.synthesis.regional.tables import design_of, is_saving, region_of, track_of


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


def test_the_design_for_a_wide_region_covers_its_whole_band():
    """The search does not look at regions as wide as the distance between tracks at every latitude, by the
    argument of `walker_search.py`. What the table gives for them must be a design for the band."""
    wide = [
        row
        for table, row in ROWS
        if region_of(table, row).narrowest_deg >= track_of(row).crossing_distance_deg
        and row["on_track"] == OnTrack.YES
    ]
    assert len(wide) > 20
    for row in wide:
        assert int(row["saved_sats"]) == 0
    for row in wide[::4]:
        zone = ZoneRequirement(
            (float(row["south_deg"]), float(row["north_deg"])), float(row["min_elevation_deg"])
        )
        assert check_exactly(design_of(row).as_band_design(), zone).is_covered


SAVING = [(table, row) for table, row in ROWS if is_saving(row)]
NAMES = [f"{table}, {row['region']}, {row['track']}" for table, row in SAVING]


@pytest.mark.parametrize(("table", "row"), SAVING[::4], ids=NAMES[::4])
def test_a_design_that_saves_satellites_covers_as_stored(table, row):
    design, region = design_of(row), region_of(table, row)
    worst = design.worst_point(region)
    assert math.degrees(worst.lower_bound) >= float(row["margin_deg"]) - 1e-3 >= -1e-3
    assert worst.lower_bound >= 0
    if design.orbit_height_m > 800e3:  # quick there
        assert BandSearch(region).at(design.orbit_height_m).num_sats == int(row["band_sats"])


def test_random_places_of_an_outline_always_see_a_satellite():
    """Of every design for an outline that saves satellites, with formulas that the package does not use."""
    random = np.random.default_rng(12)
    of_outlines = [row for table, row in ROWS if table == "outlines" and is_saving(row)]
    assert of_outlines
    for row in of_outlines:
        design, region = design_of(row), region_of("outlines", row)
        strips = [region.strips[number] for number in random.integers(len(region.strips), size=20_000)]
        south_deg, north_deg = np.array([strip.latitude_range_deg for strip in strips]).T
        west_deg, east_deg = np.array([strip.longitude_range_deg for strip in strips]).T
        phase_rad = random.uniform(0, 2 * math.pi * design.track.turns, len(strips))
        places_deg = random.uniform(south_deg, north_deg), random.uniform(west_deg, east_deg)
        seen_deg = elevations_deg(design.orbits, design.track, *places_deg, phase_rad)
        assert seen_deg.min() >= region.min_elevation_deg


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
            orbits, track_of(row), region_of(table, row), tolerance_deg=1.0, stop_at_gap=True
        )
        assert worst.lower_bound >= 0


FLOWN = [
    (table, row)
    for table, row in ROWS
    if (table, row["region"], row["min_elevation_deg"], row["track"]) in NAMED_AT_THE_TOP
]


@pytest.mark.parametrize(("table", "row"), FLOWN, ids=lambda value: str(value)[:60])
def test_it_is_the_place_over_the_earth_that_saves_the_satellites(table, row):
    """Flown with SGP4, the designs named at the top of the document that leave no gap there serve their regions
    on the first day and a month later. 6 degrees further east each of them leaves a gap."""
    design, region = design_of(row), region_of(table, row)
    for day in (0, LATER_DAY):
        assert lowest_elevation_deg(design, region, day) >= region.min_elevation_deg
    beside_it = replace(design, first_node_deg=design.first_node_deg + 6)
    assert lowest_elevation_deg(beside_it, region, day=0) < region.min_elevation_deg


def test_every_saving_has_its_worth():
    savings = read_rows(TABLES / "savings.csv")
    names = ("region", "min_elevation_deg", "track", "regional_sats", "band_sats")
    expected = [
        (table, *(row[name] for name in names)) for table, row in ROWS if table != "widths" and is_saving(row)
    ]
    assert sorted(expected) == sorted((row["table"], *(row[name] for name in names)) for row in savings)
    row = next(row for row in savings if row["region"] == "Denmark")
    region = Region((54.6, 57.8), (8.0, 15.2), float(row["min_elevation_deg"]))
    enough_m = float(row["band_as_few_at_km"]) * 1e3
    assert BandSearch(region).at(enough_m + 100).num_sats <= int(row["regional_sats"])
    assert BandSearch(region).at(enough_m - 1100).num_sats > int(row["regional_sats"])


def test_every_row_has_the_smallest_design_of_its_track():
    names = ("region", "width_deg", "min_elevation_deg", "track")
    stored = {(table, *(row[name] for name in names)): row for table, row in ROWS}
    assert {(row["table"], *(row[name] for name in names)) for row in SMALLEST} == set(stored)
    for row in SMALLEST:
        beside = stored[(row["table"], *(row[name] for name in names))]
        smallest = int(row["smallest_sats"])
        assert int(beside["lower_bound_of_track"]) <= smallest
        if beside["on_track"] == OnTrack.YES:
            assert smallest <= int(beside["regional_sats"])
        if row["at_least"]:
            assert int(row["at_least"]) <= smallest
            assert (row["status"] == "proven smallest") == (int(row["at_least"]) == smallest)


@pytest.mark.parametrize("row", SMALLEST[::7], ids=lambda row: f"{row['region']}, {row['track']}")
def test_the_smallest_design_of_a_track_covers_as_stored(row):
    names = ("region", "width_deg", "min_elevation_deg", "track")
    (asked,) = [
        one for table, one in ROWS if table == row["table"] and all(one[name] == row[name] for name in names)
    ]
    design, region = design_of(row), region_of(row["table"], asked)
    assert design.worst_point(region, tolerance_deg=1.0, stop_at_gap=True).lower_bound >= 0
    zone = ZoneRequirement(region.latitude_range_deg, region.min_elevation_deg)
    assert check_exactly(design.as_band_design(), zone).is_covered == (row["serves_whole_band"] == "True")


def test_width_alone_is_not_enough():
    """The design for New Zealand covers that box, and all longitudes of the middle of its latitudes. So it
    serves a region that is 360 degrees wide, but not at every latitude, with fewer satellites than the band
    needs."""
    (row,) = [row for table, row in FLOWN if (table, row["region"]) == ("cases", "New Zealand")]
    everywhere = Region((-50.5, -39.0), (-180.0, 180.0), 25.0)
    design = design_of(row)
    assert design.worst_point(everywhere, tolerance_deg=1.0, stop_at_gap=True).lower_bound >= 0
    zone = ZoneRequirement(REGIONS["New Zealand"][0], 25.0)
    assert check_exactly(design.as_band_design(), zone).has_gap
