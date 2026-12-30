"""The search in tiers: the same outcome as trying everything, whatever the number of threads."""

import csv
import logging
from dataclasses import replace
from datetime import timedelta

import numpy as np
import pytest

from walkersim.config.presets import load_preset
from walkersim.config.synthesis import DetailedStageConfig, EvenlySpaced, StageConfig, SynthesisConfig
from walkersim.synthesis.candidates import candidate_grid
from walkersim.synthesis.gridsearch import GridsearchResult, gridsearch
from walkersim.synthesis.stages import draw_start_time, stages_of, worst_coverage_pct

# At this height, candidates of 48, 52, 56, 60 and 70 satellites pass.
ORBIT_HEIGHT_m = 1200e3

# 54 candidates of 48 to 70 satellites. The stages have the real limits, but fewer users and time steps.
SMALL_SEARCH = replace(
    load_preset("regional_delta"),
    num_planes_range=(4, 5),
    sats_per_plane_range=(12, 14),
    inclination_deg=EvenlySpaced(first=76, last=77, count=2),
    ultrafast=StageConfig(num_ues=50, duration_s=3 * 3600, min_coverage_pct=99),
    fast=StageConfig(num_ues=100, duration_s=20 * 3600, min_coverage_pct=99.9),
    detailed=DetailedStageConfig(certainty=0.9, uncovered_area_fraction=0.01, uncovered_time_fraction=0.01),
    seed=1,
)


def brute_force(config: SynthesisConfig, target_num_candidates: int) -> list[tuple]:
    """Return what the search must find, by running every candidate through all stages."""
    designs = [
        (planes, sats, float(inclination_deg), phasing)
        for planes in range(config.num_planes_range[0], config.num_planes_range[1] + 1)
        for sats in range(config.sats_per_plane_range[0], config.sats_per_plane_range[1] + 1)
        for phasing in range(planes)
        for inclination_deg in config.inclination_deg.values()
    ]
    designs.sort(key=lambda design: design[0] * design[1])

    passing = []
    for index, design in enumerate(designs):
        candidate = np.zeros((), candidate_grid(config).dtype)
        candidate["num_planes"], candidate["sats_per_plane"] = design[:2]
        candidate["inclination_deg"], candidate["phasing"] = design[2:]
        start = draw_start_time(config, index)
        coverages_pct = [
            worst_coverage_pct(config, ORBIT_HEIGHT_m, candidate, stage, start) for stage in stages_of(config)
        ]
        if coverages_pct[0] >= 99 and coverages_pct[1] >= 99.9 and coverages_pct[2] > 99.999:
            passing.append(design)

    if len(passing) < target_num_candidates:
        return passing
    planes, sats, *_ = passing[target_num_candidates - 1]
    return [design for design in passing if design[0] * design[1] <= planes * sats]


def designs_of(result: GridsearchResult) -> list[tuple]:
    return result.passing[["num_planes", "sats_per_plane", "inclination_deg", "phasing"]].tolist()


@pytest.mark.parametrize("target_num_candidates", [1, 5, 1000])
def test_search_equals_brute_force_for_any_number_of_threads(target_num_candidates: int) -> None:
    config = replace(SMALL_SEARCH, target_num_candidates=target_num_candidates)
    expected = brute_force(config, target_num_candidates)
    results = [gridsearch(config, ORBIT_HEIGHT_m, num_threads=threads) for threads in (1, 2, 4)]
    for result in results:
        assert designs_of(result) == expected
        assert result.start_times_utc == results[0].start_times_utc
        np.testing.assert_array_equal(result.candidates, results[0].candidates)
        np.testing.assert_array_equal(result.coverage_pct, results[0].coverage_pct)


def test_search_goes_on_until_the_tier_that_meets_the_target() -> None:
    """The cases above are different ones: one tier, several tiers, and the whole grid."""
    results = [
        gridsearch(replace(SMALL_SEARCH, target_num_candidates=target), ORBIT_HEIGHT_m)
        for target in (1, 5, 1000)
    ]
    num_sizes = [len(np.unique(result.passing["total_sats"])) for result in results]
    assert num_sizes[0] == 1 < num_sizes[1]
    num_evaluated = [len(result.candidates) for result in results]
    assert num_evaluated[0] < num_evaluated[1] < num_evaluated[2] == results[2].full_grid_size


def test_a_candidate_stops_at_the_first_stage_it_fails() -> None:
    result = gridsearch(replace(SMALL_SEARCH, target_num_candidates=1000), ORBIT_HEIGHT_m)
    was_run = ~np.isnan(result.coverage_pct)
    assert was_run[:, 0].all()
    np.testing.assert_array_equal(was_run[:, 1:], result.passed[:, :-1])
    np.testing.assert_array_equal(~np.isnan(result.evaluation_time_s), was_run)
    np.testing.assert_array_equal(result.num_entered[1:], result.num_passed[:-1])


def test_only_the_last_stage_excludes_its_limit() -> None:
    ultrafast, fast, detailed = stages_of(SMALL_SEARCH)
    assert ultrafast.passes(99.0) and fast.passes(99.9) and not detailed.passes(99.999)
    assert not any(stage.passes(np.nan) for stage in (ultrafast, fast, detailed))


def test_skipping_small_candidates_changes_nothing_else() -> None:
    whole_grid = replace(SMALL_SEARCH, target_num_candidates=1000)
    everything = gridsearch(whole_grid, ORBIT_HEIGHT_m)
    skipping = gridsearch(replace(whole_grid, min_total_sats=52), ORBIT_HEIGHT_m)
    is_kept = everything.candidates["total_sats"] >= 52
    np.testing.assert_array_equal(skipping.candidates, everything.candidates[is_kept])
    np.testing.assert_array_equal(skipping.coverage_pct, everything.coverage_pct[is_kept])
    assert skipping.start_times_utc == everything.start_times_utc[-is_kept.sum() :]
    assert skipping.reduced_grid_size < skipping.full_grid_size == everything.full_grid_size


def test_a_minimum_that_is_too_high_hides_the_smallest_constellation() -> None:
    smallest = gridsearch(SMALL_SEARCH, ORBIT_HEIGHT_m).passing["total_sats"][0]
    skipping = gridsearch(replace(SMALL_SEARCH, min_total_sats=52), ORBIT_HEIGHT_m)
    assert smallest == 48 < skipping.passing["total_sats"][0]


def test_a_search_without_success_returns_no_candidates() -> None:
    too_few = gridsearch(replace(SMALL_SEARCH, sats_per_plane_range=(5, 6)), ORBIT_HEIGHT_m)
    assert len(too_few.passing) == 0
    assert len(too_few.candidates) == too_few.full_grid_size
    nothing_left = gridsearch(replace(SMALL_SEARCH, min_total_sats=1000), ORBIT_HEIGHT_m)
    assert len(nothing_left.passing) == 0
    assert nothing_left.num_entered.tolist() == [0, 0, 0]


def test_start_times_follow_from_seed_and_index_and_fill_the_window() -> None:
    middle, half_window = SMALL_SEARCH.start_time_utc, timedelta(hours=24)
    starts = [draw_start_time(SMALL_SEARCH, index) for index in range(1000)]
    assert starts == [draw_start_time(SMALL_SEARCH, index) for index in range(1000)]
    assert draw_start_time(replace(SMALL_SEARCH, seed=2), 0) != starts[0]
    assert len(set(starts)) == 1000
    assert middle - half_window <= min(starts) < middle - 0.95 * half_window
    assert middle + 0.95 * half_window < max(starts) <= middle + half_window
    assert draw_start_time(replace(SMALL_SEARCH, start_time_window_s=0), 7) == middle


def test_sgp4_can_replace_the_kepler_propagator() -> None:
    whole_grid = replace(SMALL_SEARCH, target_num_candidates=1000)
    kepler = gridsearch(whole_grid, ORBIT_HEIGHT_m)
    sgp4 = gridsearch(replace(whole_grid, propagator="sgp4"), ORBIT_HEIGHT_m)
    assert not np.array_equal(sgp4.coverage_pct, kepler.coverage_pct, equal_nan=True)
    assert sgp4.passing["total_sats"][0] == kepler.passing["total_sats"][0]


def test_csv_has_one_line_per_evaluated_candidate(tmp_path) -> None:
    result = gridsearch(SMALL_SEARCH, ORBIT_HEIGHT_m)
    result.to_csv(tmp_path / "candidates.csv")
    with open(tmp_path / "candidates.csv", newline="") as file:
        rows = list(csv.DictReader(file))
    assert [int(row["index"]) for row in rows] == result.candidates["index"].tolist()
    stored_pct = [[float(row[f"coverage_{stage.name}_pct"]) for stage in result.stages] for row in rows]
    np.testing.assert_array_equal(stored_pct, result.coverage_pct)
    assert [row["is_passing"] == "True" for row in rows] == result.passed[:, -1].tolist()


def test_every_tier_is_logged_once(caplog) -> None:
    with caplog.at_level(logging.INFO, logger="walkersim.synthesis.gridsearch"):
        result = gridsearch(SMALL_SEARCH, ORBIT_HEIGHT_m)
    tier_sizes = np.unique(result.candidates["total_sats"])
    assert [record.message.split()[0] for record in caplog.records] == [str(size) for size in tier_sizes]
