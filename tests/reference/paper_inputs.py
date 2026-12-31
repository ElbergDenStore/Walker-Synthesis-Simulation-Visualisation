"""Stored MATLAB results that the paper's figures need, turned into small CSV files.

- data/paper_delta_sweep.csv: the altitude sweep behind the paper, from an old commit of this repository
- src/walkersim/plotting/figures/data/global_constellations.csv: the global designs, from the MATLAB export
- src/walkersim/plotting/figures/data/population_by_latitude.csv: people per latitude band, from the same

`uv run python -m tests.reference.paper_inputs` writes them again; test_paper_inputs.py checks that the
committed files are equal to what this module reads.
"""

import io
import subprocess
from types import SimpleNamespace

import numpy as np
from scipy.io import loadmat
from scipy.io.matlab._mio5 import MatFile5Reader

from tests.reference.matlab_reference import REPOSITORY_ROOT, load_matlab_reference

SWEEP_COMMIT = "5ac575c"
SWEEP_FILE = "optimal_constellations.mat"
SWEEP_CSV = REPOSITORY_ROOT / "data/paper_delta_sweep.csv"

PACKAGE_DATA = REPOSITORY_ROOT / "src/walkersim/plotting/figures/data"
GLOBAL_CSV = PACKAGE_DATA / "global_constellations.csv"
POPULATION_CSV = PACKAGE_DATA / "population_by_latitude.csv"

COLUMNS = "orbit_height_km,constellation_type,num_planes,sats_per_plane,num_sats,inclination_deg,phasing"
DESIGN_FIELDS = ("Num_planes", "Sats_per_plane", "Total_sats", "Inclination", "Phasing")

SWEEP_HEADER = f"""\
# The altitude sweep behind the paper's comparison of Walker Delta and Walker Star, run on 2026-05-22.
# Source: {SWEEP_FILE} at commit {SWEEP_COMMIT} of this repository (tables star_sats and best_delta_sats).
# Region 54.5833 to 83.6667 degrees north, minimum elevation 20 degrees.
# walker_star_analytical: street-of-coverage formula; walker_delta: selected by the MATLAB gridsearch.
"""
GLOBAL_HEADER = """\
# Walker Deltas for global coverage, found by MATLAB gridsearches in May 2026 (minimum elevation 20 degrees).
# Source: delta_global.mat, delta_lowlat.mat and delta_highlat.mat of the MATLAB toolkit.
# delta_low_latitude serves 0 to 54.58 degrees, delta_high_latitude 54.58 to 90 degrees.
"""
POPULATION_HEADER = """\
# People living in each band of 0.25 degrees latitude, centred on latitude_deg, over all longitudes.
# Source: WorldPop 2020, 1 km (ppp_2020_1km_Aggregated.tif), summed by the MATLAB toolkit
# (results_avg_visible.mat). The raster covers 72 degrees south to 84 degrees north.
"""


def historic_sweep_is_available() -> bool:
    """Return whether the old commit is in this clone. A shallow clone, as in CI, does not have it."""
    command = ["git", "cat-file", "-e", f"{SWEEP_COMMIT}:{SWEEP_FILE}"]
    return subprocess.run(command, cwd=REPOSITORY_ROOT, capture_output=True).returncode == 0


def sweep_csv() -> str:
    """Return the Star and Delta designs of the paper's sweep, one row per height and type."""
    command = ["git", "show", f"{SWEEP_COMMIT}:{SWEEP_FILE}"]
    content = subprocess.run(command, cwd=REPOSITORY_ROOT, capture_output=True, check=True).stdout
    sweep = loadmat(io.BytesIO(content), squeeze_me=True, struct_as_record=False)
    deltas = _decode_matlab_table(content, sweep["__function_workspace__"])

    delta_rows = {
        height: [deltas[field][index] for field in DESIGN_FIELDS]
        for index, height in enumerate(deltas["Orbit_height_km"])
    }
    star_rows = {
        star.Orbit_height: [getattr(star, field) for field in DESIGN_FIELDS] for star in sweep["star_sats"]
    }
    lines = []
    for height in sorted(sweep["heights_km"].tolist()):
        lines.append(_row(height, "walker_star_analytical", star_rows[height]))
        lines.append(_row(height, "walker_delta", delta_rows[height]))
    return SWEEP_HEADER + "\n".join([COLUMNS, *lines]) + "\n"


def global_csv() -> str:
    """Return the three sets of Deltas behind the paper's table of global constellations."""
    export = load_matlab_reference("existing_results")
    sources = {
        "delta_global": export.population_delta_global.best_delta_sats,
        "delta_low_latitude": export.population_delta_lowlat.best_delta_sats,
        "delta_high_latitude": export.population_delta_highlat.best_delta_sats,
    }
    lines = [
        _row(
            designs.Orbit_height_km[index], name, [getattr(designs, field)[index] for field in DESIGN_FIELDS]
        )
        for name, designs in sources.items()
        for index in np.argsort(designs.Orbit_height_km)
    ]
    return GLOBAL_HEADER + "\n".join([COLUMNS, *lines]) + "\n"


def population_csv() -> str:
    """Return the population per latitude band."""
    stored = stored_visibility()
    lines = [
        f"{_number(latitude)},{_number(people)}"
        for latitude, people in zip(stored.probe_lats, stored.pop_per_probe_lat, strict=True)
    ]
    return POPULATION_HEADER + "\n".join(["latitude_deg,people", *lines]) + "\n"


def stored_visibility() -> SimpleNamespace:
    """Return MATLAB's visibility curves; docs/reference_data.md describes the fields."""
    return load_matlab_reference("existing_results").population_results_avg_visible


def _decode_matlab_table(content: bytes, workspace: np.ndarray) -> dict[str, np.ndarray]:
    """Return the columns of the only MATLAB `table` in a file, which SciPy does not decode by itself.

    MATLAB keeps the content of its objects in a hidden block. Behind the first 8 bytes the block is an
    ordinary variable, so SciPy's reader accepts it with the header of the file in front. It holds a list of
    cells: the third has the values of the columns, the eighth their names.
    """
    header = content[:124] + b"\x00\x01IM"
    reader = MatFile5Reader(
        io.BytesIO(header + workspace.tobytes()[8:]), squeeze_me=True, struct_as_record=False
    )
    reader.initialize_read()
    reader.mat_stream.seek(len(header))
    variable_header, _ = reader.read_var_header()
    cells = reader.read_var_array(variable_header).MCOS.item()[-1]
    return dict(zip(cells[7], cells[2], strict=True))


def _row(height_km: float, constellation_type: str, design: list[float]) -> str:
    return ",".join([_number(height_km), constellation_type, *map(_number, design)])


def _number(value: float) -> str:
    """Write a number that reads back with the same bits; whole numbers lose their ".0"."""
    value = float(value)
    return str(int(value)) if value.is_integer() else repr(value)


def main() -> None:
    """Write the three files."""
    for path, text in (
        (SWEEP_CSV, sweep_csv()),
        (GLOBAL_CSV, global_csv()),
        (POPULATION_CSV, population_csv()),
    ):
        path.write_text(text, encoding="utf-8")
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
