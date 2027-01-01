"""The search in tiers, with sampled stages: what trying everything gives, whatever the number of processors.

`test_exact_search.py` tests what the exact search does differently.
"""

import csv
import logging
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import h5py
import numpy as np
import pytest

from walkersim.config.presets import load_preset
from walkersim.config.synthesis import DetailedStageConfig, EvenlySpaced, StageConfig, SynthesisConfig
from walkersim.coverage import simulate_coverage
from walkersim.propagation import create_propagator
from walkersim.synthesis.candidates import candidate_grid, design_of, zone_of
from walkersim.synthesis.closer_look import look_closer
from walkersim.synthesis.gridsearch import gridsearch
from walkersim.synthesis.gridsearch_result import GridsearchResult
from walkersim.synthesis.rejections import NOT_REJECTED, describe_size
from walkersim.synthesis.stages import (
    Stage,
    check_stage,
    draw_start_times,
    stage_samples,
    stages_of,
)

# At this height, candidates of 48, 52, 56, 60 and 70 satellites pass.
ORBIT_HEIGHT_m = 1200e3

# 54 candidates of 48 to 70 satellites. The stages have fewer users and time steps than the real ones, and the
# closer look would hide from these tests what they miss.
SMALL_SEARCH = replace(
    load_preset("regional_delta"),
    verification="sampled",
    num_planes_range=(4, 5),
    sats_per_plane_range=(12, 14),
    inclination_deg=EvenlySpaced(first=76, last=77, count=2),
    ultrafast=StageConfig(num_ues=50, duration_s=3 * 3600),
    fast=StageConfig(num_ues=100, duration_s=20 * 3600),
    detailed=DetailedStageConfig(certainty=0.9, uncovered_area_fraction=0.01, uncovered_time_fraction=0.01),
    seed=1,
    closer_look=False,
)
WITH_CLOSER_LOOK = replace(SMALL_SEARCH, closer_look=True)
# The same with the rule of the paper: coverage thresholds and one start time.
WITH_THRESHOLDS = replace(
    SMALL_SEARCH,
    ultrafast=replace(SMALL_SEARCH.ultrafast, min_coverage_pct=99),
    fast=replace(SMALL_SEARCH.fast, min_coverage_pct=99.9),
    detailed=replace(SMALL_SEARCH.detailed, min_coverage_pct=99.999),
    num_start_times=1,
)


def coverage_pct(config: SynthesisConfig, candidate: np.void, stage: Stage, start: datetime) -> float:
    """Return the coverage of the worst-covered user, counted over the whole stage."""
    orbits = design_of(config, ORBIT_HEIGHT_m, candidate).orbits(zone_of(config))
    users, times_s = stage_samples(config, stage, int(candidate["index"]), start)
    return simulate_coverage(
        create_propagator("kepler", orbits, start, stage.earth_frame),
        users.latitude_deg,
        users.longitude_deg,
        times_s,
        config.min_elevation_deg,
    ).worst_coverage_pct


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
        candidate["index"] = index
        candidate["num_planes"], candidate["sats_per_plane"] = design[:2]
        candidate["inclination_deg"], candidate["phasing"] = design[2:]
        coverages_pct = np.array(
            [
                [coverage_pct(config, candidate, stage, start) for stage in stages_of(config)]
                for start in draw_start_times(config, index, config.num_start_times)
            ]
        )
        passes = (coverages_pct >= [stage.min_coverage_pct for stage in stages_of(config)]).all()
        if passes and config.closer_look and not config.allows_gaps:
            lowest = look_closer(config, ORBIT_HEIGHT_m, candidate)
            passes = lowest.elevation_deg >= config.min_elevation_deg
        if passes:
            passing.append(design)

    if len(passing) < target_num_candidates:
        return passing
    planes, sats, *_ = passing[target_num_candidates - 1]
    return [design for design in passing if design[0] * design[1] <= planes * sats]


def designs_of(result: GridsearchResult) -> list[tuple]:
    return result.passing[["num_planes", "sats_per_plane", "inclination_deg", "phasing"]].tolist()


@pytest.mark.parametrize(
    "search",
    [SMALL_SEARCH, WITH_CLOSER_LOOK, WITH_THRESHOLDS],
    ids=["no gap", "with a closer look", "thresholds"],
)
@pytest.mark.parametrize("target_num_candidates", [1, 5, 1000])
def test_search_equals_brute_force_for_any_number_of_threads(
    search: SynthesisConfig, target_num_candidates: int
) -> None:
    config = replace(search, target_num_candidates=target_num_candidates)
    expected = brute_force(config, target_num_candidates)
    results = [gridsearch(config, ORBIT_HEIGHT_m, num_threads=threads) for threads in (1, 2, 4)]
    for result in results:
        assert designs_of(result) == expected
        assert result.sizes == results[0].sizes
        np.testing.assert_array_equal(result.candidates, results[0].candidates)
        assert result.rejections.tobytes() == results[0].rejections.tobytes()
        np.testing.assert_array_equal(result.coverage_pct, results[0].coverage_pct)
        np.testing.assert_array_equal(result.num_samples, results[0].num_samples)


def test_search_goes_on_until_the_tier_that_meets_the_target() -> None:
    """The cases above are different ones: one tier, several tiers, and the whole grid."""
    results = [
        gridsearch(replace(SMALL_SEARCH, target_num_candidates=target), ORBIT_HEIGHT_m)
        for target in (1, 5, 1000)
    ]
    num_sizes = [len(np.unique(result.passing["num_sats"])) for result in results]
    assert num_sizes[0] == 1 < num_sizes[1]
    num_evaluated = [len(result.candidates) for result in results]
    assert num_evaluated[0] < num_evaluated[1] < num_evaluated[2] == results[2].full_grid_size


@pytest.mark.parametrize("search", [SMALL_SEARCH, WITH_THRESHOLDS], ids=["no gap", "thresholds"])
def test_a_candidate_stops_at_the_first_stage_it_fails(search: SynthesisConfig) -> None:
    result = gridsearch(replace(search, target_num_candidates=1000), ORBIT_HEIGHT_m)
    was_run = result.num_samples > 0
    assert was_run[:, 0].all()
    np.testing.assert_array_equal(was_run[:, 1:], result.passed[:, :-1])
    np.testing.assert_array_equal(~np.isnan(result.evaluation_time_s), was_run)
    np.testing.assert_array_equal(result.num_entered[1:], result.num_passed[:-1])
    assert 0 < len(result.passing) < len(result.candidates)


def test_an_accepted_candidate_has_seen_every_sample_from_every_start_time() -> None:
    result = gridsearch(SMALL_SEARCH, ORBIT_HEIGHT_m)
    all_samples = [
        SMALL_SEARCH.num_start_times * len(users) * len(times_s)
        for users, times_s in (
            stage_samples(SMALL_SEARCH, stage, 0, SMALL_SEARCH.start_time_utc)
            for stage in stages_of(SMALL_SEARCH)
        )
    ]
    assert (result.num_samples[result.is_passing] == all_samples).all()
    assert (result.num_samples[~result.is_passing].sum(axis=1) < sum(all_samples)).all()
    assert (result.coverage_pct[result.is_passing] == 100).all()


def test_a_gap_from_a_later_start_time_rejects_and_the_record_says_from_which() -> None:
    """Such a candidate would have been accepted by luck."""
    # 7 x 6 satellites pass from about 71.7 to 72.9 degrees, so this search crosses both ends of the band.
    one_start = replace(
        SMALL_SEARCH,
        num_planes_range=(7, 7),
        sats_per_plane_range=(6, 6),
        inclination_deg=EvenlySpaced(first=71, last=73.5, count=26),
        num_start_times=1,
        target_num_candidates=1000,
    )
    lucky = gridsearch(one_start, ORBIT_HEIGHT_m)
    several = gridsearch(replace(one_start, num_start_times=20), ORBIT_HEIGHT_m)
    is_exposed = lucky.is_passing & ~several.is_passing
    assert is_exposed.any()
    assert (several.rejections["start_time"][is_exposed] > 0).all()
    assert not (several.is_passing & ~lucky.is_passing).any()


@pytest.mark.parametrize("search", [SMALL_SEARCH, WITH_THRESHOLDS], ids=["no gap", "thresholds"])
def test_the_gap_on_record_is_real(search: SynthesisConfig) -> None:
    """Simulated alone, the user on record sees nothing above the best elevation on record."""
    result = gridsearch(replace(search, target_num_candidates=1000), ORBIT_HEIGHT_m)
    rejected = result.rejections[~result.is_passing]
    for candidate, rejection in zip(result.candidates[~result.is_passing], rejected, strict=True):
        start = draw_start_times(search, int(candidate["index"]), 3)[rejection["start_time"]]
        orbits = design_of(search, ORBIT_HEIGHT_m, candidate).orbits(zone_of(search))
        propagator = create_propagator("kepler", orbits, start, search.earth_frame)
        place = [[rejection[name]] for name in ("latitude_deg", "longitude_deg", "seconds_since_start")]
        time_utc = start + timedelta(seconds=float(rejection["seconds_since_start"]))
        assert (
            timedelta(0)
            <= time_utc - rejection["time_utc"].item().replace(tzinfo=UTC)
            < timedelta(milliseconds=1)
        )
        best_deg = rejection["best_elevation_deg"]
        assert best_deg < search.min_elevation_deg
        assert simulate_coverage(propagator, *place, best_deg + 1e-9).worst_coverage_pct == 0
        assert simulate_coverage(propagator, *place, best_deg - 1e-9).worst_coverage_pct == 100


def test_every_user_of_every_stage_is_in_the_region() -> None:
    """Otherwise a gap could reject a candidate that covers the region. The edges belong to it."""
    for name in ("regional_delta", "star", "global_delta", "iris2"):
        config = load_preset(name)
        south_deg, north_deg = config.latitude_range_deg
        west_deg, east_deg = config.longitude_range_deg
        for stage in stages_of(config):
            users, _ = stage_samples(config, stage, 0, SMALL_SEARCH.start_time_utc)
            assert (users.latitude_deg.min(), users.latitude_deg.max()) == (south_deg, north_deg)
            assert west_deg <= users.longitude_deg.min() <= users.longitude_deg.max() <= east_deg


def test_a_threshold_lets_exactly_that_coverage_pass() -> None:
    candidate = candidate_grid(SMALL_SEARCH)[0]
    start = SMALL_SEARCH.start_time_utc
    stage = replace(stages_of(SMALL_SEARCH)[2], min_coverage_pct=99.999)
    sparse = replace(SMALL_SEARCH, min_elevation_deg=25)
    found_pct = check_stage(sparse, ORBIT_HEIGHT_m, candidate, stage, start).coverage_pct
    assert 0 < found_pct < 99.999
    for threshold_pct, passes in ((found_pct, True), (np.nextafter(found_pct, 100), False)):
        check = check_stage(
            sparse, ORBIT_HEIGHT_m, candidate, replace(stage, min_coverage_pct=threshold_pct), start
        )
        assert check.passed == passes
        assert (check.gap is None) == passes


def test_skipping_small_candidates_changes_nothing_else() -> None:
    whole_grid = replace(SMALL_SEARCH, target_num_candidates=1000)
    everything = gridsearch(whole_grid, ORBIT_HEIGHT_m)
    skipping = gridsearch(replace(whole_grid, min_num_sats=52), ORBIT_HEIGHT_m)
    is_kept = everything.candidates["num_sats"] >= 52
    np.testing.assert_array_equal(skipping.candidates, everything.candidates[is_kept])
    assert skipping.rejections.tobytes() == everything.rejections[is_kept].tobytes()
    assert skipping.reduced_grid_size < skipping.full_grid_size == everything.full_grid_size


def test_a_minimum_that_is_too_high_hides_the_smallest_constellation() -> None:
    smallest = gridsearch(SMALL_SEARCH, ORBIT_HEIGHT_m).passing["num_sats"][0]
    skipping = gridsearch(replace(SMALL_SEARCH, min_num_sats=52), ORBIT_HEIGHT_m)
    assert smallest == 48 < skipping.passing["num_sats"][0]


def test_a_search_without_success_returns_no_candidates() -> None:
    too_few = gridsearch(replace(SMALL_SEARCH, sats_per_plane_range=(5, 6)), ORBIT_HEIGHT_m)
    assert len(too_few.passing) == 0
    assert len(too_few.candidates) == too_few.full_grid_size
    nothing_left = gridsearch(replace(SMALL_SEARCH, min_num_sats=1000), ORBIT_HEIGHT_m)
    assert len(nothing_left.passing) == 0
    assert nothing_left.num_entered.tolist() == [0, 0, 0]


def test_random_moments_lie_one_in_each_step_and_differ_between_start_times() -> None:
    stage = stages_of(SMALL_SEARCH)[2]
    first, second = draw_start_times(SMALL_SEARCH, 7, 2)

    def moments_s(config: SynthesisConfig, index: int, start: datetime) -> np.ndarray:
        return stage_samples(config, stage, index, start)[1]

    steps_s = moments_s(replace(SMALL_SEARCH, moment_layout="even"), 7, first)
    np.testing.assert_array_equal(steps_s, np.arange(len(steps_s)) * 660)
    random_s = moments_s(SMALL_SEARCH, 7, first)
    share_of_step = random_s / 660 - np.arange(len(steps_s))
    assert ((share_of_step >= 0) & (share_of_step < 1)).all() and len(random_s) == len(steps_s) > 20
    assert share_of_step.min() < 0.1 and share_of_step.max() > 0.9
    np.testing.assert_array_equal(random_s, moments_s(SMALL_SEARCH, 7, first))
    others = (SMALL_SEARCH, 7, second), (SMALL_SEARCH, 8, first), (replace(SMALL_SEARCH, seed=2), 7, first)
    for other in others:
        assert not np.isin(moments_s(*other), random_s).any()


def test_start_times_follow_from_seed_and_index_and_fill_the_window() -> None:
    middle, half_window = SMALL_SEARCH.start_time_utc, timedelta(hours=24)
    starts = [start for index in range(500) for start in draw_start_times(SMALL_SEARCH, index, 2)]
    assert starts == [start for index in range(500) for start in draw_start_times(SMALL_SEARCH, index, 2)]
    assert draw_start_times(replace(SMALL_SEARCH, seed=2), 0, 2) != starts[:2]
    assert draw_start_times(SMALL_SEARCH, 0, 5)[:2] == starts[:2]
    assert len(set(starts)) == 1000
    assert middle - half_window <= min(starts) < middle - 0.95 * half_window
    assert middle + 0.95 * half_window < max(starts) <= middle + half_window
    assert draw_start_times(replace(SMALL_SEARCH, start_time_window_s=0), 7, 1) == [middle]


def test_sgp4_can_replace_the_kepler_propagator() -> None:
    whole_grid = replace(SMALL_SEARCH, target_num_candidates=1000)
    kepler = gridsearch(whole_grid, ORBIT_HEIGHT_m)
    sgp4 = gridsearch(replace(whole_grid, propagator="sgp4"), ORBIT_HEIGHT_m)
    assert sgp4.rejections.tobytes() != kepler.rejections.tobytes()
    assert sgp4.passing["num_sats"][0] == kepler.passing["num_sats"][0]


def test_the_tables_hold_the_passing_designs_and_the_reason_of_every_rejection(tmp_path) -> None:
    result = gridsearch(SMALL_SEARCH, ORBIT_HEIGHT_m)
    result.passing_to_csv(tmp_path / "passing.csv")
    with open(tmp_path / "passing.csv", newline="") as file:
        assert [int(row["index"]) for row in csv.DictReader(file)] == result.passing["index"].tolist()

    result.candidates_to_hdf5(tmp_path / "candidates.h5")
    with h5py.File(tmp_path / "candidates.h5") as file:
        assert file.attrs["stages"].tolist() == ["ultrafast", "fast", "detailed"]
        np.testing.assert_array_equal(file["index"], result.candidates["index"])
        np.testing.assert_array_equal(file["stage"][()] == NOT_REJECTED, result.is_passing)
        np.testing.assert_array_equal(
            file["time_utc_ms"][()].astype("datetime64[ms]"), result.rejections["time_utc"]
        )
        for name in ("seconds_since_start", "latitude_deg", "longitude_deg", "best_elevation_deg"):
            np.testing.assert_array_equal(file[name], result.rejections[name])
        np.testing.assert_array_equal(file["inclination_deg"], result.candidates["inclination_deg"])


def test_every_tier_is_logged_once(caplog) -> None:
    with caplog.at_level(logging.DEBUG, logger="walkersim.synthesis.gridsearch"):
        result = gridsearch(SMALL_SEARCH, ORBIT_HEIGHT_m)
    tier_sizes = np.unique(result.candidates["num_sats"])
    assert [record.message.split()[0] for record in caplog.records] == [str(size) for size in tier_sizes]


def test_a_size_is_summed_up_from_its_rejections() -> None:
    result = gridsearch(replace(SMALL_SEARCH, target_num_candidates=1000), ORBIT_HEIGHT_m)
    for size in result.sizes:
        is_size = result.candidates["num_sats"] == size.num_sats
        rejections = result.rejections[is_size & ~result.is_passing]
        assert size.num_passed == np.count_nonzero(is_size & result.is_passing)
        assert size.num_rejected == tuple(np.count_nonzero(rejections["stage"] == k) for k in range(3))
        assert sum(size.gaps_per_latitude_band) == len(rejections)
        if len(rejections) == 0:
            assert size.closest is None and size.median_samples_to_rejection is None
            continue
        assert size.median_samples_to_rejection == np.median(rejections["num_samples"])
        assert size.closest.num_samples == rejections["num_samples"].max()
        assert (
            f"{size.num_sats} satellites: {is_size.sum()} candidates, no gap found in {size.num_passed}; "
            in (describe_size(size, SMALL_SEARCH.latitude_range_deg))
        )
