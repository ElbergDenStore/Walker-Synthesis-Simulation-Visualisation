"""The settings with which a sampled search spends its time on the one design that it shows."""

from dataclasses import replace

import numpy as np
import pytest

from walkersim.config.presets import load_preset
from walkersim.config.synthesis import DetailedStageConfig, EvenlySpaced, StageConfig
from walkersim.simulate import simulate
from walkersim.synthesis.candidates import candidate_grid, design_of, zone_of
from walkersim.synthesis.closer_look import gap_at, look_closer
from walkersim.synthesis.evaluation import SEEN_CLOSER
from walkersim.synthesis.explain import simulation_of
from walkersim.synthesis.explanation import explain_design
from walkersim.synthesis.gridsearch import gridsearch
from walkersim.synthesis.stages import check_stage, draw_start_times, stages_of

HEIGHT_m = 1000e3
SEARCH = replace(
    load_preset("regional_delta"),
    verification="sampled",
    num_planes_range=(4, 8),
    sats_per_plane_range=(7, 14),
    inclination_deg=EvenlySpaced(first=75, last=78, count=25),
    min_num_sats=52,
    max_num_sats=64,
    target_num_candidates=1,
    stop_at_fewest_planes=True,
    num_confirming_start_times=3,
)


def test_only_the_design_shown_goes_through_the_last_stage() -> None:
    result = gridsearch(SEARCH, HEIGHT_m, num_threads=1)
    assert set(result.passing["num_sats"]) == {56} and set(result.passing["num_planes"]) == {4}
    assert np.count_nonzero(result.num_samples[:, -1]) < 3 < len(result.passing)
    # Designs of the same size with 7 or 8 planes were not needed any more.
    assert result.candidates["num_planes"][-1] == 4


def test_the_closer_look_rejects_first_and_its_gap_can_be_seen_again() -> None:
    blind = StageConfig(num_ues=2, duration_s=660.0)  # which hardly rejects anything
    hardly = DetailedStageConfig(certainty=0.5, uncovered_area_fraction=0.5, uncovered_time_fraction=0.5)
    config = replace(SEARCH, ultrafast=blind, fast=blind, detailed=hardly)
    config = replace(config, max_num_sats=52, num_planes_range=(4, 4))
    result = gridsearch(config, HEIGHT_m, num_threads=1)
    assert len(result.passing) == 0  # 52 in 4 planes cover nowhere in this grid
    seen = np.flatnonzero(result.rejections["start_time"] == SEEN_CLOSER)
    assert len(seen) > 3
    for row in seen[:5]:
        text, gap = explain_design(config, HEIGHT_m, result.candidates[row])
        if gap.start_time == SEEN_CLOSER:  # and not seen by the stages from the first start times
            assert "a closer look at one repeat of the pattern" in text
        stored = look_closer(config, HEIGHT_m, result.candidates[row])
        gap = gap_at(stored, config, stage=2)
        assert gap.best_elevation_deg == result.rejections["best_elevation_deg"][row]
        seen_again = simulate(simulation_of(config, HEIGHT_m, result.candidates[row], gap), num_threads=1)
        assert seen_again.coverage.num_uncovered_steps.max() >= 1


def test_designs_that_did_not_enter_a_stage_do_not_count_as_passed_there() -> None:
    result = gridsearch(SEARCH, HEIGHT_m, num_threads=1)
    assert len(result.passing) > 1 == result.num_passed[-1]
    assert np.all(result.num_entered >= result.num_passed)


def test_a_gap_found_late_rejects_the_design_and_can_be_seen_again(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("walkersim.synthesis.confirmation._has_gap_seen_closer", lambda *_: False)
    blind = StageConfig(num_ues=2, duration_s=660.0)  # which hardly rejects anything
    config = replace(SEARCH, ultrafast=blind, fast=blind, max_num_sats=52, num_planes_range=(4, 4))
    result = gridsearch(config, HEIGHT_m, num_threads=1)
    assert len(result.passing) == 0  # 52 in 4 planes cover nowhere in this grid
    late = np.flatnonzero(result.rejections["start_time"] >= config.num_start_times)
    assert len(late) > 3
    for row in late[:5]:
        rejection, candidate = result.rejections[row], result.candidates[row]
        starts = draw_start_times(config, int(candidate["index"]), int(rejection["start_time"]) + 1)
        stage = stages_of(config)[rejection["stage"]]
        assert not check_stage(config, HEIGHT_m, candidate, stage, starts[-1]).passed


def test_a_star_has_every_distance_between_its_planes_that_is_asked_for() -> None:
    ratios = EvenlySpaced(first=0.5, last=1, count=3)
    config = replace(
        SEARCH,
        kind="star",
        num_planes_range=(1, 3),
        min_num_sats=0,
        max_num_sats=30,
        inclination_deg=EvenlySpaced(first=90, last=90, count=1),
        seam_ratio=ratios,
    )
    grid = candidate_grid(config)
    assert grid["num_sats"].max() <= 30
    three = grid[(grid["num_planes"] == 3) & (grid["sats_per_plane"] == 8)]
    assert three["seam_ratio"].tolist() == [0.5, 0.75, 1]
    spacings = [design_of(config, HEIGHT_m, one).plane_spacing_deg for one in three]
    assert spacings == [180 / 2.5, 180 / 2.75, 60]
    assert np.count_nonzero((grid["num_planes"] == 1) & (grid["sats_per_plane"] == 8)) == 1
    nodes = [
        orbit.ascending_node_rad for orbit in design_of(config, HEIGHT_m, three[2]).orbits(zone_of(config))
    ]
    np.testing.assert_allclose(np.degrees(nodes[::8]), [0, 60, 120])
