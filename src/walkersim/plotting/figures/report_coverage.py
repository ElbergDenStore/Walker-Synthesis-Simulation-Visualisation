"""Mean satellites in view of the Walker Star and Delta, and the elevations users see them at (report)."""

from dataclasses import replace
from pathlib import Path

import numpy as np

from walkersim.config import SimulationConfig, load_preset
from walkersim.coverage import simulate_coverage, time_grid
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.report_runs import (
    HOUR_S,
    WEST_DEG,
    FigureRun,
    add_run_argument,
    run_for_figure,
    save_run_figure,
    star_config,
    uniform_users,
)
from walkersim.plotting.figures.run_maps import draw_mean_satellites
from walkersim.plotting.figures.run_statistics import draw_elevation
from walkersim.results import SavedRun, SimulationResult
from walkersim.simulate import propagator_from_config
from walkersim.users import Users

add_arguments = add_run_argument

# plot_star_vs_delta_comparison.m ends its region one degree earlier than the other scripts.
GRID_EAST_DEG = 32.5
NUM_GRID_LATITUDES = 8
NUM_GRID_LONGITUDES = 4

DELTA_INCLINATION_DEG = 76.9090909090909  # of the paper's design at 1000 km

STAR_NOTES = (
    "The values are those of the report at all eight latitudes, to the one decimal it prints. The report "
    "spreads colour between the users; here only the simulated points are coloured."
)
DELTA_NOTES = f"{STAR_NOTES} The report's script rounds the inclination of 76.91 degrees to 77."
ELEVATION_NOTES = (
    "The run behind the report's image is not recorded. Of the constellations tried, only the 5 x 13 Walker "
    "Star has its shape, with the peak near 36 degrees; the 4 x 14 Delta peaks near 30 and the 4 x 16 Star "
    "near 32. The heights of the report's bars add up to about 2.9 million samples, which is 2000 users over "
    "24 hours of minutes, so that is simulated here. The report counts occurrences; here the bars are a "
    "probability density, as the report's caption says. Only the serving satellite counts, not every "
    "visible one."
)


def grid_users(config: SimulationConfig) -> Users:
    """Return the report's 32 users: 8 latitudes by 4 longitudes, evenly spaced and on the region's edges."""
    latitude_deg, longitude_deg = np.meshgrid(
        np.linspace(*config.latitude_range_deg, NUM_GRID_LATITUDES),
        np.linspace(*config.users.longitude_range_deg, NUM_GRID_LONGITUDES),
        indexing="ij",
    )
    return Users(latitude_deg.ravel(), longitude_deg.ravel())


def grid_config(kind: str) -> SimulationConfig:
    """Return the 48 hours of the report's Star or Delta at 1000 km, without a link."""
    star = star_config()
    constellation = star.constellation
    if kind == "delta":
        design = load_preset("default_walker_delta").constellation
        constellation = replace(
            design, num_planes=4, sats_per_plane=14, phasing=2, inclination_deg=DELTA_INCLINATION_DEG
        )
    users = replace(
        uniform_users(NUM_GRID_LATITUDES * NUM_GRID_LONGITUDES), longitude_range_deg=(WEST_DEG, GRID_EAST_DEG)
    )
    return replace(star, duration_s=48 * HOUR_S - 1, constellation=constellation, users=users, link=None)


def simulate_grid(config: SimulationConfig) -> SavedRun:
    """Count the satellites that the report's 32 users see. The configuration has no name for such a grid."""
    users = grid_users(config)
    times_s = time_grid(config.duration_s, config.sample_time_s)
    coverage = simulate_coverage(
        propagator_from_config(config),
        users.latitude_deg,
        users.longitude_deg,
        times_s,
        config.min_elevation_deg,
    )
    result = SimulationResult(users, times_s, coverage, None, None, wall_time_s={}, num_threads=1)
    return SavedRun(config, result, {"seed": None})


def elevation_config() -> SimulationConfig:
    """Return the run that reproduces the report's histogram: see `ELEVATION_NOTES`."""
    return replace(star_config(), duration_s=24 * HOUR_S - 1, users=uniform_users(2000), link=None)


def make_star(output_dir: Path, run: Path | None = None) -> list[Path]:
    """Write `star_coverage_1000.png`."""
    return _make_map(output_dir, "star", run, STAR_NOTES)


def make_delta(output_dir: Path, run: Path | None = None) -> list[Path]:
    """Write `delta_coverage_1000.png`."""
    return _make_map(output_dir, "delta", run, DELTA_NOTES)


def make_elevation(output_dir: Path, run: Path | None = None) -> list[Path]:
    """Write `elevation_hist.png`."""
    figure_run = run_for_figure(elevation_config(), run)
    if figure_run.run.result.service is None:
        raise SystemExit(f"--run {run}: no service history; simulate it with --store-service")
    return save_run_figure(
        draw_elevation(figure_run.run),
        output_dir / "elevation_hist.png",
        figure_run,
        command=figure_command("elevation-histogram", run=run),
        about_report=ELEVATION_NOTES,
    )


def _make_map(output_dir: Path, kind: str, folder: Path | None, about_report: str) -> list[Path]:
    config = grid_config(kind)
    settings = None
    if folder is None:
        figure_run = FigureRun(simulate_grid(config), None, has_report_settings=True)
        settings = {
            "users": {
                "kind": "grid",
                "latitudes": NUM_GRID_LATITUDES,
                "longitudes": NUM_GRID_LONGITUDES,
                "longitude_range_deg": config.users.longitude_range_deg,
            }
        }
    else:
        figure_run = run_for_figure(config, folder)
    return save_run_figure(
        draw_mean_satellites(figure_run.run),
        output_dir / f"{kind}_coverage_1000.png",
        figure_run,
        command=figure_command(f"mean-satellites-{kind}", run=folder),
        about_report=about_report,
        more_settings=settings,
    )
