import math

import pytest

from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.lingering_orbits import TABLES
from walkersim.synthesis.regional_ellipses.walker_band import in_use_row

ONE_PLACE = {"south_deg": "0.0", "north_deg": "0.0", "west_deg": "10.0", "east_deg": "10.0"}


def test_a_ring_over_the_equator_has_one_satellite_at_work_for_a_place_below_it() -> None:
    """Of twelve satellites over the equator always exactly one is highest at a place of the equator, so each
    is in use for a twelfth of the time. Six leave gaps: a satellite at 1000 km is above 20 degrees within an
    angle of 15.7 degrees at the Earth's centre on either side, so it is in use for 31.4 / 360 of the time."""
    asked = ONE_PLACE | {"region": "a place", "min_elevation_deg": "20.0", "orbit_height_km": "1000.0"}
    full = in_use_row(asked | {"walker": "12/1/0", "inclination_deg": "0.0"})
    assert (full["num_sats"], full["serving_at_once"]) == (12, 1.0)
    assert full["serving_pct"] == pytest.approx(100 / 12, abs=0.051)
    half = in_use_row(asked | {"walker": "6/1/0", "inclination_deg": "0.0"})
    elevation, ratio = math.radians(20), 6378.137 / 7378.137
    reach_deg = math.degrees(math.acos(ratio * math.cos(elevation)) - elevation)
    assert half["serving_pct"] == pytest.approx(100 * 2 * reach_deg / 360, abs=0.5)


def test_a_stored_row_of_in_use_comes_out_again() -> None:
    (walker,) = [
        row
        for row in read_rows(TABLES / "walker.csv")
        if (row["region"], row["min_elevation_deg"], row["orbit_height_km"]) == ("Denmark", "20.0", "1000.0")
    ]
    (stored,) = [row for row in read_rows(TABLES / "in_use.csv") if row["region"] == "Denmark"]
    assert {name: str(value) for name, value in in_use_row(walker).items()} == stored
