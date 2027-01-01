"""The stored tables of docs/regional_designs.md: what must hold of every row, and a sample of the designs
checked again."""

import math
from dataclasses import replace

import pytest

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.exact_check import ZoneRequirement, check_exactly
from walkersim.exact_coverage.region_check import Region, worst_point_of_region
from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.regional_designs import TABLES
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.propagation import CircularOrbit
from walkersim.synthesis.regional.band_minimum import BandSearch
from walkersim.synthesis.regional.cases import REGIONS, OnTrack
from walkersim.synthesis.regional.command import questions
from walkersim.synthesis.regional.savings import LATER_DAY, lowest_elevation_deg
from walkersim.synthesis.regional.tables import design_of, region_of, track_of

DOCUMENT = REPOSITORY / "docs/regional_designs.md"
TRACKS_IN_DOCUMENT = ("15/1", "14/1", "41/3", "27/2", "13/1", "12/1")
NAMED_AT_THE_TOP = (
    ("One place at 55° north", "25.0", "15/1"),
    ("30° north", "20.0", "15/1"),
    ("Denmark", "25.0", "13/1"),
    ("New Zealand", "25.0", "15/1"),
)
ROWS = [(table, row) for table in ("cases", "places", "widths") for row in read_rows(TABLES / f"{table}.csv")]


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


FLOWN = [
    row
    for table, row in ROWS
    if table != "widths" and (row["region"], row["min_elevation_deg"], row["track"]) in NAMED_AT_THE_TOP
]


@pytest.mark.parametrize("row", FLOWN, ids=lambda row: f"{row['region']}, {row['track']}")
def test_it_is_the_place_over_the_earth_that_saves_the_satellites(row):
    """Flown with SGP4 the designs named at the top of the document serve their regions, on the first day and
    a month later. 6 degrees further east each of them leaves a gap."""
    design, region = design_of(row), region_of(row)
    for day in (0, LATER_DAY):
        assert lowest_elevation_deg(design, region, day) >= region.min_elevation_deg
    beside_it = replace(design, first_node_deg=design.first_node_deg + 6)
    assert lowest_elevation_deg(beside_it, region, day=0) < region.min_elevation_deg


def test_every_saving_has_its_worth():
    savings = read_rows(TABLES / "savings.csv")
    expected = [
        [row[name] for name in ("region", "min_elevation_deg", "track", "regional_sats", "band_sats")]
        for table, row in ROWS
        if table != "widths" and int(row["saved_sats"]) > 0
    ]
    found = [
        [row[name] for name in ("region", "min_elevation_deg", "track", "regional_sats", "band_sats")]
        for row in savings
    ]
    assert found == expected
    row = next(row for row in savings if row["region"] == "Denmark")
    region = Region((54.6, 57.8), (8.0, 15.2), float(row["min_elevation_deg"]))
    enough_m = float(row["band_as_few_at_km"]) * 1e3
    assert BandSearch(region).at(enough_m + 100).num_sats <= int(row["regional_sats"])
    assert BandSearch(region).at(enough_m - 1100).num_sats > int(row["regional_sats"])


def test_the_same_track_has_smaller_designs_above_90_degrees():
    for row in read_rows(TABLES / "other_way_round.csv"):
        design = design_of(row)
        zone = ZoneRequirement(REGIONS[row["region"]][0], float(row["min_elevation_deg"]))
        assert check_exactly(design.as_band_design(), zone).is_covered
        assert design.inclination_deg > 90
        assert design.num_sats < int(row["sats_up_to_90_deg"])


def test_width_alone_is_not_enough():
    """The design for New Zealand covers that box, and all longitudes of the middle of its latitudes. So it
    serves a region that is 360 degrees wide, but not at every latitude, with fewer satellites than the band
    needs."""
    (row,) = [row for row in FLOWN if row["region"] == "New Zealand"]
    everywhere = Region((-50.5, -39.0), (-180.0, 180.0), 25.0)
    design = design_of(row)
    assert design.worst_point(everywhere, tolerance_deg=1.0, stop_at_gap=True).lower_bound >= 0
    zone = ZoneRequirement(REGIONS["New Zealand"][0], 25.0)
    assert check_exactly(design.as_band_design(), zone).has_gap


MARKS = {OnTrack.YES: "", OnTrack.STAR: " ˢ", OnTrack.GAP: " ᵍ", OnTrack.UNDECIDED: " ᵘ"}


def test_the_document_has_the_stored_numbers():
    text = DOCUMENT.read_text(encoding="utf-8")
    for min_elevation, start in (("20.0", "Minimum elevation 20°:"), ("25.0", "Minimum elevation 25°:")):
        lines = text[text.index(start) :].splitlines()
        for name in REGIONS:
            line = next(line for line in lines if line.startswith(f"| {name} |"))
            cells = [cell.strip() for cell in line.split("|")[3:-1]]
            stored = {
                row["track"]: row
                for table, row in ROWS
                if table == "cases" and row["region"] == name and row["min_elevation_deg"] == min_elevation
            }
            assert cells == [cell_of(stored[track]) for track in TRACKS_IN_DOCUMENT]
    for sentence in sentences_from_the_tables():
        assert sentence in " ".join(text.split()), sentence


def cell_of(row: dict[str, str]) -> str:
    """One cell of the tables of the document."""
    band, regional = row["band_sats"], row["regional_sats"]
    sizes = f"**{band} → {regional}**" if band != regional else band
    return f"{sizes}{MARKS[OnTrack(row['on_track'])]} ({row['lower_bound']})"


def sentences_from_the_tables() -> list[str]:
    """What the text of the document says of `savings.csv` and the smaller tables."""
    savings = {
        (row["region"], row["min_elevation_deg"], row["track"]): row
        for row in read_rows(TABLES / "savings.csv")
    }
    hold = [
        row
        for row in savings.values()
        if min(float(row["sgp4_spare_deg_day_0"]), float(row[f"sgp4_spare_deg_day_{LATER_DAY}"])) >= 0
    ]
    higher_km = [int(row["km_higher"]) for row in savings.values()]
    place, _, denmark, new_zealand = (savings[key] for key in NAMED_AT_THE_TOP)
    as_few = [
        row for row in savings.values() if int(row["band_sats_above_90_deg"]) <= int(row["regional_sats"])
    ]
    one_per_plane = [row for row in savings.values() if row["band_planes"] == row["band_sats"]]
    greenland, paper = read_rows(TABLES / "other_way_round.csv")
    (cut_off,) = [
        row
        for table, row in ROWS
        if (table, row["region"], row["min_elevation_deg"], row["track"])
        == ("cases", "The paper's region", "20.0", "41/3")
    ]
    widths = {
        float(row["latitude_deg"]): float(row["west_to_east_deg"])
        for row in read_rows(TABLES / "outline_widths.csv")
        if row["country"] == "Greenland"
    }
    wide = [latitude for latitude, width in widths.items() if width >= 24]
    assert len(wide) == round((max(wide) - min(wide)) * 10) + 1  # no narrow latitude between them
    return [
        f"**{len(hold)} of the {len(savings)} designs that save satellites also hold on more real orbits**",
        f"regional design is {min(higher_km)} to {max(higher_km)} km higher",
        f"{new_zealand['km_higher']} km for the 226 satellites of New Zealand",
        f"{place['km_higher']} km for the 81 of the place at 55°",
        f"{denmark['km_higher']} km for Denmark's 35",
        f"In {len(as_few)} of the {len(savings)} cases the band needs no more",
        f"In {len(one_per_plane)} of the {len(savings)} cases the band's minimum has that too",
        f"{place['regional_planes']} planes and {place['band_planes']} for the place at 55°, "
        f"{new_zealand['regional_planes']} and {new_zealand['band_planes']}, "
        f"{denmark['regional_planes']} and {denmark['band_planes']}",
        f"{greenland['regional_sats']} satellites at {float(greenland['inclination_deg']):.1f}° and "
        f"{float(greenland['orbit_height_km']):.0f} km",
        f"{paper['regional_sats']} at {float(paper['inclination_deg']):.1f}° and "
        f"{float(paper['orbit_height_km']):.0f} km",
        f"The {cut_off['lower_bound']} for the paper's region on 41/3",
        f"For the track at any height the bound is {cut_off['lower_bound_of_track']}",
        f"Greenland is {widths[60.0]:g}° wide at 60° north and wider than 24° only from {min(wide):g}° to "
        f"{max(wide):g}° north",
    ]
