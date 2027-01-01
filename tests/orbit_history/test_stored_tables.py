"""The tables in data/real_constellations/, and what docs/real_constellations.md concludes from several of
them."""

from pathlib import Path

import numpy as np
import pytest

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import node_drift_deg_per_day
from walkersim.orbit_history.csv_table import read_rows
from walkersim.orbit_history.matching_tables import SHELLS, in_step_rows, matching_row
from walkersim.orbit_history.region_tables import region_rows
from walkersim.orbit_history.synchronising_table import synchronising_rows

TABLES = Path(__file__).parents[2] / "data/real_constellations"
DAYS = 332


def as_text(rows) -> list[dict[str, str]]:
    return [{name: str(value) for name, value in row.items()} for row in rows]


def column(rows: list[dict[str, str]], name: str) -> np.ndarray:
    return np.array([float(row[name]) for row in rows])


def test_the_calculated_tables_are_what_the_program_calculates():
    assert read_rows(TABLES / "synchronising.csv") == as_text(synchronising_rows())
    stored = read_rows(TABLES / "matching_planes.csv")
    for row in stored:
        shell = float(row["orbit_height_km"]) * 1000, float(row["inclination_deg"])
        by_deg = float(row["other_inclination_deg"]) - shell[1]
        assert [row] == as_text([matching_row(*shell, by_deg)])
    in_step = [row for shell in SHELLS for row in in_step_rows(*shell)]
    assert read_rows(TABLES / "shells_in_step.csv") == as_text(in_step)
    regions = read_rows(TABLES / "one_region.csv")
    assert [row for row in regions if row["turns_per_day"] == "13"] == as_text(region_rows(13))


def test_the_inclinations_of_oneweb_take_away_half_of_the_drift_of_its_planes():
    planes = [row for row in read_rows(TABLES / "shells_year.csv") if row["constellation"] == "ONEWEB"]
    height_m, inclination_deg = column(planes, "orbit_height_km") * 1000, column(planes, "inclination_deg")
    assert np.corrcoef(height_m, inclination_deg)[0, 1] == pytest.approx(-0.85, abs=0.005)
    as_flown, all_alike = (
        np.ptp(node_drift_deg_per_day(EARTH_RADIUS_EQUATOR_m + height_m, 0, inclination)) * DAYS
        for inclination in (inclination_deg, np.median(inclination_deg))
    )
    assert (as_flown, all_alike) == pytest.approx((0.69, 1.34), abs=0.005)
    pairs = [row for row in read_rows(TABLES / "shell_pairs.csv") if row["constellation"] == "ONEWEB"]
    assert np.abs(column(pairs, "planes_moved_deg")).max() == 0.52


def test_ground_tracks_alone_give_the_same_pattern_over_the_longitudes_as_sgp4():
    """The mean differs by up to 4 %, and by 16 % at the edge of what the shell at 490 km reaches."""
    from_tracks = read_rows(TABLES / "seen_from_tracks.csv")
    flown = {
        (row["shell"], row["latitude_deg"], row["longitude_deg"]): float(row["mean_28_days"])
        for row in read_rows(TABLES / "seen.csv")
    }
    patterns = {}
    for row in from_tracks:
        place = row["shell"], row["latitude_deg"], row["longitude_deg"]
        patterns.setdefault(place[:2], []).append((flown[place], float(row["mean_28_days_from_tracks"])))
    assert len({shell for shell, _ in patterns}) == 2
    compared = 0
    for (_, latitude), values in patterns.items():
        by_sgp4, by_tracks = np.array(values).T
        if by_sgp4.mean() < 0.02:
            continue
        compared += 1
        at_edge = latitude == "50.0" and by_sgp4.mean() < 0.3
        assert by_tracks.mean() == pytest.approx(by_sgp4.mean(), rel=0.17 if at_edge else 0.04)
        pattern = by_tracks / by_tracks.mean()
        assert pattern == pytest.approx(by_sgp4 / by_sgp4.mean(), abs=0.025 if at_edge else 0.01)
    assert compared > 25
