"""Make tables of atmospheric loss with ITU-Rpy, an open implementation of ITU-R P.618.

    walkersim atmosphere default_walker_star --output rain_12GHz.h5

makes the table that a simulation needs: for its frequency, its latitudes and the longitudes of its users.
From Python, for example for the Arctic at 12 GHz:

    table = generate_table((54.58, 83.67), (-73.17, 33.5), frequency_Hz=12e9)
    save_table(table, "data/p618/arctic_12.0GHz_iturpy.h5")

ITU-Rpy downloads the ITU's digital maps the first time it needs them. It is an optional dependency
(`walkersim[p618]`), so it is imported where it is used.
"""

import argparse
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import h5py
import numpy as np

from walkersim.config import SimulationConfig, load_config_or_preset, preset_names
from walkersim.link.p618 import AtmosphereTable

# The receiving antenna. Its size and efficiency affect only scintillation,
# its polarisation only rain. Tilt 0 is horizontal polarisation; 45 would stand for circular.
ANTENNA_DIAMETER_m = 1.0
ANTENNA_EFFICIENCY = 0.5
POLARISATION_TILT_deg = 0.0

MEAN_RADIATING_TEMPERATURE_K = 275.0
COSMIC_BACKGROUND_K = 2.7


def generate_table(
    latitude_range_deg: Sequence[float],
    longitude_range_deg: Sequence[float],
    frequency_Hz: float,
    exceedance_pct: float = 1.0,
    grid_step_deg: float = 1.0,
    elevations_deg: Sequence[float] = tuple(range(10, 91, 10)),
) -> AtmosphereTable:
    """Evaluate P.618 on a grid over the region, for stations at sea level.

    The grid always reaches the upper ends of the ranges: the last step is shorter if the region is not a
    whole number of steps wide.
    """
    from itur import __version__ as iturpy_version
    from itur.models import itu618

    latitude_deg = _grid(latitude_range_deg, grid_step_deg)
    longitude_deg = _grid(longitude_range_deg, grid_step_deg)
    all_latitudes_deg, all_longitudes_deg = np.meshgrid(latitude_deg, longitude_deg, indexing="ij")

    attenuation_dB, sky_temperature_K = [], []
    for elevation_deg in elevations_deg:
        gas_dB, cloud_dB, rain_dB, _, total_dB = attenuation_components_dB(
            all_latitudes_deg, all_longitudes_deg, frequency_Hz, elevation_deg, exceedance_pct
        )
        attenuation_dB.append(total_dB)
        sky_temperature_K.append(sky_noise_temperature_K(gas_dB + cloud_dB + rain_dB))

    return AtmosphereTable(
        latitude_deg=latitude_deg,
        longitude_deg=longitude_deg,
        elevation_deg=np.array(elevations_deg, dtype=float),
        attenuation_dB=np.stack(attenuation_dB, axis=-1),
        sky_temperature_K=np.stack(sky_temperature_K, axis=-1),
        frequency_Hz=frequency_Hz,
        exceedance_pct=exceedance_pct,
        station_height_m=0.0,
        source=(
            f"ITU-Rpy {iturpy_version}, ITU-R P.618-{itu618.get_version()}, "
            f"{ANTENNA_DIAMETER_m:g} m antenna, polarisation tilt {POLARISATION_TILT_deg:g} degrees"
        ),
    )


def attenuation_components_dB(
    latitude_deg: np.ndarray,
    longitude_deg: np.ndarray,
    frequency_Hz: float,
    elevation_deg: float,
    exceedance_pct: float,
) -> np.ndarray:
    """Return the losses `[component, ...]`: gases, clouds, rain, scintillation, and their total.

    The total is gases + sqrt((rain + clouds)^2 + scintillation^2) (ITU-R P.618-14, section 2.5). There, gases
    and clouds are those exceeded in 5 % of the year whenever a smaller percentage is asked for.
    """
    import itur

    components = itur.atmospheric_attenuation_slant_path(
        latitude_deg,
        longitude_deg,
        frequency_Hz / 1e9,
        elevation_deg,
        exceedance_pct,
        ANTENNA_DIAMETER_m,
        hs=0,
        eta=ANTENNA_EFFICIENCY,
        tau=POLARISATION_TILT_deg,
        return_contributions=True,
    )
    # ITU-Rpy returns quantities with a unit, and changes the shape of a single point.
    shape = np.shape(latitude_deg)
    gas_dB, cloud_dB, rain_dB, scintillation_dB, _ = [part.value.reshape(shape) for part in components]
    # Added up here because ITU-Rpy 0.5.1 returns a total of 0 dB for an array of one point.
    total_dB = gas_dB + np.hypot(rain_dB + cloud_dB, scintillation_dB)
    return np.stack([gas_dB, cloud_dB, rain_dB, scintillation_dB, total_dB])


def sky_noise_temperature_K(attenuation_dB: np.ndarray) -> np.ndarray:
    """Return the noise temperature of a sky with this loss, scintillation left out (ITU-R P.618, section 3).

    The atmosphere radiates at 275 K what it absorbs, and lets the rest of the cosmic background through.
    """
    transmitted = 10 ** (-np.asarray(attenuation_dB) / 10)
    return MEAN_RADIATING_TEMPERATURE_K * (1 - transmitted) + COSMIC_BACKGROUND_K * transmitted


def save_table(table: AtmosphereTable, path: Path | str) -> None:
    """Write a table in the layout that `load_table` reads. An existing file is not replaced."""
    with h5py.File(path, "x") as file:
        for name in ("latitude_deg", "longitude_deg", "elevation_deg", "attenuation_dB", "sky_temperature_K"):
            file[name] = getattr(table, name)
        for name in ("attenuation_dB", "sky_temperature_K"):
            file[name].attrs["axes"] = "latitude_deg, longitude_deg, elevation_deg"
        file.attrs["frequency_Hz"] = table.frequency_Hz
        file.attrs["exceedance_pct"] = table.exceedance_pct
        file.attrs["station_height_m"] = table.station_height_m
        file.attrs["source"] = table.source
        file.attrs["generated_utc"] = datetime.now(UTC).isoformat(timespec="seconds")


def _grid(range_deg: Sequence[float], step_deg: float) -> np.ndarray:
    """Return points from the lower end of the range in whole steps, and the upper end itself."""
    lower_deg, upper_deg = min(range_deg), max(range_deg)
    points_deg = np.arange(lower_deg, upper_deg, step_deg)
    # Rounding can put the last whole step a hair below the upper end.
    if upper_deg - points_deg[-1] < 1e-9 * step_deg:
        points_deg = points_deg[:-1]
    return np.append(points_deg, upper_deg)


def main(arguments: Sequence[str] | None = None) -> int:
    """Run `walkersim atmosphere` with the arguments after that word."""
    options = _parser().parse_args(arguments)
    try:
        config = load_config_or_preset(options.config, SimulationConfig)
        if config.link is None:
            raise ValueError(f"{options.config} has no [link], so it has no frequency")
        if options.output.exists():
            raise FileExistsError(f"{options.output} exists already, and tables are not replaced")
        table = generate_table(
            config.latitude_range_deg,
            config.users.longitude_range_deg,
            config.link.frequency_Hz,
            options.exceedance_pct,
            options.grid_step_deg,
        )
        save_table(table, options.output)
    except ModuleNotFoundError as error:
        print(
            f"walkersim atmosphere: {error}. ITU-Rpy comes with the extra p618: uv sync --extra p618",
            file=sys.stderr,
        )
        return 1
    except (ValueError, OSError) as error:
        print(f"walkersim atmosphere: {error}", file=sys.stderr)
        return 1
    print(
        f"Wrote {options.output}, for {table.frequency_Hz / 1e9:g} GHz: a loss of "
        f"{table.attenuation_dB.min():.2f} to {table.attenuation_dB.max():.2f} dB, exceeded "
        f"{table.exceedance_pct:g} % of the time.\n"
        "To use it, write in the [link] of the configuration:\n"
        f'use_P618 = true\nP618_table_file = "{options.output}"'
    )
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="walkersim atmosphere",
        description="Make the table of rain, cloud and gas losses (ITU-R P.618) that a simulation "
        "needs with use_P618 = true. Downloads the ITU's maps when first used.",
    )
    presets = ", ".join(preset_names(SimulationConfig))
    parser.add_argument("config", help=f"a .toml file with a [link], or a preset: {presets}")
    parser.add_argument("--output", type=Path, required=True, metavar="FILE", help="the .h5 file to write")
    parser.add_argument(
        "--exceedance-pct",
        type=float,
        default=1.0,
        metavar="P",
        help="share of the time in which the loss is larger (default: %(default)g)",
    )
    parser.add_argument("--grid-step-deg", type=float, default=1.0, metavar="D", help="default: %(default)g")
    return parser
