import pytest

from walkersim.exact_coverage.ellipse_check import lowest_elevation, regular_constellation
from walkersim.exact_coverage.ellipse_pattern import Layout
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.orbit_drift import CRITICAL_INCLINATION_deg
from walkersim.geometry.repeating_ellipse import RepeatingEllipse
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.csv_table import read_rows
from walkersim.synthesis.regional_ellipses import command, questions
from walkersim.synthesis.regional_ellipses.cost import cost_of
from walkersim.synthesis.regional_ellipses.flown import fly_with_sgp4
from walkersim.synthesis.regional_ellipses.geostationary import fewest_geostationary
from walkersim.synthesis.regional_ellipses.known_systems import SYSTEMS, known_rows
from walkersim.synthesis.regional_ellipses.orbit_kinds import OrbitKind
from walkersim.synthesis.regional_ellipses.tables import constellation_of

GREENLAND = Region((59.8, 83.6), (-72.9, -11.3), 20.0)


def two_on_an_ellipse():
    ellipse = RepeatingEllipse(RepeatingTrack(1), 0.7, CRITICAL_INCLINATION_deg, 270.0)
    return regular_constellation(ellipse, Layout(2, 1, 1), 48.0)


def test_sgp4_sees_what_is_proven_of_the_first_days() -> None:
    """SGP4 shares no code with the check, and has the Sun and the Moon besides: 0.3 degrees apart at most."""
    constellation = two_on_an_ellipse()
    lowest = lowest_elevation(constellation, GREENLAND)
    alone = fly_with_sgp4(constellation, GREENLAND)
    assert lowest.proven_deg - 0.3 < alone.at_first_deg < lowest.seen_deg + 1.5
    assert alone.first_gap_day is None


def test_what_a_geostationary_satellite_costs() -> None:
    """Of a place right below: 35 786 km, 239 ms up and down; the satellite stands still and always serves."""
    region = Region((0.0, 0.0), (10.0, 10.0), 89.9)
    cost = cost_of(fewest_geostationary(region), region)
    assert cost.farthest_km == cost.nearest_km == pytest.approx(35_786, abs=2)
    assert cost.delay_ms == pytest.approx(238.7, abs=0.1)
    assert cost.extra_loss_dB == pytest.approx(31.07, abs=0.01)  # 20 log10(35786 / 1000)
    assert cost.fastest_deg_per_min == pytest.approx(0, abs=1e-3)
    assert cost.serving_share == 1 and cost.in_view_share == 1


def test_the_satellites_of_an_ellipse_share_the_service() -> None:
    cost = cost_of(two_on_an_ellipse(), GREENLAND)
    assert 0.5 <= cost.serving_share < 0.7  # one of two always serves, and for a while both do, in turn
    assert cost.in_view_share > 0.5
    assert 2 * cost.farthest_km / 299.792458 == pytest.approx(cost.delay_ms)


def test_the_command_writes_tables_that_hold_the_designs(tmp_path, monkeypatch) -> None:
    kinds = (OrbitKind(RepeatingTrack(1), "still apogee"), OrbitKind(RepeatingTrack(2), "still apogee"))
    monkeypatch.setattr(questions, "KINDS", kinds)
    monkeypatch.setattr(questions, "REGIONS", {"Greenland": GREENLAND})
    monkeypatch.setattr(questions, "MIN_ELEVATIONS_deg", (20.0,))
    arguments = ["--output", str(tmp_path), "--processes", "1"]
    for table in ("fewest", "gentlest", "irregular"):
        assert command.main([*arguments, "--table", table]) == 0
    rows = read_rows(tmp_path / "fewest.csv")
    assert [(row["orbit"], row["num_sats"]) for row in rows] == [
        ("geostationary", ""),
        ("24 h, still apogee", "2"),
        ("12 h, still apogee", "2"),
    ]
    for row in rows[1:]:
        lowest = lowest_elevation(constellation_of(row), GREENLAND)
        assert lowest.proven_deg >= float(row["always_above_deg"]) >= 20
    command.main([*arguments, "--table", "fewest"])  # nothing is left to search
    assert read_rows(tmp_path / "fewest.csv") == rows


def test_the_real_orbits_come_from_the_tables_of_the_survey(tmp_path) -> None:
    """Made-up rows with the columns of `data/real_regional/`."""
    columns = "name,perigee_km,apogee_km,inclination_deg,apogee_longitude_deg"
    (tmp_path / "ellipses_today.csv").write_text(f"# about\n{columns}\nASBM-1,8000,43600,63.4,300\n")
    flown, found = known_rows(SYSTEMS[0], tmp_path)
    assert flown["num_sats"] == found["num_sats"] == 2
    assert flown["perigee_km"] == pytest.approx(8000, abs=40)
    assert found["always_above_deg"] >= found["min_elevation_deg"]


def test_known_systems_are_left_out_without_the_survey(tmp_path, capsys) -> None:
    arguments = ["--table", "known", "--output", str(tmp_path), "--real-systems", str(tmp_path / "none")]
    assert command.main(arguments) == 0
    assert "missing" in capsys.readouterr().err
    assert not (tmp_path / "known.csv").exists()
