"""Convert the MATLAB data files the engine keeps into HDF5 and CSV. REMOVED AT CUT-OVER.

Writes below the output folder (default: data/):

- p618/arctic_13.5GHz.h5, p618/arctic_20.0GHz.h5: the regional P.618 lookup tables
- p618/aalborg_study.h5: attenuation in Aalborg over elevation and frequency
- optimal_constellations.csv: the best Walker Star and Walker Delta per altitude

The numbers are copied without rounding. HDF5 files written by MATLAB list the axes in reverse, so
the P.618 arrays are transposed back to the order MATLAB code uses. That order is also the one the
lookup interpolates in: [latitude, longitude, elevation].

Two things cannot be read from the original files outside MATLAB and come from the reference export
instead: the table object in optimal_constellations.mat and the generation time of the P.618 tables.

Run from the repository root:

    uv run python -m tools.convert_matlab_data

The files it wrote stay; tests/reference/test_converted_data.py keeps comparing them with the reference data.
"""

import argparse
import csv
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import h5py
import numpy as np

from tests.reference.matlab_reference import REPOSITORY_ROOT, load_matlab_reference

MATLAB_DATA_FOLDER = REPOSITORY_ROOT / "functions" / "data"
AALBORG_FILE = "p618_aalborg_freq_elevation.mat"
CONSTELLATION_COLUMNS = (
    "orbit_height_km",
    "constellation_type",
    "num_planes",
    "sats_per_plane",
    "num_sats",
    "inclination_deg",
    "phasing",
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=REPOSITORY_ROOT / "data")
    convert_all(parser.parse_args().output)


def convert_all(output_folder: Path) -> None:
    """Write every converted file below `output_folder`, replacing what is there."""
    (output_folder / "p618").mkdir(parents=True, exist_ok=True)

    export = load_matlab_reference("existing_results")
    convert_p618_lookup(export.p618_lut_1_file, export.p618_lut_1, output_folder / "p618")
    convert_p618_lookup(export.p618_lut_2_file, export.p618_lut_2, output_folder / "p618")
    convert_aalborg_study(export.p618_aalborg_study.D, output_folder / "p618")
    write_optimal_constellations(export.optimal_constellations, output_folder)


def convert_p618_lookup(source_name: str, exported: SimpleNamespace, folder: Path) -> None:
    """Convert one regional table of attenuation and sky temperature."""
    with h5py.File(MATLAB_DATA_FOLDER / source_name) as source:
        table = source["LUT"]
        frequency_Hz = read_scalar(table["frequency_hz"])
        path = folder / f"arctic_{frequency_Hz / 1e9:.1f}GHz.h5"
        with h5py.File(path, "w") as target:
            target["latitude_deg"] = read_vector(table["lat_deg"])
            target["longitude_deg"] = read_vector(table["lon_deg"])
            target["elevation_deg"] = read_vector(table["el_deg"])
            write_p618_arrays(table, target, "latitude_deg, longitude_deg, elevation_deg")
            write_p618_attributes(table, target, source_name, exported.generated_utc)
            target.attrs["frequency_Hz"] = frequency_Hz
    print(f"Wrote {path}")


def convert_aalborg_study(exported: SimpleNamespace, folder: Path) -> None:
    """Convert the single-site study, whose arrays run over elevation and frequency."""
    path = folder / "aalborg_study.h5"
    with h5py.File(MATLAB_DATA_FOLDER / AALBORG_FILE) as source, h5py.File(path, "w") as target:
        study = source["D"]
        target["elevation_deg"] = read_vector(study["elevation_deg"])
        target["frequency_Hz"] = read_vector(study["frequencies_hz"])
        write_p618_arrays(study, target, "elevation_deg, frequency_Hz")
        write_p618_attributes(study, target, AALBORG_FILE, exported.generated_utc)
        target.attrs["location"] = exported.location_name
        target.attrs["latitude_deg"] = read_scalar(study["latitude_deg"])
        target.attrs["longitude_deg"] = read_scalar(study["longitude_deg"])
    print(f"Wrote {path}")


def write_p618_arrays(source: h5py.Group, target: h5py.File, axes: str) -> None:
    """Copy attenuation and sky temperature in MATLAB's axis order and name the axes."""
    for matlab_name, name in (("At_dB", "attenuation_dB"), ("Tsky_K", "sky_temperature_K")):
        target[name] = source[matlab_name][()].T
        target[name].attrs["axes"] = axes


def write_p618_attributes(
    source: h5py.Group, target: h5py.File, source_name: str, generated_posix_s: float
) -> None:
    """Record the conditions of the P.618 evaluation and where the numbers come from."""
    generated = datetime.fromtimestamp(generated_posix_s, UTC)
    target.attrs["exceedance_pct"] = read_scalar(source["total_annual_exceedance_pct"])
    target.attrs["station_height_m"] = read_scalar(source["station_height_m"])
    target.attrs["source_file"] = f"functions/data/{source_name}"
    target.attrs["generated_utc"] = generated.isoformat(timespec="seconds")


def write_optimal_constellations(exported: SimpleNamespace, folder: Path) -> None:
    """Write one row per altitude and constellation type."""
    rows = []
    heights_km = np.atleast_1d(exported.heights_km)
    stars = exported.star_sats if isinstance(exported.star_sats, list) else [exported.star_sats]
    for index, height_km in enumerate(heights_km):
        star = constellation_at(stars[index], 0)
        delta = constellation_at(exported.best_delta_sats, index)
        rows.append([format_number(height_km), "walker_star_analytical", *star])
        rows.append([format_number(height_km), "walker_delta", *delta])

    path = folder / "optimal_constellations.csv"
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(CONSTELLATION_COLUMNS)
        writer.writerows(rows)
    print(f"Wrote {path}")


def constellation_at(designs: SimpleNamespace, index: int) -> list[str]:
    """Return the design columns of one row, in the order of CONSTELLATION_COLUMNS."""
    fields = ("Num_planes", "Sats_per_plane", "Total_sats", "Inclination", "Phasing")
    return [format_number(np.atleast_1d(getattr(designs, field))[index]) for field in fields]


def format_number(value: float) -> str:
    """Write a number that reads back with the same bits; whole numbers lose their ".0"."""
    value = float(value)
    return str(int(value)) if value.is_integer() else repr(value)


def read_scalar(dataset: h5py.Dataset) -> float:
    return float(dataset[()].item())


def read_vector(dataset: h5py.Dataset) -> np.ndarray:
    return dataset[()].reshape(-1)


if __name__ == "__main__":
    main()
