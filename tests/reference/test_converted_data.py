"""The files written by tools/convert_matlab_data.py equal the MATLAB originals to the last bit."""

import csv

import h5py
import numpy as np
import pytest

from tests.reference.matlab_reference import REPOSITORY_ROOT
from tools.convert_matlab_data import convert_all

DATA_FOLDER = REPOSITORY_ROOT / "data"
MATLAB_DATA_FOLDER = REPOSITORY_ROOT / "functions" / "data"
P618_FILES = ("arctic_13.5GHz.h5", "arctic_20.0GHz.h5", "aalborg_study.h5")


def assert_same_bits(actual: np.ndarray, expected: np.ndarray) -> None:
    assert actual.dtype == expected.dtype
    assert actual.shape == expected.shape
    assert actual.tobytes() == expected.tobytes()


@pytest.fixture(params=["p618_lut_1", "p618_lut_2"])
def exported_table(request, matlab_reference):
    """One lookup table as MATLAB exported it, and the name of its original file."""
    export = matlab_reference("existing_results")
    return getattr(export, request.param), getattr(export, f"{request.param}_file")


def converted_table_path(table):
    return DATA_FOLDER / "p618" / f"arctic_{table.frequency_hz / 1e9:.1f}GHz.h5"


def test_p618_table_equals_the_export(exported_table):
    table, source_name = exported_table
    with h5py.File(converted_table_path(table)) as converted:
        assert_same_bits(converted["latitude_deg"][()], table.lat_deg)
        assert_same_bits(converted["longitude_deg"][()], table.lon_deg)
        assert_same_bits(converted["elevation_deg"][()], table.el_deg)
        assert_same_bits(converted["attenuation_dB"][()], table.At_dB)
        assert_same_bits(converted["sky_temperature_K"][()], table.Tsky_K)
        assert converted.attrs["frequency_Hz"] == table.frequency_hz
        assert converted.attrs["exceedance_pct"] == table.total_annual_exceedance_pct
        assert converted.attrs["station_height_m"] == table.station_height_m
        assert converted.attrs["source_file"] == f"functions/data/{source_name}"


def test_p618_table_equals_the_original_file(exported_table):
    """HDF5 lists MATLAB's axes in reverse, so [elevation, longitude, latitude] in the original."""
    table, source_name = exported_table
    original_path = MATLAB_DATA_FOLDER / source_name
    if not original_path.is_file():
        pytest.skip(f"no original: {source_name}")
    with h5py.File(original_path) as original, h5py.File(converted_table_path(table)) as converted:
        for matlab_name, name in (("At_dB", "attenuation_dB"), ("Tsky_K", "sky_temperature_K")):
            reversed_axes = original["LUT"][matlab_name][()]
            assert_same_bits(converted[name][()], np.transpose(reversed_axes, (2, 1, 0)))


def test_aalborg_study_equals_the_export(matlab_reference):
    study = matlab_reference("existing_results").p618_aalborg_study.D
    with h5py.File(DATA_FOLDER / "p618" / "aalborg_study.h5") as converted:
        assert_same_bits(converted["elevation_deg"][()], study.elevation_deg)
        assert_same_bits(converted["frequency_Hz"][()], study.frequencies_hz)
        assert_same_bits(converted["attenuation_dB"][()], study.At_dB)
        assert_same_bits(converted["sky_temperature_K"][()], study.Tsky_K)
        assert converted.attrs["latitude_deg"] == study.latitude_deg
        assert converted.attrs["longitude_deg"] == study.longitude_deg
        assert converted.attrs["exceedance_pct"] == study.total_annual_exceedance_pct
        assert converted.attrs["station_height_m"] == study.station_height_m


def test_optimal_constellations_equal_the_export(matlab_reference):
    exported = matlab_reference("existing_results").optimal_constellations
    with (DATA_FOLDER / "optimal_constellations.csv").open(newline="") as file:
        star, delta = csv.DictReader(file)

    assert (star["constellation_type"], delta["constellation_type"]) == (
        "walker_star_analytical",
        "walker_delta",
    )
    assert float(star["orbit_height_km"]) == exported.star_sats.Orbit_height == exported.heights_km
    assert float(delta["orbit_height_km"]) == exported.best_delta_sats.Orbit_height_km
    for row, design in ((star, exported.star_sats), (delta, exported.best_delta_sats)):
        assert float(row["num_planes"]) == design.Num_planes
        assert float(row["sats_per_plane"]) == design.Sats_per_plane
        assert float(row["num_sats"]) == design.Total_sats
        assert float(row["inclination_deg"]) == design.Inclination
        assert float(row["phasing"]) == design.Phasing


def test_converter_reproduces_the_committed_files(matlab_reference, tmp_path):
    matlab_reference("existing_results")
    if not any(MATLAB_DATA_FOLDER.glob("p618_*.mat")):
        pytest.skip("no original: functions/data/p618_*.mat")
    convert_all(tmp_path)

    csv_name = "optimal_constellations.csv"
    assert (tmp_path / csv_name).read_text() == (DATA_FOLDER / csv_name).read_text()
    for name in P618_FILES:
        with (
            h5py.File(tmp_path / "p618" / name) as new,
            h5py.File(DATA_FOLDER / "p618" / name) as old,
        ):
            assert set(new) == set(old)
            assert dict(new.attrs) == dict(old.attrs)
            for dataset in new:
                assert_same_bits(new[dataset][()], old[dataset][()])
