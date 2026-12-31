"""The numbers behind the paper's figures."""

from pathlib import Path

import numpy as np
import pytest

from walkersim.constants import EARTH_RADIUS_EQUATOR_m, EARTH_RADIUS_POLE_m
from walkersim.plotting.figures import coverage_vs_population, delta_vs_star, region_map
from walkersim.plotting.figures.designs import design_at, read_designs
from walkersim.plotting.figures.orbit_altitude import altitude_over_latitude
from walkersim.plotting.figures.stored_sweeps import PAPER_SWEEP
from walkersim.plotting.figures.walker_star_analytical import paper_star_sweep


def height_above_ellipse_km(orbit_height_km: float, geocentric_latitude_deg: float) -> float:
    """Return the distance from a satellite to the nearest point of the meridian ellipse, by trying many."""
    radius_m = EARTH_RADIUS_EQUATOR_m + orbit_height_km * 1000
    angle = np.radians(geocentric_latitude_deg)
    satellite = radius_m * np.array([np.cos(angle), np.sin(angle)])
    around = np.linspace(0, np.pi / 2, 1_000_001)
    ellipse = np.stack([EARTH_RADIUS_EQUATOR_m * np.cos(around), EARTH_RADIUS_POLE_m * np.sin(around)])
    return np.hypot(*(ellipse - satellite[:, None])).min() / 1000


def test_altitude_at_the_equator_and_the_poles() -> None:
    latitude_deg, altitude_km = altitude_over_latitude(1000, 90)
    at_pole_km = 1000 + (EARTH_RADIUS_EQUATOR_m - EARTH_RADIUS_POLE_m) / 1000

    assert np.all(np.diff(latitude_deg) >= 0)
    assert altitude_km[np.abs(latitude_deg).argmin()] == pytest.approx(1000, abs=1e-3)
    assert latitude_deg[-1] > 89.8  # the pole of the orbit is 0.14 degrees from the Earth's in 2025
    assert altitude_km[-1] == pytest.approx(at_pole_km, abs=1e-3)


@pytest.mark.parametrize("inclination_deg", [55, 75])
def test_altitude_at_the_highest_latitude_of_an_inclined_orbit(inclination_deg: float) -> None:
    """The precession of the Earth's axis shifts that latitude by up to 0.15 degrees, or 0.05 km."""
    latitude_deg, altitude_km = altitude_over_latitude(1000, inclination_deg)
    assert latitude_deg[-1] == pytest.approx(inclination_deg, abs=0.35)  # geodetic is up to 0.19 larger
    assert altitude_km[-1] == pytest.approx(height_above_ellipse_km(1000, inclination_deg), abs=0.06)


def test_region_outline_is_closed_and_stays_on_the_sides() -> None:
    longitude_deg, latitude_deg = region_map.region_outline((54, 84), (-73, 33))
    assert (longitude_deg[0], latitude_deg[0]) == (longitude_deg[-1], latitude_deg[-1]) == (-73, 54)
    on_a_side = np.isin(longitude_deg, (-73, 33)) | np.isin(latitude_deg, (54, 84))
    assert on_a_side.all()


def test_star_sweep_has_the_designs_the_paper_names() -> None:
    sweep = paper_star_sweep(height_step_km=10)
    assert len(sweep.orbit_heights_m) == 71
    # Paper: "the number of planes required ranges from 4 to 8", 168 satellites at 500 km and 52 at 1200 km.
    # Its linearised spacing asks for one satellite per plane too many at 1200 km (docs/baseline.md).
    assert (sweep.num_planes.min(), sweep.num_planes.max()) == (4, 8)
    assert (sweep.num_sats[0], sweep.num_sats[-1]) == (168, 48)
    assert np.all(np.diff(sweep.num_sats) <= 0)


def test_the_paper_sweep_gives_the_savings_the_paper_states() -> None:
    comparisons = delta_vs_star.compare(read_designs(PAPER_SWEEP, "walker_delta"), "linearised")
    savings_pct = [row.saving_pct for row in comparisons]
    # "between 3% more and 19% fewer satellites than the Walker-Star baseline"
    assert (round(min(savings_pct)), round(max(savings_pct))) == (-3, 19)


def test_a_new_sweep_can_replace_the_stored_one(tmp_path: Path) -> None:
    sweep = tmp_path / "sweep.csv"
    sweep.write_text(
        "orbit_height_km,constellation_type,num_planes,sats_per_plane,num_sats,inclination_deg,phasing\n"
        "1030,walker_star_analytical,4,16,64,90,2\n"
        "1030,walker_delta,4,14,56,75.6,2\n",
        encoding="utf-8",
    )
    (row,) = delta_vs_star.compare(read_designs(sweep, "walker_delta"))
    assert (row.star.num_sats, row.delta.num_sats, row.sats_saved) == (60, 56, 4)
    delta_vs_star.make_figure(tmp_path, sweep)
    assert str(sweep) in (tmp_path / "Comparison_Delta_Star.json").read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="no constellation at 500 km"):
        delta_vs_star.make_table(tmp_path, sweep)


def test_designs_come_lowest_first_and_only_of_the_asked_type() -> None:
    deltas = read_designs(PAPER_SWEEP, "walker_delta")
    assert [design.orbit_height_km for design in deltas] == list(range(500, 1201, 10))
    assert design_at(deltas, 1000).num_sats == 56
    with pytest.raises(ValueError, match="no constellation of type"):
        read_designs(PAPER_SWEEP, "walker_square")


def test_smoothing_keeps_a_constant_and_spreads_a_spike() -> None:
    np.testing.assert_allclose(coverage_vs_population.smooth(np.full(30, 7.0), 11), 7.0)
    spike = np.zeros(31)
    spike[15] = 1
    smoothed = coverage_vs_population.smooth(spike, 11)
    assert smoothed.sum() == pytest.approx(1)
    assert smoothed[15 + 2] / smoothed[15] == pytest.approx(np.exp(-0.5 * (2 / 2.2) ** 2))
    assert np.count_nonzero(smoothed) == 11


def test_population_density_peaks_in_the_northern_subtropics() -> None:
    density = coverage_vs_population.population_density()
    assert density.shape == (721,)
    assert density.max() == 1
    assert 23 < -90 + 0.25 * density.argmax() < 28
