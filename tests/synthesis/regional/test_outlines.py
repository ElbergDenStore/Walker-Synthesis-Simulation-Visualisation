"""Strips and widths are made from the land of a country. Here the land is made up."""

import pytest
from shapely import unary_union
from shapely.geometry import LineString, Polygon, box

from walkersim.synthesis.regional import outlines

WEDGE = Polygon([(10.0, 50.1), (14.0, 51.9), (6.0, 51.9)])
ISLAND = box(12.03, 48.2, 12.17, 48.4)


@pytest.fixture
def _made_up_land(monkeypatch):
    monkeypatch.setattr(outlines, "land_of", lambda *countries: unary_union([WEDGE, ISLAND]))
    monkeypatch.setitem(outlines.BOXES, "Denmark", ((48.0, 52.2), (5.0, 15.0)))


@pytest.mark.usefixtures("_made_up_land")
def test_the_strips_contain_the_land_and_leave_out_latitudes_without():
    rows = outlines.strip_rows("Denmark")
    strips = unary_union(
        [box(row["west_deg"], row["south_deg"], row["east_deg"], row["north_deg"]) for row in rows]
    )
    assert strips.buffer(1e-9).contains(unary_union([WEDGE, ISLAND]))
    assert [row["south_deg"] for row in rows] == [48.0, 50.0, 50.5, 51.0, 51.5]
    assert (rows[0]["west_deg"], rows[0]["east_deg"]) == (12.0, 12.2)
    for row in rows[1:]:
        widest_deg = 8 * (min(row["north_deg"], 51.9) - 50.1) / 1.8
        assert widest_deg <= row["east_deg"] - row["west_deg"] <= widest_deg + 0.2 + 1e-9


@pytest.mark.usefixtures("_made_up_land")
def test_the_width_of_a_country_is_that_of_its_land_at_each_latitude():
    widths = {row["latitude_deg"]: row["west_to_east_deg"] for row in outlines.width_rows("Denmark")}
    assert widths[51.0] == pytest.approx(WEDGE.intersection(LineString([(0, 51), (20, 51)])).length, abs=0.05)
    assert widths[48.3] == 0.1
    assert 49.0 not in widths


def test_the_stored_strips_lie_within_their_boxes_without_overlap():
    for name, (latitudes_deg, longitudes_deg) in outlines.BOXES.items():
        if name not in outlines.OUTLINES:
            continue
        stack = outlines.outline(name, 20.0)
        south_deg, north_deg = stack.latitude_range_deg
        assert latitudes_deg[0] - 1e-6 <= south_deg < north_deg <= latitudes_deg[1] + 1e-6
        for strip in stack.strips:
            assert longitudes_deg[0] <= strip.longitude_range_deg[0]
            assert strip.longitude_range_deg[1] <= longitudes_deg[1]


def test_an_unknown_outline_is_refused():
    with pytest.raises(ValueError, match="Atlantis"):
        outlines.outline("Atlantis", 20.0)
