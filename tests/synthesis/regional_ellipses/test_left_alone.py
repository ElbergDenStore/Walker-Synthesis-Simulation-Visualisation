"""`left_alone.csv`: how designs are put together in groups, and two of its rows made again for a month."""

import pytest

from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.lingering_orbits import TABLES
from walkersim.synthesis.regional_ellipses import flown, left_alone
from walkersim.synthesis.regional_ellipses.left_alone import groups, left_alone_rows

NORDIC = "Nordic countries to the Pole"


def design(region: str, orbit: str, num_sats: int, elevation: str = "20.0") -> dict[str, str]:
    places = " ".join(str(number) for number in range(num_sats))
    return {
        **{"region": region, "orbit": orbit, "min_elevation_deg": elevation},
        **{"nodes_deg": places, "mean_anomalies_deg": places},
        **{"eccentricity": "0", "inclination_deg": "60", "argument_of_perigee_deg": "0"},
    }


def test_groups_are_of_one_kind_and_not_too_large_and_keep_a_design_together(monkeypatch) -> None:
    monkeypatch.setattr(left_alone, "MOST_SATS_TOGETHER", 5)
    twice = [design("B", "24 h, circle", 3, elevation) for elevation in ("20.0", "25.0")]
    rows = [
        twice[0],
        design("C", "24 h, circle", 2),
        design("A", "12 h, circle", 4),
        design("D", "24 h, circle", 1),
        design("E", "24 h, circle", 0),  # nothing was found: no design
        design("F", "12 h, circle", 9),  # too large for any group: one of its own
        twice[1],
    ]
    found = [sorted(row["region"] for row in group) for group in groups(rows)]
    assert found == [["A"], ["F"], ["B", "B", "C"], ["D"]]


def test_the_rows_of_a_group_are_those_of_the_file(monkeypatch) -> None:
    """The Nordic circles of 12 hours for 20 degrees, which SGP4 flies without their resonance, and the
    ellipses of 24 hours. Cut short after 30 days: then the last day is that day."""
    for module in (flown, left_alone):
        monkeypatch.setattr(module, "LAST_DAY", 30)
    stored = {row["orbit"]: row for row in read_rows(TABLES / "left_alone.csv") if is_asked(row)}
    designs = {
        row["orbit"]: {"table": "fewest"} | row for row in read_rows(TABLES / "fewest.csv") if is_asked(row)
    }
    for orbit in ("12 h, circle", "24 h, still apogee"):
        harder = designs[orbit] | {"min_elevation_deg": "60.0"}  # the same design, asked for more than it can
        made, more = left_alone_rows([designs[orbit], harder])
        assert list(made) == list(stored[orbit])
        for column in ("first_deg", "month_deg", "sgp4_first_deg", "sgp4_month_deg"):
            assert made[column] == pytest.approx(float(stored[orbit][column]), abs=0.02), column
            assert more[column] == made[column]
        assert made["year_deg"] == made["month_deg"]
        assert (made["first_gap_day"], made["lost_day"], more["first_gap_day"]) == ("", "", 0)
        assert str(made["sgp4_has_the_resonance"]) == stored[orbit]["sgp4_has_the_resonance"]
        for column in ("table", "region", "orbit", "num_sats", "always_above_deg"):
            assert made[column] == stored[orbit][column]


def is_asked(row: dict[str, str]) -> bool:
    return row.get("table", "fewest") == "fewest" and (row["region"], row["min_elevation_deg"]) == (
        NORDIC,
        "20.0",
    )
