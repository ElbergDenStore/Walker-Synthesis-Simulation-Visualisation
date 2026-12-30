"""Read the MATLAB reference export in port/matlab_reference as plain Python objects.

`load_matlab_reference("propagation")` returns the content of propagation.mat. MATLAB types become:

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

import numpy as np
from scipy.io import loadmat

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
REFERENCE_FOLDER = REPOSITORY_ROOT / "port" / "matlab_reference"


@cache
def load_matlab_reference(name: str) -> SimpleNamespace:
    """Load `<name>.mat` from the export folder. Raises FileNotFoundError if it was not exported."""
    path = REFERENCE_FOLDER / f"{name}.mat"
    if not path.is_file():
        raise FileNotFoundError(path)
    # mat_dtype undoes the compression that stores a double array of small whole numbers as uint8,
    # whose arithmetic would overflow silently.
    content = loadmat(path, mat_dtype=True)
    return SimpleNamespace(
        **{key: _to_python(value) for key, value in content.items() if not key.startswith("__")}
    )


def _to_python(value: np.ndarray) -> Any:
    """Convert one MATLAB value; scipy delivers all of them as arrays of two or more axes."""
    if value.dtype.names is not None:
        return _struct_to_python(value)
    if value.dtype == object:
        return _cell_to_python(value)
    if value.dtype.kind == "U":
        return _text_to_python(value)
    if value.size == 1:
        return value.item()
    if value.ndim == 2 and min(value.shape) <= 1:
        value = value.reshape(-1)
    value.setflags(write=False)
    return value


def _struct_to_python(value: np.ndarray) -> SimpleNamespace | list[SimpleNamespace]:
    elements = [
        SimpleNamespace(**{field: _to_python(element[field]) for field in value.dtype.names})
        for element in value.reshape(-1, order="F")
    ]
    return elements[0] if len(elements) == 1 else elements


def _cell_to_python(value: np.ndarray) -> list:
    if min(value.shape) <= 1:
        return [_to_python(item) for item in value.reshape(-1)]
    return [[_to_python(item) for item in row] for row in value]


def _text_to_python(value: np.ndarray) -> str | list[str]:
    if value.size == 0:
        return ""
    lines = [str(line) for line in value.reshape(-1)]
    return lines[0] if len(lines) == 1 else lines
