"""The files converted from MATLAB's own files hold the same bits. REMOVED AT CUT-OVER, with the originals.

- tests/reference/data against port/matlab_reference and the paper's sweep in the history of this repository
  (tools/convert_matlab_reference.py)
- data/p618 and data/optimal_constellations.csv against functions/data (tools/convert_matlab_data.py)
"""

from types import SimpleNamespace
from typing import Any

import h5py
import numpy as np
import pytest

from tests.reference.matlab_reference import REFERENCE_FOLDER, REPOSITORY_ROOT, load_matlab_reference
from tests.reference.test_converted_data import assert_same_bits, converted_table_path
from tools import convert_matlab_reference as converter
from tools.convert_matlab_data import MATLAB_DATA_FOLDER, convert_all

EXPORTED_NAMES = (
    "analytical_star",
    "beam_grids",
    "environment",
    "existing_results",
    "gridsearch_ladder",
    "link_kernels",
    "link_scalars",
    "p618",
    "population",
    "propagation",
    "simulator_geometry",
    "simulator_link",
    "ue_grids",
)
P618_FILES = ("arctic_13.5GHz.h5", "arctic_20.0GHz.h5", "aalborg_study.h5")


def assert_identical(actual: Any, expected: Any, path: str) -> None:
    """Compare types, names and their order, shapes, memory order and every bit, NaN included."""
    assert type(actual) is type(expected), path
    if isinstance(expected, SimpleNamespace):
        assert list(vars(actual)) == list(vars(expected)), path
        for name, value in vars(expected).items():
            assert_identical(getattr(actual, name), value, f"{path}.{name}")
    elif isinstance(expected, list):
        assert len(actual) == len(expected), path
        for index, value in enumerate(expected):
            assert_identical(actual[index], value, f"{path}[{index}]")
    elif isinstance(expected, np.ndarray):
        assert_same_bits(actual, expected)
        assert actual.flags.f_contiguous and expected.flags.f_contiguous, path
        assert not actual.flags.writeable, path
    elif isinstance(expected, float):
        assert np.float64(actual).tobytes() == np.float64(expected).tobytes(), path
    else:
        assert actual == expected, path


def test_every_original_has_its_converted_file():
    originals = {path.stem for path in converter.EXPORT_FOLDER.glob("*.mat")}
    converted = {path.stem for path in REFERENCE_FOLDER.glob("*.h5")}
    assert originals == set(EXPORTED_NAMES)
    assert converted == originals | {converter.HISTORIC_SWEEP}


@pytest.mark.parametrize("name", EXPORTED_NAMES)
def test_a_converted_file_equals_the_export(name):
    original = converter.read_mat_file(converter.EXPORT_FOLDER / f"{name}.mat")
    assert_identical(load_matlab_reference(name), original, name)


def test_the_converted_sweep_equals_the_file_in_git_history():
    if not converter.historic_sweep_is_available():
        pytest.skip(f"no original: commit {converter.HISTORIC_SWEEP_COMMIT} is not in this (shallow) clone")
    original = converter.read_historic_sweep(converter.historic_sweep_bytes())
    assert_identical(load_matlab_reference(converter.HISTORIC_SWEEP), original, converter.HISTORIC_SWEEP)


@pytest.mark.parametrize("variable", ["p618_lut_1", "p618_lut_2"])
def test_a_p618_table_equals_the_original_file(variable):
    """HDF5 lists MATLAB's axes in reverse, so [elevation, longitude, latitude] in the original."""
    export = load_matlab_reference("existing_results")
    original_path = MATLAB_DATA_FOLDER / getattr(export, f"{variable}_file")
    converted_path = converted_table_path(getattr(export, variable))
    with h5py.File(original_path) as original, h5py.File(converted_path) as converted:
        for matlab_name, name in (("At_dB", "attenuation_dB"), ("Tsky_K", "sky_temperature_K")):
            reversed_axes = original["LUT"][matlab_name][()]
            assert_same_bits(converted[name][()], np.transpose(reversed_axes, (2, 1, 0)))


def test_the_data_converter_reproduces_the_committed_files(tmp_path):
    convert_all(tmp_path)

    csv_name = "optimal_constellations.csv"
    assert (tmp_path / csv_name).read_text() == (REPOSITORY_ROOT / "data" / csv_name).read_text()
    for name in P618_FILES:
        with (
            h5py.File(tmp_path / "p618" / name) as new,
            h5py.File(REPOSITORY_ROOT / "data" / "p618" / name) as old,
        ):
            assert set(new) == set(old)
            assert dict(new.attrs) == dict(old.attrs)
            for dataset in new:
                assert_same_bits(new[dataset][()], old[dataset][()])
