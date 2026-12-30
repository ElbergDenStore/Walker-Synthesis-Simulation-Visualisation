"""Throughput of users spread evenly and of users placed by population, under the same Walker Star (report).

Port of compare_ue_distribution.m: 18 332 users for three hours at 12 GHz. Every beam meets the PFD target.
The report's images were made when the beam grid still gave every beam the maximum EIRP density; the option
`--all-beams-at-max-EIRP` does the same.
"""

import argparse
from dataclasses import replace
from pathlib import Path

import numpy as np
from matplotlib.figure import Figure

from walkersim.config import SimulationConfig
from walkersim.link.setup import LinkSetup, all_beams_at_max_EIRP, link_setup
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.report_runs import (
    add_run_argument,
    population_users_config,
    require_link,
    run_for_figure,
    save_run_figure,
    star_config,
)
from walkersim.plotting.figures.run_statistics import draw_panel

MAX_EIRP_FLAG = "--all-beams-at-max-EIRP"

PFD_NOTES = (
    "Every beam meets the PFD target. In the report's image every beam has the maximum EIRP density instead "
    "and exceeds the target, so the report shows about twice the throughput (docs/findings.md, point 7). "
    f"{MAX_EIRP_FLAG} draws that. "
)
MAX_EIRP_NOTES = (
    "Every beam has the maximum EIRP density and exceeds the PFD target, as in the report's image "
    "(docs/findings.md, point 7). This is not a system that keeps the PFD limit. "
)
SEAM_NOTES = (
    "The report's run spaced the planes of the Walker Star for latitude 0, not for the southern edge of the "
    f"region. With {MAX_EIRP_FLAG} --seam-latitude-deg 0, the figure for uniform users has every number "
    "printed in the report's, to 0.01. The beam frame, the bandwidth per beam and the 15 interfering beams are "
    "MATLAB's (docs/findings.md, points 10a to 10c)."
)


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the options of both figures."""
    add_run_argument(parser)
    parser.add_argument(
        MAX_EIRP_FLAG,
        action="store_true",
        help="give every beam the maximum EIRP density, as in the report; this exceeds the PFD target",
    )
    parser.add_argument(
        "--seam-latitude-deg",
        type=float,
        help="latitude for which the planes of the Walker Star are spaced; the report's run used 0 (without "
        "this option: the southern edge of the region)",
    )


def make_uniform(output_dir: Path, **options) -> list[Path]:
    """Write `cdf_uniform.png`. The options are those of `add_arguments`."""
    return _make(output_dir / "cdf_uniform.png", "throughput-uniform", star_config(), **options)


def make_population(output_dir: Path, run: Path | None = None, **options) -> list[Path]:
    """Write `cdf_population.png`. The options are those of `add_arguments`."""
    name = "throughput-population"
    config = replace(star_config(), users=population_users_config(name, run))
    return _make(output_dir / "cdf_population.png", name, config, run=run, **options)


def excess_over_PFD_target_dB(strong: LinkSetup, on_target: LinkSetup) -> tuple[float, float]:
    """Return the smallest and the largest amount by which the beams of `strong` exceed the PFD target."""
    excess_dB = strong.beam_grid.EIRP_density_dBm_Hz - on_target.beam_grid.EIRP_density_dBm_Hz
    return float(np.min(excess_dB)), float(np.max(excess_dB))


def _make(
    path: Path,
    name: str,
    config: SimulationConfig,
    run: Path | None = None,
    all_beams_at_max_EIRP: bool = False,
    seam_latitude_deg: float | None = None,
) -> list[Path]:
    if run is not None and (all_beams_at_max_EIRP or seam_latitude_deg is not None):
        raise SystemExit(f"{name}: --run shows a finished run, which the other options cannot change")
    constellation = replace(config.constellation, seam_latitude_deg=seam_latitude_deg)
    config = replace(config, constellation=constellation)
    setup, excess_dB = _strong_beams(config) if all_beams_at_max_EIRP else (None, None)

    figure_run = run_for_figure(config, run, setup)
    require_link(figure_run, name)
    figure = draw_panel(figure_run.run)
    if excess_dB is not None:
        _say_in_title(figure, excess_dB)

    command = figure_command(name, run=run, seam_latitude_deg=seam_latitude_deg)
    if all_beams_at_max_EIRP:
        command += f" {MAX_EIRP_FLAG}"
    return save_run_figure(
        figure,
        path,
        figure_run,
        command=command,
        about_report=(MAX_EIRP_NOTES if all_beams_at_max_EIRP else PFD_NOTES) + SEAM_NOTES,
        more_settings={"all_beams_at_max_EIRP": all_beams_at_max_EIRP} if run is None else None,
    )


def _strong_beams(config: SimulationConfig) -> tuple[LinkSetup, tuple[float, float]]:
    """Return the set-up with every beam at the maximum EIRP, and by how much it exceeds the PFD target."""
    on_target = link_setup(config.link, config.constellation.orbit_height_m, config.min_elevation_deg)
    strong = all_beams_at_max_EIRP(on_target)
    return strong, excess_over_PFD_target_dB(strong, on_target)


def _say_in_title(figure: Figure, excess_dB: tuple[float, float]) -> None:
    lowest, highest = excess_dB
    warning = f"All Beams at Maximum EIRP, {lowest:.1f} to {highest:.1f} dB above the PFD Target"
    figure.suptitle(f"{figure.get_suptitle()}\n{warning}", fontsize=10, weight="bold")
