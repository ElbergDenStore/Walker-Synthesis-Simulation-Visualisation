"""The report's figures that need a simulation: their numbers, options and notes."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from matplotlib.figure import Figure

from tests.plotting.figures.population_raster import write_population_raster
from tests.plotting.figures.small_runs import shrink_report_runs, small
from walkersim.cli import main
from walkersim.coverage import simulate_service
from walkersim.link.beams import half_power_radius, hexagonal_beams
from walkersim.link.setup import all_beams_at_max_EIRP, link_setup
from walkersim.plotting.figures import (
    coverage_gap,
    interference,
    propagator_table,
    report_coverage,
    satellite_load,
    user_throughput,
)
from walkersim.plotting.figures.report_runs import save_run_figure, simulated_run, star_config
from walkersim.results import save_run
from walkersim.simulate import propagator_from_config, simulate

# The numbers printed in the report's two maps, from the southern to the northern latitude
REPORT_MEAN_SATELLITES = {
    "star": [1.4, 1.6, 1.8, 2.2, 2.8, 4.2, 5.1, 5.5],
    "delta": [1.3, 1.6, 2.1, 2.3, 2.4, 2.5, 2.4, 2.3],
}


def read_sidecar(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("kind", ["star", "delta"])
def test_mean_satellites_are_those_printed_in_the_report(kind: str) -> None:
    run = report_coverage.simulate_grid(report_coverage.grid_config(kind))
    by_latitude = run.result.coverage.mean_visible_satellites.reshape(8, 4)
    expected = np.repeat(np.array(REPORT_MEAN_SATELLITES[kind])[:, None], 4, axis=1)
    np.testing.assert_allclose(by_latitude.round(1), expected, atol=1e-9)


def test_the_propagator_table_equals_the_report() -> None:
    measured = propagator_table.asymmetries()
    kepler, sgp4 = measured["Kepler"], measured["SGP4"]
    # Half a unit of the last printed digit, and 1 cm for MATLAB's rounding of the Kepler positions
    assert (kepler.ascending_descending_m, kepler.north_south_m) == pytest.approx((1.85, 1.83), abs=0.015)
    assert kepler.equator_spread_m == pytest.approx(4.46, abs=0.015)
    assert sgp4.ascending_descending_m == pytest.approx(16.49, abs=0.015)
    assert sgp4.north_south_m == pytest.approx(14_478.35, abs=0.015)
    assert sgp4.equator_spread_m == pytest.approx(30.62, abs=0.015)


def test_equator_altitudes_are_interpolated_in_latitude() -> None:
    latitude_deg = np.array([-1.0, 3.0, 2.0, -2.0])
    altitude_m = np.array([100.0, 500.0, 40.0, 20.0])
    northward_m, southward_m = propagator_table.equator_altitudes(latitude_deg, altitude_m)
    np.testing.assert_allclose(northward_m, [200])
    np.testing.assert_allclose(southward_m, [30])


def test_the_user_in_the_gap_is_covered_again_later() -> None:
    config = coverage_gap.gap_config()
    users = coverage_gap.users_and_gap(config)
    times_s = np.array([coverage_gap.GAP_TIME_S, coverage_gap.CLOSED_TIME_S])
    num_visible = simulate_service(
        propagator_from_config(config),
        users.latitude_deg,
        users.longitude_deg,
        times_s,
        config.min_elevation_deg,
    ).num_visible
    assert list(num_visible[-1]) == [0, 1]
    distance_deg = np.hypot(
        users.latitude_deg - coverage_gap.GAP_LATITUDE_DEG,
        users.longitude_deg - coverage_gap.GAP_LONGITUDE_DEG,
    )
    is_near = (distance_deg > 0) & (distance_deg < 10)
    assert is_near.sum() > 5 and np.all(num_visible[is_near, 0] > 0)


def test_the_worst_snapshot_has_the_lowest_SIR_and_its_first_ring() -> None:
    config = replace(interference.aalborg_config(3), sample_time_s=10)
    run = simulated_run(config)
    snapshot = interference.worst_snapshot(run)
    SIR_dB = run.result.link.budget.SIR_dB
    assert SIR_dB[snapshot.ue, snapshot.time_step] == np.nanmin(SIR_dB)

    beam_grid = run.result.link.setup.beam_grid
    u, v = beam_grid.u_center[snapshot.beams], beam_grid.v_center[snapshot.beams]
    np.testing.assert_allclose(
        np.hypot(u[1:] - u[0], v[1:] - v[0]), 3 * half_power_radius(beam_grid.num_elements_u)
    )
    assert np.all(beam_grid.channel[snapshot.beams] == beam_grid.channel[snapshot.beams[0]])
    assert snapshot.gain_dB[0] == snapshot.gain_dB.max()


def test_the_half_power_outline_is_a_rounded_square() -> None:
    u, v = interference.half_power_outline(42, num_points=9)  # every 45 degrees, first along u
    radius = np.hypot(u, v) / half_power_radius(42)
    assert radius[0] == pytest.approx(1, abs=0.005)
    # On the diagonal each of the two factors loses 1.5 dB: at x = 1.007 instead of 1.391 in sin(x) / x.
    assert radius[1] == pytest.approx(0.724 * np.sqrt(2), abs=0.01)


def test_users_are_counted_per_satellite_and_time() -> None:
    serving_satellite = np.array([[0, 2], [0, -1], [1, 2]])
    counts = satellite_load.users_per_satellite(serving_satellite, num_sats=4)
    np.testing.assert_array_equal(counts, [[2, 0], [1, 0], [0, 2], [0, 0]])


def test_peak_beam_load_holds_the_users_of_the_busiest_satellite() -> None:
    run = simulated_run(small(star_config()))
    load = satellite_load.peak_beam_load(run)
    per_satellite = satellite_load.users_per_satellite(run.result.service.serving_satellite, 65)
    assert load.users_per_beam.sum() == per_satellite.max()
    assert per_satellite[load.satellite, load.time_step] == per_satellite.max()


def test_steering_angles_have_north_up_and_east_to_the_right() -> None:
    sine = np.sin(np.radians(30))
    east_deg, north_deg = satellite_load.steering_angles_deg(np.array([sine, 0, 0]), np.array([0, -sine, 0]))
    np.testing.assert_allclose(east_deg, [0, -30, 0], atol=1e-12)
    np.testing.assert_allclose(north_deg, [30, 0, 0], atol=1e-12)


def test_beams_at_max_EIRP_exceed_the_PFD_target_most_below_the_satellite() -> None:
    link = star_config().link
    on_target = link_setup(link, 1e6, 20)
    strong = all_beams_at_max_EIRP(on_target)
    # MATLAB's stored value in plotting_scripts/figures/ue_distribution/Compare_UE_20260602_151725/
    np.testing.assert_allclose(strong.beam_grid.EIRP_density_dBm_Hz, -11.966235159621789, atol=1e-9)
    assert np.array_equal(strong.beam_grid.u_center, on_target.beam_grid.u_center)

    excess_dB = strong.beam_grid.EIRP_density_dBm_Hz - on_target.beam_grid.EIRP_density_dBm_Hz
    straight_down = np.hypot(on_target.beam_grid.u_center, on_target.beam_grid.v_center).argmin()
    assert excess_dB.argmax() == straight_down
    assert user_throughput.excess_over_PFD_target_dB(strong, on_target) == pytest.approx(
        (2.7, 10.0), abs=0.05
    )


def test_the_strong_beams_are_named_in_title_command_and_notes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shrink_report_runs(monkeypatch)
    titles = []

    def save_and_note_title(figure: Figure, *arguments, **options) -> list[Path]:
        titles.append(figure.get_suptitle())
        return save_run_figure(figure, *arguments, **options)

    monkeypatch.setattr(user_throughput, "save_run_figure", save_and_note_title)
    options = ["--seam-latitude-deg", "0", "--all-beams-at-max-EIRP"]
    assert main(["figure", "throughput-uniform", *options, "--output", str(tmp_path)]) == 0

    assert "All Beams at Maximum EIRP, 2.7 to 10.0 dB above the PFD Target" in titles[0]
    sidecar = read_sidecar(tmp_path / "cdf_uniform.json")
    assert sidecar["command"] == " ".join(["walkersim figure throughput-uniform", *options])
    assert sidecar["config"]["all_beams_at_max_EIRP"] is True
    assert "not a system that keeps the PFD limit" in sidecar["notes"]


def test_a_run_folder_is_drawn_instead_of_simulating(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = small(star_config())
    folder = save_run(simulate(config), config, tmp_path / "run")
    monkeypatch.setattr("walkersim.plotting.figures.report_runs.simulate", None)
    assert main(["figure", "throughput-uniform", "--run", str(folder), "--output", str(tmp_path)]) == 0
    sidecar = read_sidecar(tmp_path / "cdf_uniform.json")
    assert sidecar["command"] == f"walkersim figure throughput-uniform --run {folder}"
    assert sidecar["config"]["users"]["num_ues"] == 30
    assert "not those of the report's figure" in sidecar["notes"]

    with pytest.raises(SystemExit, match="cannot change"):
        main(["figure", "throughput-uniform", "--run", str(folder), "--all-beams-at-max-EIRP"])
    with pytest.raises(SystemExit, match="another frequency reuse factor"):
        main(["figure", "interference-reuse-1", "--run", str(folder)])
    with pytest.raises(SystemExit, match="not a run folder"):
        main(["figure", "users-uniform", "--run", str(tmp_path)])


def test_the_gain_option_changes_the_beams(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    shrink_report_runs(monkeypatch)
    raster = write_population_raster(tmp_path / "people.tif", people_per_cell=5)
    monkeypatch.setenv("WALKERSIM_WORLDPOP_TIF", str(raster))
    assert main(["figure", "beam-load", "--tx-gain-dbi", "40", "--output", str(tmp_path)]) == 0
    sidecar = read_sidecar(tmp_path / "full_fov.json")
    assert sidecar["command"] == "walkersim figure beam-load --tx-gain-dbi 40"
    assert sidecar["config"]["link"]["tx_gain_dBi"] == 40
    assert sidecar["seed"] == 0


def test_beam_outlines_are_as_wide_as_the_half_power_beam() -> None:
    beam_grid = hexagonal_beams(40, 1e6, 20, -115, 3)
    outline_deg = satellite_load.beam_outlines_deg(beam_grid)[
        np.hypot(beam_grid.u_center, beam_grid.v_center).argmin()
    ]
    expected_deg = 2 * np.degrees(np.arcsin(half_power_radius(beam_grid.num_elements_u)))
    np.testing.assert_allclose(np.ptp(outline_deg, axis=0), expected_deg)
