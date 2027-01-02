"""Read MATLAB's reference results in tests/reference/data as plain Python objects.

`load_matlab_reference("propagation")` returns the content of propagation.h5. The files are HDF5: a group is a
struct, a group with the attribute `is_list` is a list whose items are named "0", "1", ..., and a dataset is
a value. The attributes of a file say where it came from. MATLAB types became:

- struct: an object with one attribute per field; a struct array: a list of such objects
- cell row or column: a list; cell matrix: a list with one list per row
- character array: `str`
- number or logical: `float`, `int` or `bool`
- row or column vector: a 1-D array
- any other array: unchanged, with MATLAB's axis order

Numbers have the type they had in the MATLAB workspace, which is nearly always double, so a
satellite count is 13.0 and indices are 1-based floats. Arrays are read-only because one loaded file
is shared by all tests. docs/reference_data.md describes every variable.
"""

from functools import cache
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import h5py
import numpy as np

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
REFERENCE_FOLDER = REPOSITORY_ROOT / "tests" / "reference" / "data"


@cache
def load_matlab_reference(name: str) -> SimpleNamespace:
    """Load `<name>.h5` from the reference folder. Raises FileNotFoundError if there is no such file."""
    path = REFERENCE_FOLDER / f"{name}.h5"
    if not path.is_file():
        raise FileNotFoundError(path)
    with h5py.File(path) as file:
        return _read_group(file)


def _read_group(group: h5py.Group) -> SimpleNamespace | list:
    values = {name: _read(item) for name, item in group.items()}
    if group.attrs.get("is_list", False):
        return [values[str(index)] for index in range(len(values))]
    return SimpleNamespace(**values)


def _read(item: h5py.Group | h5py.Dataset) -> Any:
    if isinstance(item, h5py.Group):
        return _read_group(item)
    if h5py.check_string_dtype(item.dtype):
        return item.asstr()[()]
    if item.shape == ():
        return item[()].item()
    # Column-major in memory, as in MATLAB: the order of a sum decides its last bits.
    value = np.asfortranarray(item[()])
    value.setflags(write=False)
    return value
