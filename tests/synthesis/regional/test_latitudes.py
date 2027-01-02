"""The tables of latitudes and heights, made for one small design."""

import pytest

from tests.synthesis.regional.stored_rows import ROWS
from walkersim.synthesis.regional import latitudes
from walkersim.synthesis.regional.savings import height_for_band_m
from walkersim.synthesis.regional.tables import design_of, region_of

(DENMARK,) = [
    row
    for table, row in ROWS
    if (table, row["region"], row["min_elevation_deg"], row["track"])
    == ("outlines", "Denmark", "25.0", "12/1")
]


def test_fewer_latitudes_never_need_more_satellites(monkeypatch):
    monkeypatch.setattr(latitudes, "REGIONS_OF_EDGES", ("Denmark",))
    monkeypatch.setattr(latitudes, "TRACKS_OF_EDGES", ("12/1",))
    monkeypatch.setattr(latitudes, "SOUTHERN_EDGE_MOVED_NORTH_deg", (0, 1, 2))
    monkeypatch.setattr(latitudes, "NORTHERN_EDGE_MOVED_SOUTH_deg", (1,))
    assert latitudes.has_edges(DENMARK)
    all_of_it, *fewer = latitudes.edge_rows("outlines", DENMARK)
    assert all_of_it["band_sats"] == int(DENMARK["band_sats"])
    assert [(row["south_deg"], row["north_deg"]) for row in fewer] == [
        (55.6, 57.8),
        (56.6, 57.8),
        (54.6, 56.8),
    ]
    assert all(row["band_sats"] <= all_of_it["band_sats"] for row in fewer)


def test_a_strip_has_no_more_margin_at_all_longitudes_than_in_the_region():
    rows = list(latitudes.gap_latitude_rows("outlines", DENMARK))
    assert len(rows) == len(region_of("outlines", DENMARK).strips)
    assert (
        min(row["margin_deg"] for row in rows) >= 0 > min(row["margin_at_all_longitudes_deg"] for row in rows)
    )
    for row in rows:
        assert row["margin_at_all_longitudes_deg"] <= row["margin_deg"] + latitudes.TOLERANCE_deg + 1e-3


def test_the_band_needs_no_more_satellites_higher_up(monkeypatch):
    monkeypatch.setattr(latitudes, "KM_OF_STEPS", {("Denmark", "25.0", "12/1"): [-5, 0, 5]})
    assert latitudes.has_steps(DENMARK)
    highest, at_its_height, lowest = latitudes.step_rows("outlines", DENMARK)
    assert (
        highest["band_sats"] <= at_its_height["band_sats"] == int(DENMARK["band_sats"]) <= lowest["band_sats"]
    )
    region, design = region_of("outlines", DENMARK), design_of(DENMARK)
    enough_m = height_for_band_m(region, design.num_sats, design.orbit_height_m)
    assert (highest["band_sats"] <= design.num_sats) == (enough_m <= design.orbit_height_m + 5e3)


def test_regions_without_a_question_have_no_rows():
    assert not latitudes.has_steps(DENMARK)
    assert not latitudes.has_edges(DENMARK)
    with pytest.raises(KeyError):
        list(latitudes.step_rows("outlines", DENMARK))
