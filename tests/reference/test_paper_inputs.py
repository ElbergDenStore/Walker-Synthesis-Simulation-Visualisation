"""The stored inputs of the paper's figures equal their MATLAB sources, and so do the simulated curves."""

from functools import partial

import numpy as np
import pytest

from tests.reference import paper_inputs
from tests.reference.matlab_inputs import walker_star_design
from walkersim.plotting.figures.coverage_vs_population import visibility_by_latitude
from walkersim.plotting.figures.designs import read_designs
from walkersim.plotting.figures.global_constellations import HEIGHTS_KM, global_constellations
from walkersim.plotting.figures.stored_sweeps import PAPER_SWEEP
from walkersim.propagation import kepler_propagator


def test_the_paper_sweep_equals_the_file_in_git_history() -> None:
    if not paper_inputs.historic_sweep_is_available():
        pytest.skip(f"no reference: commit {paper_inputs.SWEEP_COMMIT} is not in this (shallow) clone")
    assert paper_inputs.SWEEP_CSV.read_text(encoding="utf-8") == paper_inputs.sweep_csv()


def test_the_paper_sweep_has_the_analytical_stars_of_the_port() -> None:
    stored = read_designs(PAPER_SWEEP, "walker_star_analytical")
    computed = [walker_star_design(star.orbit_height_km * 1000, 54 + 35 / 60, 20) for star in stored]
    assert len(stored) == 71
    assert [(star.num_planes, star.sats_per_plane) for star in stored] == [
        (star.num_planes, star.sats_per_plane) for star in computed
    ]


def test_global_designs_and_population_equal_the_export(matlab_reference) -> None:
    matlab_reference("existing_results")
    assert paper_inputs.GLOBAL_CSV.read_text(encoding="utf-8") == paper_inputs.global_csv()
    assert paper_inputs.POPULATION_CSV.read_text(encoding="utf-8") == paper_inputs.population_csv()


@pytest.mark.parametrize("orbit_height_km", HEIGHTS_KM)
def test_satellites_in_view_agree_with_the_stored_matlab_curves(
    matlab_reference, monkeypatch, orbit_height_km
) -> None:
    """The largest differences are 0.002 satellites for the Deltas and 0.010 for the Star.

    One satellite more or less in one of the 4 x 721 samples behind a value is 0.00035. The Star differs more
    because MATLAB placed its planes for a lowest latitude of -89 degrees, not for the equator.
    The toolbox behind these curves reads the orbits in the axes of the year 2000.
    """
    monkeypatch.setattr(
        "walkersim.plotting.figures.coverage_vs_population.kepler_propagator",
        partial(kepler_propagator, earth_frame="iau_2006"),
    )
    stored = matlab_reference("existing_results").population_results_avg_visible
    star, delta, low_latitude, high_latitude = stored.avg_visible_mat[
        :, :, list(stored.altitudes_km).index(orbit_height_km)
    ].T
    simulated = visibility_by_latitude(global_constellations(orbit_height_km))

    np.testing.assert_array_equal(simulated.latitude_deg, stored.probe_lats)
    np.testing.assert_allclose(simulated.star, star, rtol=0, atol=0.02)
    np.testing.assert_allclose(simulated.delta, delta, rtol=0, atol=0.005)
    np.testing.assert_allclose(simulated.composite, low_latitude + high_latitude, rtol=0, atol=0.005)
