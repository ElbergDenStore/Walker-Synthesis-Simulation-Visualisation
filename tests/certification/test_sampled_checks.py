"""The strict sampled check, the planted gaps, and the list of selected designs."""

from pathlib import Path

import pytest

from walkersim.certification.corrected_counts import SampledSweepMissing, write_corrected_counts
from walkersim.certification.planted_gaps import (
    detection_in_stages,
    detection_of_mask,
    elevation_that_opens_gaps,
    predicted_detection,
)
from walkersim.certification.selected_designs import _run_key, selected_designs
from walkersim.certification.strict_check import STRICT_SAMPLING, check_strictly
from walkersim.config.presets import load_preset
from walkersim.config.synthesis import DetailedStageConfig
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement
from walkersim.synthesis.stages import stages_of

CONFIG = load_preset("regional_delta")
ZONE = ZoneRequirement(CONFIG.latitude_range_deg, 20.0)
COVERING = Design("delta", 1000e3, 76.818182, 4, 14, 2)
FEW_SAMPLES = DetailedStageConfig(certainty=0.9, uncovered_area_fraction=0.01, uncovered_time_fraction=0.01)


def test_the_strict_check_has_the_paper_s_number_of_samples():
    assert STRICT_SAMPLING.samples_per_axis() == 21_460


def test_the_strict_check_counts_uncovered_samples():
    covered = check_strictly(COVERING, ZONE, "paper_step", 0, 2, FEW_SAMPLES)
    assert (covered.num_uncovered_samples, covered.worst_coverage_pct) == (0, 100)
    sparse = check_strictly(Design("delta", 1000e3, 74.0, 4, 10, 2), ZONE, "short_step", 0, 2, FEW_SAMPLES)
    assert sparse.num_uncovered_samples >= sparse.num_ues_with_gap > 0
    assert sparse.num_steps == sparse.num_ues == FEW_SAMPLES.samples_per_axis()


def test_the_formula_gives_99_percent_for_the_paper_s_stage_3():
    assert predicted_detection(1e-6, 2146, 2146) == pytest.approx(0.99, abs=1e-4)


def test_a_large_mask_is_always_met_and_a_tiny_one_never():
    def share_met(area_share: float, time_share: float, is_moving: bool) -> float:
        return detection_of_mask(
            CONFIG.latitude_range_deg, 200, 100, area_share, time_share, is_moving, 50, seed=0
        ).measured_probability

    assert share_met(0.05, 0.5, is_moving=False) == 1
    assert share_met(0.05, 0.5, is_moving=True) == 1
    assert share_met(1e-9, 0.5, is_moving=False) == 0


def test_a_fixed_mask_is_met_as_often_as_a_user_stands_in_it():
    # One hundredth of a cell of the grid, for the whole time: about 1 in 100, whatever the number of steps.
    detection = detection_of_mask(CONFIG.latitude_range_deg, 200, 10, 5e-5, 0.9, False, 5000, seed=0)
    assert detection.measured_probability == pytest.approx(0.01, abs=0.005)


def test_a_planted_gap_has_the_wanted_size_and_goes_through_the_stages():
    raised, gaps = elevation_that_opens_gaps(COVERING, ZONE, 1e-5)
    assert gaps.area_time_share == pytest.approx(1e-5, rel=0.03)
    assert 20 < raised.min_elevation_deg < 22
    (first,) = detection_in_stages(
        COVERING, raised, stages_of(CONFIG)[:1], CONFIG.sample_time_s, gaps.area_time_share, 5, seed=0
    )
    assert first.num_trials == 5 and 0 <= first.num_detected <= 5
    assert first.predicted_probability == pytest.approx(200 * 17 * 1e-5, rel=0.05)


def test_the_table_of_counts_does_not_pass_off_exact_sweeps_as_sampled(tmp_path):
    with pytest.raises(SampledSweepMissing, match="git worktree add"):
        write_corrected_counts(Path("data"), tmp_path / "counts.csv")
    assert not (tmp_path / "counts.csv").exists()


def test_all_selected_designs_are_listed():
    selected = selected_designs(Path("data"))
    counts = {
        source: sum(s.source == source for s in selected) for source in ("paper", "regional_delta", "star")
    }
    assert counts["paper"] == 71
    assert counts["regional_delta"] > 1000
    shown_per_sweep = sum(s.is_shown for s in selected if s.source in ("regional_delta", "star"))
    assert shown_per_sweep == 2 * 71


def test_a_simulation_is_recognised_after_reading_the_file_again():
    design = "kind orbit_height_km num_planes sats_per_plane phasing inclination_deg"
    row = dict.fromkeys(f"{design} earth_frame time_grid".split(), "x")
    assert _run_key(row | {"start_number": 3}) == _run_key(row | {"start_number": "3", "wall_time_s": "1"})
