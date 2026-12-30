"""Small versions of the simulations behind the report's figures, so that a test takes a second."""

from dataclasses import replace

import pytest

from walkersim.config import SimulationConfig
from walkersim.link.setup import LinkSetup
from walkersim.plotting.figures import coverage_gap, report_runs
from walkersim.results import SavedRun

NUM_UES = 30
NUM_STEPS = 5


def small(config: SimulationConfig) -> SimulationConfig:
    """Return the simulation with at most 30 evenly spread users and 5 time steps."""
    duration_s = min(config.duration_s, (NUM_STEPS - 1) * config.sample_time_s)
    users = config.users
    if users.kind == "equal_area":
        users = replace(users, num_ues=min(users.num_ues, NUM_UES))
    return replace(config, duration_s=duration_s, users=users)


def shrink_report_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the figures simulate small runs, and draw the gap on the map that comes with the package."""
    simulate_run = report_runs.simulated_run

    def simulate_small_run(config: SimulationConfig, link_setup: LinkSetup | None = None) -> SavedRun:
        return simulate_run(small(config), link_setup)

    monkeypatch.setattr(report_runs, "simulated_run", simulate_small_run)
    monkeypatch.setattr(coverage_gap, "OVERVIEW_MAP", "110m")
    monkeypatch.setattr(coverage_gap, "CLOSE_MAP", "110m")
