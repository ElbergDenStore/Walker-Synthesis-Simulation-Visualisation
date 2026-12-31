"""The runs of `planted_gaps.py` that docs/certificate.md reports, one CSV file each."""

import logging
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np

from walkersim.certification.exact_search import design_columns, write_rows
from walkersim.certification.gap_size import measure_gaps
from walkersim.certification.planted_gaps import (
    detection_in_stages,
    detection_of_mask,
    elevation_that_opens_gaps,
)
from walkersim.certification.selected_designs import SelectedDesign, selected_designs
from walkersim.config.synthesis import SynthesisConfig
from walkersim.coverage import time_grid
from walkersim.exact_coverage.exact_check import PAPER_FRAME, Design, ZoneRequirement
from walkersim.synthesis.stages import stages_of
from walkersim.users import equal_area_users

logger = logging.getLogger(__name__)

MASK_SHARES = [(1e-3, 1e-3), (1e-2, 1e-4), (1e-4, 1e-2), (1e-5, 1e-1), (3e-4, 3e-3), (3e-3, 3e-4)]
"""Area and time shares; the product is 1e-6, for which the last stage claims 99 %, or close to it."""
NUM_MASK_TRIALS = 10_000
PLANTED_SHARES = [1e-7, 3e-7, 1e-6, 1e-5]
NUM_START_TIMES = 100
LATITUDE_ALLOWANCE_deg = 0.01
"""The latitudes of a gap come from random points, which stop just short of its ends."""

# Designs in the middle of the exact inclination band, at the two heights of the paper's comparison table
# at which the paper's size covers with some margin.
DESIGNS_TO_OPEN = [
    Design("delta", 1200e3, 72.272727, 7, 6, 2),
    Design("delta", 1000e3, 76.818182, 4, 14, 2),
]


def run_masks(config: SynthesisConfig, path: Path) -> None:
    """Plant masks of several shapes against the grid of every stage."""
    rows = []
    for stage in stages_of(config):
        num_steps = len(time_grid(stage.duration_s, config.sample_time_s, stage.include_stop_time))
        for area_share, time_share in MASK_SHARES:
            for is_moving in (False, True):
                detection = detection_of_mask(
                    config.latitude_range_deg,
                    stage.num_ues,
                    num_steps,
                    area_share,
                    time_share,
                    is_moving,
                    NUM_MASK_TRIALS,
                    seed=0,
                )
                rows.append(
                    {
                        "stage": stage.name,
                        "num_ues": stage.num_ues,
                        "num_steps": num_steps,
                        "area_share": area_share,
                        "time_share": time_share,
                        "gap": "moving" if is_moving else "fixed",
                        "num_trials": detection.num_trials,
                        "predicted_probability": f"{detection.predicted_probability:.4f}",
                        "measured_probability": f"{detection.measured_probability:.4f}",
                    }
                )
        write_rows(path, rows)


def run_raised_limits(config: SynthesisConfig, path: Path, num_processes: int) -> None:
    """Open gaps of known size in covering designs and simulate them in every stage."""
    zone = paper_zone(config)
    cases = [(design, share) for design in DESIGNS_TO_OPEN for share in PLANTED_SHARES]
    with ProcessPoolExecutor(num_processes) as processes:
        rows = [row for rows in processes.map(partial(_raised_rows, config, zone), cases) for row in rows]
    write_rows(path, rows)


def run_selected_with_gaps(
    config: SynthesisConfig, data_folder: Path, path: Path, num_processes: int
) -> None:
    """Simulate the paper's designs that have a gap from many start times: how often are they accepted?"""
    paper_designs = [selected for selected in selected_designs(data_folder) if selected.source == "paper"]
    with ProcessPoolExecutor(num_processes) as processes:
        rows = list(processes.map(partial(_acceptance_row, config, paper_zone(config)), paper_designs))
    write_rows(path, [row for row in rows if row is not None])


def _raised_rows(config: SynthesisConfig, zone: ZoneRequirement, case: tuple[Design, float]) -> list[dict]:
    design, share = case
    raised_zone, gaps = elevation_that_opens_gaps(design, zone, share)
    stages = stages_of(config)
    detections = detection_in_stages(
        design, raised_zone, stages, config.sample_time_s, gaps.area_time_share, NUM_START_TIMES, seed=0
    )
    return [
        {
            **design_columns(design),
            "min_elevation_deg": f"{raised_zone.min_elevation_deg:.4f}",
            "gap_area_time_share": f"{gaps.area_time_share:.3g}",
            "gap_area_share": f"{gaps.area_share:.3g}",
            "gap_time_share": f"{gaps.time_share:.3g}",
            "stage": stage.name,
            "num_trials": detection.num_trials,
            "predicted_probability": f"{detection.predicted_probability:.4f}",
            "measured_probability": f"{detection.measured_probability:.4f}",
        }
        for stage, detection in zip(stages, detections, strict=True)
    ]


def _acceptance_row(config: SynthesisConfig, zone: ZoneRequirement, selected: SelectedDesign) -> dict | None:
    """Return how often the last stage rejects one design, or None if the design has no gap."""
    gaps = measure_gaps(selected.design, zone)
    if gaps.area_time_share == 0:
        return None
    last_stage = stages_of(config)[-1]
    row_latitudes_deg = np.unique(
        equal_area_users(zone.latitude_range_deg, config.longitude_range_deg, last_stage.num_ues).latitude_deg
    )
    south_deg, north_deg = gaps.latitude_range_deg
    (detection,) = detection_in_stages(
        selected.design,
        zone,
        (last_stage,),
        config.sample_time_s,
        gaps.area_time_share,
        NUM_START_TIMES,
        seed=0,
    )
    return {
        **design_columns(selected.design),
        "gap_area_time_share": f"{gaps.area_time_share:.3g}",
        "gap_area_share": f"{gaps.area_share:.3g}",
        "gap_time_share": f"{gaps.time_share:.3g}",
        "gap_south_deg": f"{south_deg:.3f}",
        "gap_north_deg": f"{north_deg:.3f}",
        "num_user_rows_in_gap": np.count_nonzero(
            (row_latitudes_deg >= south_deg - LATITUDE_ALLOWANCE_deg)
            & (row_latitudes_deg <= north_deg + LATITUDE_ALLOWANCE_deg)
        ),
        "num_trials": detection.num_trials,
        "predicted_rejection": f"{detection.predicted_probability:.4f}",
        "measured_rejection": f"{detection.measured_probability:.4f}",
    }


def paper_zone(config: SynthesisConfig) -> ZoneRequirement:
    """Return the region of a configuration with the Earth frame of the paper."""
    return ZoneRequirement(
        config.latitude_range_deg, config.min_elevation_deg, PAPER_FRAME, config.start_time_utc
    )
