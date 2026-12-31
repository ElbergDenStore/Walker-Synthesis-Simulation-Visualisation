"""A search in which satellites need a ground station: which design wins, and the reason the others fail."""

import json
import logging
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from tests.synthesis.test_sweep import SMALL_SWEEP
from walkersim.cli import main as walkersim_main
from walkersim.config import (
    BackhaulConfig,
    EvenlySpaced,
    GroundStationConfig,
    InterSatelliteLinkConfig,
    save_config,
)
from walkersim.synthesis.candidates import candidate_grid
from walkersim.synthesis.explain import explain_design, find_candidate
from walkersim.synthesis.gridsearch import GridsearchResult, gridsearch
from walkersim.synthesis.sweep import candidates_left, sweep

ORBIT_HEIGHT_m = 1000e3
SVALBARD = GroundStationConfig(name="Svalbard", latitude_deg=78.2, longitude_deg=15.4)
BENT_PIPE = BackhaulConfig(ground_stations=(SVALBARD,))
FIVE_HOPS = replace(BENT_PIPE, inter_satellite_links=InterSatelliteLinkConfig(max_num_hops=5))

# 6 satellites in a plane at 1000 km are too far apart to link over an altitude of 80 km; 7 are not.
USERS_ONLY = replace(
    SMALL_SWEEP,
    min_elevation_deg=17,
    orbit_heights_km=EvenlySpaced(first=1000, last=1000, count=1),
    num_planes_range=(8, 10),
    sats_per_plane_range=(6, 8),
    inclination_deg=EvenlySpaced(first=72, last=78, count=3),
)
THROUGH_LINKS = replace(USERS_ONLY, backhaul=FIVE_HOPS)


@pytest.fixture(scope="module")
def users_only() -> GridsearchResult:
    return gridsearch(USERS_ONLY, ORBIT_HEIGHT_m)


@pytest.fixture(scope="module")
def through_links() -> GridsearchResult:
    return gridsearch(THROUGH_LINKS, ORBIT_HEIGHT_m)


def test_the_requirement_changes_the_smallest_design(users_only, through_links) -> None:
    (smallest,) = users_only.passing
    assert (smallest["num_planes"], smallest["sats_per_plane"]) == (9, 6)
    assert set(through_links.passing["num_sats"]) == {56}
    assert set(through_links.passing["sats_per_plane"]) == {7}


def test_the_reason_is_the_missing_connection(users_only, through_links) -> None:
    (smallest,) = users_only.passing
    row = np.flatnonzero(through_links.candidates["index"] == smallest["index"])[0]
    assert through_links.rejections[row]["num_in_view"] >= 1
    assert through_links.rejections[row]["best_elevation_deg"] >= 17

    text, rejection = explain_design(THROUGH_LINKS, ORBIT_HEIGHT_m, smallest)
    assert rejection.num_in_view == through_links.rejections[row]["num_in_view"]
    assert f"{rejection.num_in_view} stood at or above the limit of 17 degrees" in text
    assert "none of them connected to a ground station (1 Ground Station at 10°, Grid Links" in text

    text, _ = explain_design(replace(USERS_ONLY, backhaul=BENT_PIPE), ORBIT_HEIGHT_m, smallest)
    assert "none of them in view of a ground station" in text


def test_a_missing_satellite_is_still_called_that(through_links) -> None:
    rejections = through_links.rejections
    is_missing = (rejections["stage"] >= 0) & (rejections["num_in_view"] == 0)
    assert is_missing.any()
    assert (rejections["best_elevation_deg"][is_missing] < 17).all()
    text, _ = explain_design(
        THROUGH_LINKS, ORBIT_HEIGHT_m, through_links.candidates[np.flatnonzero(is_missing)[0]]
    )
    assert "had no satellite: the highest stood at" in text


def test_the_log_and_the_statistics_separate_the_reasons(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG, logger="walkersim"):
        result = gridsearch(THROUGH_LINKS, ORBIT_HEIGHT_m)
    assert "ground_station_through_links (1 Ground Station at 10°" in caplog.text
    rejected_size = next(size for size in result.sizes if size.num_sats == 54)
    in_view = result.rejections["num_in_view"][result.candidates["num_sats"] == 54]
    assert rejected_size.num_without_backhaul == np.count_nonzero(in_view) > 0
    num_others = sum(rejected_size.num_rejected) - rejected_size.num_without_backhaul
    assert (
        f"{num_others} for a user with no satellite in view, "
        f"{rejected_size.num_without_backhaul} for one with only unconnected satellites in view"
        in caplog.text
    )


def test_without_a_backhaul_no_reason_is_a_connection(users_only) -> None:
    assert (users_only.rejections["num_in_view"] == 0).all()
    assert all(size.num_without_backhaul == 0 for size in users_only.sizes)


def test_no_orbit_height_rules_out_designs_at_another_with_a_backhaul(users_only) -> None:
    grid = candidate_grid(USERS_ONLY)
    assert len(candidates_left(USERS_ONLY, grid, [])) == 0
    assert len(candidates_left(THROUGH_LINKS, grid, [])) == len(grid)


def test_the_files_name_the_requirement_and_what_a_pass_means(tmp_path: Path, capsys) -> None:
    sweep(THROUGH_LINKS, tmp_path / "links")
    summary = json.loads((tmp_path / "links/summary.json").read_text(encoding="utf-8"))
    assert summary["service_requirement"] == "ground_station_through_links"
    assert "evidence, not proof" in summary["evidence"]
    # The street-of-coverage formula knows nothing about ground stations, so its design is not listed.
    table = (tmp_path / "links/optimal_constellations.csv").read_text(encoding="utf-8")
    assert "walker_delta" in table and "walker_star" not in table

    save_config(USERS_ONLY, tmp_path / "users_only.toml")
    folder = tmp_path / "users_only"
    assert (
        walkersim_main(
            ["synthesize", "numerical", str(tmp_path / "users_only.toml"), "--output", str(folder)]
        )
        == 0
    )
    assert "Service requirement: users_only" in capsys.readouterr().out
    summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
    assert "service_requirement" not in summary
    assert "evidence, not proof" in summary["evidence"]


def test_a_pass_is_explained_as_evidence(through_links) -> None:
    design = through_links.passing[0]
    candidate = find_candidate(
        THROUGH_LINKS,
        *(design[name] for name in ("num_planes", "sats_per_plane", "inclination_deg", "phasing")),
    )
    text, rejection = explain_design(THROUGH_LINKS, ORBIT_HEIGHT_m, candidate)
    assert rejection is None
    assert "The requirement was ground_station_through_links" in text
    assert "evidence, not proof" in text
