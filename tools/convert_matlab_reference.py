"""Convert MATLAB's reference results into the HDF5 files that the tests read. REMOVED AT CUT-OVER.

Reads the .mat files of port/matlab_reference and, from the history of this repository, the altitude sweep
behind the paper. Writes one file each to tests/reference/data. tests/reference/matlab_reference.py describes
the layout and reads it; tests/reference/test_matlab_originals.py checks that no bit changed. Like that test,
this tool goes when the .mat files go (port/CUTOVER.md).

Run from the repository root:

    uv run python -m tools.convert_matlab_reference
"""

import io
import subprocess
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import h5py
import numpy as np
from scipy.io import loadmat
from scipy.io.matlab._mio5 import MatFile5Reader

from tests.reference.matlab_reference import REFERENCE_FOLDER, REPOSITORY_ROOT

EXPORT_FOLDER = REPOSITORY_ROOT / "port" / "matlab_reference"
# The commit that holds the exported files, the script as it ran and the MATLAB code that it called.
EXPORT_COMMIT = "6195ee470a4bc2911f192456ebebc3248ba2d2e9"

HISTORIC_SWEEP = "historic_sweep"
HISTORIC_SWEEP_COMMIT = "5ac575c2b3a33b2df25029c4eab37cf831bb5ef5"
HISTORIC_SWEEP_FILE = "optimal_constellations.mat"

# Below this size the description of a compressed array is larger than what compression saves.
SMALLEST_COMPRESSED_BYTES = 200


def main() -> None:
    REFERENCE_FOLDER.mkdir(exist_ok=True)
    matlab_version = read_mat_file(EXPORT_FOLDER / "environment.mat").matlab_version
    for path in sorted(EXPORT_FOLDER.glob("*.mat")):
        origin = {
            "source_file": path.relative_to(REPOSITORY_ROOT).as_posix(),
            "source_commit": EXPORT_COMMIT,
            "written_by": f"export_{path.stem} in port/export_matlab_reference.m",
            "matlab_version": matlab_version,
            "written_local_time": creation_time(path.read_bytes()),
        }
        write_reference(path.stem, read_mat_file(path), origin)

    content = historic_sweep_bytes()
    origin = {
        "source_file": HISTORIC_SWEEP_FILE,
        "source_commit": HISTORIC_SWEEP_COMMIT,
        "written_by": "the author's altitude sweep, before the export script existed",
        "matlab_version": "not recorded",
        "written_local_time": creation_time(content),
    }
    write_reference(HISTORIC_SWEEP, read_historic_sweep(content), origin)


def write_reference(name: str, content: SimpleNamespace, origin: dict[str, str]) -> None:
    """Write one file: the content as groups and datasets, its origin as attributes of the file."""
    path = REFERENCE_FOLDER / f"{name}.h5"
    # HDF5 1.10 stores small arrays in a third of the space of the oldest format, which h5py uses by default.
    with h5py.File(path, "w", libver=("v110", "v110"), track_order=True) as file:
        file.attrs.update(origin)
        write_fields(file, vars(content))
    print(f"Wrote {path}, {path.stat().st_size / 1e3:.0f} kB")


def write_fields(group: h5py.Group, fields: dict[str, Any]) -> None:
    for name, value in fields.items():
        if isinstance(value, SimpleNamespace):
            write_fields(group.create_group(name, track_order=True), vars(value))
        elif isinstance(value, list):
            items = group.create_group(name, track_order=True)
            items.attrs["is_list"] = True
            write_fields(items, {str(index): item for index, item in enumerate(value)})
        elif isinstance(value, np.ndarray) and value.nbytes > SMALLEST_COMPRESSED_BYTES:
            # One chunk, because an array is always read whole. Shuffling the bytes saves a quarter of it.
            group.create_dataset(
                name, data=value, chunks=value.shape, shuffle=True, compression="gzip", compression_opts=9
            )
        else:
            group[name] = value


def read_mat_file(path: Path) -> SimpleNamespace:
    """Return the content of a .mat file as the Python objects that `load_matlab_reference` describes."""
    # mat_dtype undoes the compression that stores a double array of small whole numbers as uint8.
    return variables_to_python(loadmat(path, mat_dtype=True))


def variables_to_python(variables: dict[str, Any]) -> SimpleNamespace:
    return SimpleNamespace(
        **{name: to_python(value) for name, value in variables.items() if not name.startswith("__")}
    )


def creation_time(content: bytes) -> str:
    """Return the time in the header of a .mat file, which MATLAB takes from the clock of the machine."""
    text = content[:116].decode().split("Created on: ")[1].strip()
    return str(datetime.strptime(text, "%a %b %d %H:%M:%S %Y"))


def to_python(value: np.ndarray) -> Any:
    """Convert one MATLAB value; scipy delivers all of them as arrays of two or more axes."""
    if value.dtype.names is not None:
        return struct_to_python(value)
    if value.dtype == object:
        return cell_to_python(value)
    if value.dtype.kind == "U":
        return text_to_python(value)
    if value.size == 1:
        return value.item()
    if value.ndim == 2 and min(value.shape) <= 1:
        value = value.reshape(-1)
    value.setflags(write=False)
    return value


def struct_to_python(value: np.ndarray) -> SimpleNamespace | list[SimpleNamespace]:
    elements = [
        SimpleNamespace(**{field: to_python(element[field]) for field in value.dtype.names})
        for element in value.reshape(-1, order="F")
    ]
    return elements[0] if len(elements) == 1 else elements


def cell_to_python(value: np.ndarray) -> list:
    if min(value.shape) <= 1:
        return [to_python(item) for item in value.reshape(-1)]
    return [[to_python(item) for item in row] for row in value]


def text_to_python(value: np.ndarray) -> str | list[str]:
    if value.size == 0:
        return ""
    lines = [str(line) for line in value.reshape(-1)]
    return lines[0] if len(lines) == 1 else lines


def historic_sweep_is_available() -> bool:
    """Return whether the old commit is in this clone. A shallow clone, as in CI, does not have it."""
    command = ["git", "cat-file", "-e", f"{HISTORIC_SWEEP_COMMIT}:{HISTORIC_SWEEP_FILE}"]
    return subprocess.run(command, cwd=REPOSITORY_ROOT, capture_output=True).returncode == 0


def historic_sweep_bytes() -> bytes:
    command = ["git", "show", f"{HISTORIC_SWEEP_COMMIT}:{HISTORIC_SWEEP_FILE}"]
    return subprocess.run(command, cwd=REPOSITORY_ROOT, capture_output=True, check=True).stdout


def read_historic_sweep(content: bytes) -> SimpleNamespace:
    """Return the sweep with its one MATLAB table, `best_delta_sats`, as a struct of columns."""
    variables = loadmat(io.BytesIO(content), mat_dtype=True)
    del variables["best_delta_sats"]  # SciPy delivers a table as an undecoded object
    sweep = variables_to_python(variables)
    sweep.best_delta_sats = decode_matlab_table(content, variables["__function_workspace__"])
    return sweep


def decode_matlab_table(content: bytes, workspace: np.ndarray) -> SimpleNamespace:
    """Return the columns of the only MATLAB `table` in a file, which SciPy does not decode by itself.

    MATLAB keeps the content of its objects in a hidden block. Behind the first 8 bytes the block is an
    ordinary variable, so SciPy's reader accepts it with the header of the file in front. It holds a list of
    cells: the third has the values of the columns, the eighth their names.
    """
    header = content[:124] + b"\x00\x01IM"
    reader = MatFile5Reader(io.BytesIO(header + workspace.tobytes()[8:]), mat_dtype=True)
    reader.initialize_read()
    reader.mat_stream.seek(len(header))
    variable_header, _ = reader.read_var_header()
    objects = reader.read_var_array(variable_header)["MCOS"].item()
    cells = objects["_ObjectMetadata"].item().reshape(-1)
    columns, names = to_python(cells[2]), to_python(cells[7])
    return SimpleNamespace(**dict(zip(names, columns, strict=True)))


if __name__ == "__main__":
    main()
