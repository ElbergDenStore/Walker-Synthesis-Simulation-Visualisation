"""Atmospheric loss and sky temperature from tables of ITU-R P.618 results.

A table holds one frequency and one exceedance (the percentage of an average year in which the loss is
higher). Tables are HDF5 files, described in docs/reference_data.md; `walkersim atmosphere` makes new ones.

A table that is missing or does not fit is an error. There is no fallback to a fixed loss: whoever wants a
fixed loss configures one.
"""

import logging
from dataclasses import dataclass
from pathlib import Path

import h5py
import numpy as np

from walkersim import _core

logger = logging.getLogger(__name__)

MAX_FREQUENCY_MISMATCH = 0.01
"""Largest relative difference at which `load_table_for_frequency` still accepts a table."""


@dataclass(frozen=True)
class AtmosphereTable:
    """Atmospheric loss over a region, for one frequency and one exceedance.

    The axes rise strictly. `attenuation_dB` and `sky_temperature_K` are `[latitude, longitude, elevation]`.
    """

    latitude_deg: np.ndarray
    longitude_deg: np.ndarray
    elevation_deg: np.ndarray
    attenuation_dB: np.ndarray
    sky_temperature_K: np.ndarray
    frequency_Hz: float
    exceedance_pct: float
    station_height_m: float
    source: str
    """Where the numbers come from: a file it was converted from, or ITU-Rpy, its version and assumptions."""

    def __post_init__(self) -> None:
        axes = (self.latitude_deg, self.longitude_deg, self.elevation_deg)
        if any(len(axis) < 2 or not np.all(np.diff(axis) > 0) for axis in axes):
            raise ValueError("each axis of a P.618 table needs at least two values, in rising order")
        shape = tuple(len(axis) for axis in axes)
        for values in (self.attenuation_dB, self.sky_temperature_K):
            if values.shape != shape or not np.all(np.isfinite(values)):
                raise ValueError(f"a P.618 table needs a finite value at each of its {shape} points")


def load_table(path: Path | str) -> AtmosphereTable:
    """Read one table. The caller answers for its frequency being close enough to the link's."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"there is no P.618 table {path}")
    with h5py.File(path) as file:
        if not _is_lookup_table(file):
            raise ValueError(f"{path} is not a P.618 table over latitude, longitude and elevation")
        attributes = file.attrs
        return AtmosphereTable(
            latitude_deg=file["latitude_deg"][()],
            longitude_deg=file["longitude_deg"][()],
            elevation_deg=file["elevation_deg"][()],
            attenuation_dB=file["attenuation_dB"][()].astype(float),
            sky_temperature_K=file["sky_temperature_K"][()].astype(float),
            frequency_Hz=float(attributes["frequency_Hz"]),
            exceedance_pct=float(attributes["exceedance_pct"]),
            station_height_m=float(attributes["station_height_m"]),
            source=str(attributes["source"] if "source" in attributes else attributes["source_file"]),
        )


def load_table_for_frequency(folder: Path | str, frequency_Hz: float) -> AtmosphereTable:
    """Read the one table in `folder` made for `frequency_Hz`, to within 1 %.

    No table, or more than one, is an error that lists what the folder holds. To use a table of another
    frequency, or to choose between several, name the file with `load_table`.
    """
    frequencies_Hz = _table_frequencies_Hz(Path(folder))
    matches = [
        path
        for path, table_frequency_Hz in frequencies_Hz.items()
        if abs(table_frequency_Hz - frequency_Hz) <= MAX_FREQUENCY_MISMATCH * frequency_Hz
    ]
    if len(matches) == 1:
        return load_table(matches[0])

    available = ", ".join(f"{path.name} ({value / 1e9:g} GHz)" for path, value in frequencies_Hz.items())
    problem = "several P.618 tables" if matches else "no P.618 table"
    raise LookupError(
        f"{problem} for {frequency_Hz / 1e9:g} GHz in {folder}; it holds: {available or 'no tables'}. "
        "Name the table file to use in P618_table_file, or make one with: walkersim atmosphere CONFIG "
        "--output FILE"
    )


def atmospheric_loss(
    table: AtmosphereTable,
    ue_latitude_deg: np.ndarray,
    ue_longitude_deg: np.ndarray,
    elevation_deg: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Return attenuation (dB) and sky temperature (K), both `[ue, time]` like `elevation_deg`.

    Trilinear interpolation. Elevations outside the table get the value at its nearest elevation, and NaN,
    which means no link, that of the lowest one. Users outside the region: see `check_users_in_region`.
    """
    check_users_in_region(table, ue_latitude_deg, ue_longitude_deg)
    return _core.look_up_atmosphere(
        table.latitude_deg,
        table.longitude_deg,
        table.elevation_deg,
        table.attenuation_dB,
        table.sky_temperature_K,
        ue_latitude_deg,
        ue_longitude_deg,
        elevation_deg,
    )


def check_users_in_region(
    table: AtmosphereTable, ue_latitude_deg: np.ndarray, ue_longitude_deg: np.ndarray
) -> None:
    """Warn about users just outside the table's region; raise if any is further out than one grid step.

    Up to one step of the table's grid, a user gets the value at the nearest edge. That is about as accurate
    as the table itself, and it is needed: the tables in `data/p618/` stop up to one step short of the region
    they were made for (at 32.83 instead of 33.5 degrees east). Further out the edge says nothing about the
    user, and the table is the wrong one.
    """
    outside_deg = np.maximum(
        _distance_outside(table.latitude_deg, ue_latitude_deg),
        _distance_outside(table.longitude_deg, ue_longitude_deg),
    )
    grid_step_deg = max(np.diff(table.latitude_deg).max(), np.diff(table.longitude_deg).max())
    if not np.any(outside_deg > 0):
        return

    message = (
        f"{np.count_nonzero(outside_deg > 0)} of {outside_deg.size} users lie outside the P.618 table "
        f"(latitude {table.latitude_deg[0]:g} to {table.latitude_deg[-1]:g}, "
        f"longitude {table.longitude_deg[0]:g} to {table.longitude_deg[-1]:g} degrees), "
        f"by up to {outside_deg.max():.2f} degrees"
    )
    if outside_deg.max() > grid_step_deg:
        raise ValueError(f"{message}. At most one grid step, {grid_step_deg:g} degrees, is allowed.")
    logger.warning("%s. They get the values at its nearest edge.", message)


def _distance_outside(axis_deg: np.ndarray, coordinate_deg: np.ndarray) -> np.ndarray:
    """Return how far each coordinate lies beyond the ends of the axis, 0 if between them."""
    coordinate_deg = np.asarray(coordinate_deg, dtype=float)
    if np.any(np.isnan(coordinate_deg)):
        raise ValueError("a user's latitude or longitude is NaN")
    return np.maximum(0, np.maximum(axis_deg[0] - coordinate_deg, coordinate_deg - axis_deg[-1]))


def _table_frequencies_Hz(folder: Path) -> dict[Path, float]:
    """Return the frequency of every lookup table in the folder; other HDF5 files are passed over."""
    if not folder.is_dir():
        raise FileNotFoundError(f"there is no folder {folder} with P.618 tables")
    frequencies_Hz = {}
    for path in sorted(folder.glob("*.h5")):
        with h5py.File(path) as file:
            if _is_lookup_table(file):
                frequencies_Hz[path] = float(file.attrs["frequency_Hz"])
    return frequencies_Hz


def _is_lookup_table(file: h5py.File) -> bool:
    """Tell a table from a file such as aalborg_study.h5, which covers a single site."""
    return {"latitude_deg", "longitude_deg", "elevation_deg"} <= file.keys()
