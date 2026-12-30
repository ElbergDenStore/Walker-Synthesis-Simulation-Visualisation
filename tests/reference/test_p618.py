"""The P.618 lookup and the tables made with ITU-Rpy, against MATLAB.

The lookup is compared with the P.618 case of link_kernels.mat. There MATLAB was told to use the 13.5 GHz
table for a 12 GHz link, and about 10 % of the cells have no link, that is a NaN elevation.
"""

import h5py
import numpy as np
import pytest

from tests.reference.matlab_reference import REPOSITORY_ROOT
from tools.compare_p618_sources import PREVIOUS_EDITIONS, editions
from walkersim.link.p618 import atmospheric_loss, load_table, load_table_for_frequency
from walkersim.link.p618_generation import attenuation_components_dB, generate_table, save_table
from walkersim.reference import atmosphere as twin

CONVERTED_TABLES = REPOSITORY_ROOT / "data" / "p618"


@pytest.fixture(scope="module")
def iturpy_maps():
    """Skip where ITU-Rpy cannot get its maps, which it downloads on first use."""
    itur = pytest.importorskip("itur")
    try:
        attenuation_components_dB(np.array([57.0]), np.array([10.0]), 12e9, 20.0, 1.0)
    except itur.DataUnavailableError as error:
        pytest.skip(f"no digital maps for ITU-Rpy: {error}")


def test_the_lookup_equals_matlab(matlab_reference):
    reference = matlab_reference("link_kernels")
    table = load_table(CONVERTED_TABLES / "arctic_13.5GHz.h5")
    assert np.isnan(reference.el_mat).any()

    attenuation_dB, sky_temperature_K = atmospheric_loss(
        table, reference.lat_vec, reference.lon_vec, reference.el_mat
    )
    np.testing.assert_allclose(attenuation_dB, reference.link_p618.Absorption_At, rtol=0, atol=1e-5)
    np.testing.assert_allclose(sky_temperature_K, reference.link_p618.T_antenna, rtol=0, atol=1e-3)


def test_the_twin_equals_matlab(matlab_reference):
    reference = matlab_reference("link_kernels")
    table = load_table(CONVERTED_TABLES / "arctic_13.5GHz.h5")
    attenuation_dB, _ = twin.look_up_atmosphere(
        table.latitude_deg,
        table.longitude_deg,
        table.elevation_deg,
        table.attenuation_dB,
        table.sky_temperature_K,
        reference.lat_vec,
        reference.lon_vec,
        reference.el_mat,
    )
    np.testing.assert_allclose(attenuation_dB, reference.link_p618.Absorption_At, rtol=0, atol=1e-5)


def test_a_generated_table_equals_r2026b_at_its_grid_points(matlab_reference, iturpy_maps, tmp_path):
    reference = matlab_reference("p618")
    latitude_deg, longitude_deg = reference.sites_lat_lon[0]  # Aalborg
    generated = generate_table(
        (latitude_deg, latitude_deg + 1),
        (longitude_deg, longitude_deg + 1),
        frequency_Hz=12e9,
        elevations_deg=reference.elevations_deg,
    )
    save_table(generated, tmp_path / "aalborg.h5")
    table = load_table_for_frequency(tmp_path, 12e9)
    assert table.source.startswith("ITU-Rpy ") and "ITU-R P.618-14" in table.source

    frequency = list(reference.frequencies_Hz).index(12e9)
    # The two implementations differ by up to 0.0014 dB and 0.03 K over all points of the export.
    np.testing.assert_allclose(table.attenuation_dB[0, 0], reference.At_dB[0, frequency], rtol=0, atol=0.002)
    np.testing.assert_allclose(
        table.sky_temperature_K[0, 0], reference.Tsky_K[0, frequency], rtol=0, atol=0.05
    )


def test_the_older_matlab_study_follows_the_previous_editions(iturpy_maps):
    """This is the main finding of docs/p618_comparison.md."""
    with h5py.File(CONVERTED_TABLES / "aalborg_study.h5") as study, editions(*PREVIOUS_EDITIONS):
        latitude_deg, longitude_deg = np.array([study.attrs["latitude_deg"]]), study.attrs["longitude_deg"]
        for index, frequency_Hz in enumerate(study["frequency_Hz"]):
            total_dB = attenuation_components_dB(
                latitude_deg, np.array([longitude_deg]), frequency_Hz, study["elevation_deg"][0], 1.0
            )[4]
            np.testing.assert_allclose(total_dB, study["attenuation_dB"][0, index], rtol=0, atol=1e-5)
