"""The numbers behind the report's figures, against values that can be checked by hand."""

import json
from pathlib import Path

import numpy as np
import pytest

from tests.plotting.figures.population_raster import write_population_raster
from walkersim.cli import main
from walkersim.link.geometry import earth_central_angle_deg, ground_position_deg
from walkersim.plotting.figures import (
    array_pattern,
    beams_on_earth,
    constellation_views,
    coverage_area,
    delta_parameters,
    p618_figures,
    payload_power,
    population_density,
    propagator_altitude,
    seam_geometry,
    steering_loss,
    tx_gain_altitude,
    walker_star_inclined,
)
from walkersim.plotting.figures.designs import WalkerDesign
from walkersim.users.population import read_population


def test_steering_loss_at_both_ends() -> None:
    loss = steering_loss.loss_over_elevation(1000)
    # The user steers by 70 degrees, the satellite by arcsin(6378.137 / 7378.137 cos 20) = 54.32 degrees.
    assert loss.user_dB[0] == pytest.approx(-15 * np.log10(np.cos(np.radians(70))))
    assert loss.satellite_dB[0] == pytest.approx(-15 * np.log10(np.cos(np.radians(54.324))), abs=1e-3)
    assert (loss.user_dB[-1], loss.satellite_dB[-1]) == pytest.approx((0, 0), abs=1e-9)


def test_array_pattern_has_its_peak_half_power_and_null_where_theory_puts_them() -> None:
    num_elements = 42
    half_power_deg = np.degrees(np.arcsin(2 * 1.391 / (np.pi * num_elements)))
    first_null_deg = np.degrees(np.arcsin(2 / num_elements))
    gain_dB = array_pattern.relative_gain_dB(num_elements, np.array([0, half_power_deg, first_null_deg]))
    assert gain_dB[:2] == pytest.approx([0, -3.01], abs=0.01)
    assert gain_dB[2] < -100

    beam = array_pattern.pattern(num_elements)
    assert np.sin(np.radians(beam.neighbour_reuse_3_deg)) == pytest.approx(
        np.sqrt(3) * np.sin(np.radians(beam.neighbour_reuse_1_deg))
    )


def test_array_pattern_uses_the_report_s_42_elements() -> None:
    assert array_pattern.designed_elements_per_side() == 42


def test_gain_below_the_satellite_grows_with_the_square_of_the_height() -> None:
    gain_dBi = tx_gain_altitude.required_gain_dBi(np.array([600, 1200]))
    assert gain_dBi == pytest.approx([42 - 20 * np.log10(2), 42])
    assert tx_gain_altitude.gain_to_elements(36) == pytest.approx(1000)
    assert tx_gain_altitude.elements_to_gain(1000) == pytest.approx(36)


def test_covered_area_approaches_the_cap_seen_from_infinity() -> None:
    """From infinitely far away, everything within 90 - 20 degrees of the point below is covered."""
    cap_million_km2 = 2 * np.pi * 6.378137**2 * (1 - np.cos(np.radians(70)))
    assert coverage_area.area_million_km2(np.array(1e12)) == pytest.approx(cap_million_km2, rel=1e-6)


def test_seam_gap_at_the_equator_the_pole_and_the_highest_latitude() -> None:
    assert seam_geometry.seam_gap_deg(np.array([0.0, 90.0]), 90) == pytest.approx([26, 0], abs=1e-5)
    # At its highest latitude a track is 90 degrees from its node, so the tracks are 26 + 180 degrees apart.
    at_top_deg = np.degrees(
        np.arccos(np.sin(np.radians(80)) ** 2 + np.cos(np.radians(80)) ** 2 * np.cos(np.radians(206)))
    )
    assert seam_geometry.seam_gap_deg(np.array([80.0]), 80) == pytest.approx(at_top_deg, abs=1e-4)


def test_polar_tracks_do_not_drift() -> None:
    assert np.all(seam_geometry.track_drift_deg(np.array([0.0, 60.0, 90.0]), 90) == 0)
    # tan(45) = 1, so the drift at 45 degrees is arcsin(1 / tan(i))
    drift_deg = seam_geometry.track_drift_deg(np.array([45.0]), 80)
    assert drift_deg == pytest.approx(np.degrees(np.arcsin(1 / np.tan(np.radians(80)))))


def test_lower_inclination_never_needs_fewer_satellites() -> None:
    sweeps = walker_star_inclined.design_sweeps(height_step_km=50)
    totals = np.array([sweep.num_sats for sweep in sweeps])  # from 84 up to 90 degrees
    assert np.all(np.diff(totals, axis=0) <= 0)
    assert (totals[-1, 0], totals[-1, -1]) == (168, 52)


def test_the_note_on_inclined_stars_has_both_seams() -> None:
    note = walker_star_inclined.seam_note(walker_star_inclined.design_sweeps(height_step_km=700)[0])
    assert "18.4 degrees" in note and "25.5 degrees" in note


def test_payload_power_of_one_array() -> None:
    model = payload_power.PayloadModel()
    gain_linear = np.array([10**3.8])
    beams = payload_power.num_beams(gain_linear, model)[0]
    power = payload_power.payload_power(gain_linear, model)

    num_elements = np.ceil(10**3.2)
    assert power.num_elements == num_elements
    assert power.transceivers_W == pytest.approx(num_elements * (13 / 16 + 0.1))
    assert power.protocol_W == pytest.approx(12 * 0.5 * 0.05 * 0.2 * beams)
    assert power.beamforming_W == pytest.approx(1.25e-3 * num_elements * 0.1 * 0.2 * beams)


def test_mean_beam_power_lies_between_centre_and_edge() -> None:
    """With only a tiny footprint every beam is straight below: P G = PFD 4 pi h^2."""
    PFD_W_m2 = 10**-12.5 * 50
    straight_below_W = PFD_W_m2 * 4 * np.pi * 1e6**2
    model = payload_power.PayloadModel(min_elevation_deg=89.99)
    assert payload_power.mean_beam_power_times_gain_W(model) == pytest.approx(straight_below_W, rel=1e-4)
    edge_W = PFD_W_m2 * 4 * np.pi * 1.994e6**2 / np.cos(np.radians(54.3)) ** 1.5
    mean_W = payload_power.mean_beam_power_times_gain_W(payload_power.PayloadModel())
    assert straight_below_W < mean_W < edge_W


def test_directions_of_the_beams_on_the_ground() -> None:
    latitude_deg, longitude_deg = ground_position_deg(
        np.array([0.0, 0.1, 0.0, 0.0]), np.array([0.0, 0.0, 0.1, 0.99]), 550e3, 57, 9.3
    )
    central_deg = np.degrees(np.arcsin(0.1 * 6928.137 / 6378.137) - np.arcsin(0.1))
    assert (latitude_deg[0], longitude_deg[0]) == pytest.approx((57, 9.3))
    assert (latitude_deg[1], longitude_deg[1]) == pytest.approx((57 + central_deg, 9.3))
    assert longitude_deg[2] > 9.3 and latitude_deg[2] == pytest.approx(57, abs=0.01)
    assert np.isnan(latitude_deg[3])  # misses the Earth


def test_the_edge_of_coverage_is_the_earth_central_angle_away() -> None:
    latitude_deg, _ = beams_on_earth.footprint_edge(550)
    assert latitude_deg.max() - 57 == pytest.approx(earth_central_angle_deg(550e3, 20))


def test_beams_below_the_satellite_are_about_30_km_wide() -> None:
    beams = beams_on_earth.beam_grid(550, 37)
    outlines = beams_on_earth.beam_outlines(beams, 550)
    middle = np.hypot(beams.u_center, beams.v_center).argmin()
    height_km = np.ptp(outlines[middle, :, 1]) * np.pi / 180 * 6378.137
    assert height_km == pytest.approx(2 * 550 * 2 * 1.391 / (np.pi * beams.num_elements_u), rel=0.01)
    assert not np.isnan(outlines).any()


def test_stored_p618_values_are_those_of_the_report() -> None:
    study = p618_figures.aalborg_study("stored")
    # 12 and 20 GHz at 20 degrees, from docs/p618_comparison.md
    assert study.attenuation_dB[0, 1:] == pytest.approx([1.160, 3.969], abs=1e-3)
    loss_dB = p618_figures.loss_at_elevation_dB(p618_figures.regional_table("stored"), 20)
    assert loss_dB.shape == (30, 107)
    # both ends of the colour bar in the report's image
    assert (loss_dB.min(), loss_dB.max()) == pytest.approx((0.76, 5.0), abs=0.03)


def test_current_edition_of_p618(tmp_path: Path) -> None:
    itur = pytest.importorskip("itur")
    try:
        study = p618_figures.aalborg_study("current")
    except itur.DataUnavailableError as error:
        pytest.skip(f"the ITU maps are not on this machine and cannot be downloaded: {error}")
    # docs/p618_comparison.md, checked there against MATLAB R2026b
    assert study.attenuation_dB[0, 1:] == pytest.approx([0.825, 2.788], abs=1e-3)

    assert main(["figure", "rain-aalborg", "--edition", "current", "--output", str(tmp_path)]) == 0
    sidecar = json.loads((tmp_path / "p618_aalborg_freq_elevation_current.json").read_text(encoding="utf-8"))
    assert sidecar["command"] == "walkersim figure rain-aalborg --edition current"
    assert sidecar["config"]["edition"] == "P.618-14"


def test_population_density_of_equal_cells(tmp_path: Path) -> None:
    raster = write_population_raster(tmp_path / "people.tif", people_per_cell=5)
    cells = read_population(raster, (56.2, 57.8), (7.8, 10.8))
    density = population_density.people_per_km2(cells)
    cell_km = 2 * np.pi * 6378.137 / 360 / 120
    expected = 5 / (cell_km**2 * np.cos(np.radians(cells.latitude_deg)))
    assert density[:, -1] == pytest.approx(expected)
    assert np.isnan(density[:, cells.longitude_deg < 8]).all()


@pytest.mark.parametrize("value", [None, "/no/such/raster.tif"])
def test_population_density_names_the_variable_when_the_raster_is_missing(
    value: str | None, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("WALKERSIM_WORLDPOP_TIF", raising=False)
    if value:
        monkeypatch.setenv("WALKERSIM_WORLDPOP_TIF", value)
    with pytest.raises(SystemExit, match="WALKERSIM_WORLDPOP_TIF"):
        main(["figure", "population-density", "--output", str(tmp_path)])


def test_phasing_as_an_angle() -> None:
    assert delta_parameters.phasing_angle_deg(WalkerDesign(1000, 4, 14, 77, 2)) == 180


def test_delta_figures_take_a_new_sweep(tmp_path: Path) -> None:
    sweep = tmp_path / "sweep.csv"
    sweep.write_text(
        "orbit_height_km,constellation_type,num_planes,sats_per_plane,num_sats,inclination_deg,phasing\n"
        "1000,walker_delta,4,14,56,75.6,2\n"
        "1200,walker_delta,7,6,42,71.7,2\n",
        encoding="utf-8",
    )
    assert main(["figure", "delta-planes", "--sweep", str(sweep), "--output", str(tmp_path)]) == 0
    sidecar = json.loads((tmp_path / "Delta_Planes_vs_Altitude.json").read_text(encoding="utf-8"))
    assert sidecar["command"] == f"walkersim figure delta-planes --sweep {sweep}"
    assert "MATLAB" not in sidecar["notes"]


def test_a_1000_km_design_does_not_fly_at_1000_km_under_sgp4() -> None:
    """The numbers of docs/findings.md, point 6b."""
    kepler, sgp4 = propagator_altitude.fly(1000, 75)
    assert np.abs(kepler.height_error_km).max() < 1e-6
    assert sgp4.height_error_km.min() == pytest.approx(-7.4, abs=0.1)
    assert sgp4.height_error_km.max() == pytest.approx(7.0, abs=0.1)
    assert sgp4.height_error_km.mean() == pytest.approx(1.2, abs=0.1)


def test_polar_orbit_is_higher_over_the_south_pole_under_sgp4() -> None:
    kepler, sgp4 = propagator_altitude.fly(1000, 90)
    south, north = kepler.latitude_deg.argmin(), kepler.latitude_deg.argmax()
    # the ground at the poles is 21.38 km nearer to the Earth's centre
    assert kepler.altitude_km[[south, north]] == pytest.approx([1021.38, 1021.38], abs=0.01)
    assert sgp4.altitude_km[south] - sgp4.altitude_km[north] > 10


@pytest.mark.parametrize(
    ("kind", "orbit_height_km", "design"),
    [
        ("delta", 1000, (4, 14, 2)),
        ("star", 1000, (5, 13, 2.5)),
        ("delta", 700, (12, 8, 7)),
        ("star", 700, (6, 17, 3)),
    ],
)
def test_the_views_show_the_designs_of_the_report_s_table(
    kind: str, orbit_height_km: float, design: tuple[int, int, float]
) -> None:
    constellation = constellation_views.view_config(kind, orbit_height_km).constellation
    assert constellation.kind == kind
    assert constellation.orbit_height_m == orbit_height_km * 1000
    assert (constellation.num_planes, constellation.sats_per_plane, constellation.phasing) == design
