"""Atmospheric loss by ITU-R P.618: over the region, and at Aalborg over elevation and frequency (report).

The stored tables come from an older MATLAB release and follow the previous ITU editions. `--edition current`
computes the same numbers with ITU-Rpy for the editions in force. docs/p618_comparison.md compares the two.
"""

import argparse
from dataclasses import dataclass
from pathlib import Path

import cartopy.crs as ccrs
import h5py
import numpy as np
from cartopy.io import shapereader
from matplotlib import path as mpath
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.link.p618 import AtmosphereTable, load_table
from walkersim.link.p618_generation import attenuation_components_dB, generate_table
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.region_map import land_file, map_projection, region_outline
from walkersim.plotting.figures.walker_star_analytical import TICK_LABEL_DISTANCE_PT
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import add_colorbar, apply_style, axis_label, figure_title

TABLES = Path(__file__).parents[4] / "data" / "p618"
MAP_TABLE = TABLES / "arctic_20.0GHz.h5"
AALBORG_STUDY = TABLES / "aalborg_study.h5"
MAP_ELEVATION_DEG = 20.0
EDITION_NAMES = {"stored": "P.618-13", "current": "P.618-14"}

# Longitude, latitude and text of the labels beside the grid lines of the map
GRID_LABELS = (
    (-15, 60.3, "60° N"),
    (-15, 75.3, "75° N"),
    (-55, 65, "60° W"),
    (-26, 57, "30° W"),
    (4, 69, "0°"),
)


@dataclass(frozen=True)
class SiteStudy:
    """Loss at one place. `attenuation_dB` is `[elevation, frequency]`."""

    latitude_deg: float
    longitude_deg: float
    exceedance_pct: float
    elevation_deg: np.ndarray
    frequency_Hz: np.ndarray
    attenuation_dB: np.ndarray


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the options of both figures."""
    parser.add_argument(
        "--edition",
        choices=EDITION_NAMES,
        default="stored",
        help="stored: the MATLAB tables, P.618-13; current: computed now with ITU-Rpy, P.618-14",
    )


def regional_table(edition: str) -> AtmosphereTable:
    """Return the 20 GHz table of the region: the stored one, or a new one over the same area."""
    stored = load_table(MAP_TABLE)
    if edition == "stored":
        return stored
    return generate_table(
        (stored.latitude_deg[0], stored.latitude_deg[-1]),
        (stored.longitude_deg[0], stored.longitude_deg[-1]),
        stored.frequency_Hz,
        stored.exceedance_pct,
    )


def loss_at_elevation_dB(table: AtmosphereTable, elevation_deg: float) -> np.ndarray:
    """Return the loss `[latitude, longitude]` at one of the table's elevations."""
    (index,) = np.flatnonzero(table.elevation_deg == elevation_deg)
    return table.attenuation_dB[:, :, index]


def aalborg_study(edition: str) -> SiteStudy:
    """Return the study of Aalborg: the stored one, or the same points computed now."""
    with h5py.File(AALBORG_STUDY) as file:
        stored = SiteStudy(
            latitude_deg=float(file.attrs["latitude_deg"]),
            longitude_deg=float(file.attrs["longitude_deg"]),
            exceedance_pct=float(file.attrs["exceedance_pct"]),
            elevation_deg=file["elevation_deg"][()].astype(float),
            frequency_Hz=file["frequency_Hz"][()].astype(float),
            attenuation_dB=file["attenuation_dB"][()].astype(float),
        )
    if edition == "stored":
        return stored

    latitude_deg = np.full(stored.elevation_deg.shape, stored.latitude_deg)
    longitude_deg = np.full(stored.elevation_deg.shape, stored.longitude_deg)
    totals_dB = []
    for frequency_Hz in stored.frequency_Hz:
        components_dB = attenuation_components_dB(
            latitude_deg, longitude_deg, frequency_Hz, stored.elevation_deg, stored.exceedance_pct
        )
        totals_dB.append(components_dB[-1])
    return SiteStudy(**(vars(stored) | {"attenuation_dB": np.stack(totals_dB, axis=-1)}))


def draw_map(table: AtmosphereTable, edition: str) -> Figure:
    """Draw the loss over the region. The colour scale is that of the stored table for both editions."""
    ranges_deg = [(axis[0], axis[-1]) for axis in (table.latitude_deg, table.longitude_deg)]
    projection = map_projection(*ranges_deg)
    plate = ccrs.PlateCarree()
    longitude_deg, latitude_deg = region_outline(*ranges_deg)
    outline = mpath.Path(projection.transform_points(plate, longitude_deg, latitude_deg)[:, :2])
    stored_dB = loss_at_elevation_dB(load_table(MAP_TABLE), MAP_ELEVATION_DEG)

    apply_style()
    figure, axes = plt.subplots(subplot_kw={"projection": projection})
    axes.set_boundary(outline)
    image = axes.pcolormesh(
        table.longitude_deg,
        table.latitude_deg,
        loss_at_elevation_dB(table, MAP_ELEVATION_DEG),
        vmin=stored_dB.min(),
        vmax=stored_dB.max(),
        shading="nearest",
        transform=plate,
    )
    land = shapereader.Reader(land_file()).geometries()
    axes.add_geometries(land, plate, facecolor="none", edgecolor="black", linewidth=0.6)
    axes.gridlines(
        xlocs=(-60, -30, 0, 30),
        ylocs=(60, 75),
        linestyle=":",
        color="white",
        linewidth=0.8,
    )
    for longitude, latitude, label in GRID_LABELS:
        axes.text(longitude, latitude, label, transform=plate, color="white", fontsize=9, ha="center")
    axes.set_xlim(outline.vertices[:, 0].min(), outline.vertices[:, 0].max())
    axes.set_ylim(outline.vertices[:, 1].min(), outline.vertices[:, 1].max())
    add_colorbar(image, axes, "atmospheric loss", "dB")
    parameters = {
        "frequency": f"{table.frequency_Hz / 1e9:g} GHz",
        "elevation": f"{MAP_ELEVATION_DEG:g}°",
        "exceeded": f"{table.exceedance_pct:g} % of year",
        "model": EDITION_NAMES[edition],
    }
    axes.set_title(figure_title("atmospheric loss over the region", parameters), fontsize=11)
    return figure


def draw_aalborg(study: SiteStudy, edition: str) -> Figure:
    """Draw the loss against elevation, one line per frequency."""
    apply_style()
    figure, axes = plt.subplots()
    line_styles = ("-", "--", "-.")
    for frequency_Hz, loss_dB, line_style in zip(
        study.frequency_Hz, study.attenuation_dB.T, line_styles, strict=True
    ):
        axes.plot(study.elevation_deg, loss_dB, line_style, label=f"{frequency_Hz / 1e9:g} GHz")
    axes.set(
        xlim=(study.elevation_deg[0], study.elevation_deg[-1]),
        ylim=(0, 4),
        xlabel=axis_label("elevation", "deg"),
        ylabel=axis_label("atmospheric loss", "dB"),
    )
    axes.tick_params(pad=TICK_LABEL_DISTANCE_PT)
    axes.legend(loc="upper right")
    parameters = {
        "latitude": f"{study.latitude_deg:.1f}°",
        "longitude": f"{study.longitude_deg:.1f}°",
        "exceeded": f"{study.exceedance_pct:g} % of year",
        "model": EDITION_NAMES[edition],
    }
    axes.set_title(figure_title("atmospheric loss at aalborg", parameters), fontsize=11)
    return figure


def make_map(output_dir: Path, edition: str = "stored") -> list[Path]:
    """Write `Map_P618_el20deg_f20.0GHz.png`, with `_current` in the name for the current edition."""
    table = regional_table(edition)
    config = {
        "frequency_Hz": table.frequency_Hz,
        "elevation_deg": MAP_ELEVATION_DEG,
        "exceedance_pct": table.exceedance_pct,
        "source": table.source,
    }
    figure = draw_map(table, edition)
    return _save(figure, output_dir, "Map_P618_el20deg_f20.0GHz", "rain-map", edition, config)


def make_aalborg(output_dir: Path, edition: str = "stored") -> list[Path]:
    """Write `p618_aalborg_freq_elevation.png`, with `_current` in the name for the current edition."""
    study = aalborg_study(edition)
    config = {
        "latitude_deg": study.latitude_deg,
        "longitude_deg": study.longitude_deg,
        "frequency_Hz": study.frequency_Hz,
        "exceedance_pct": study.exceedance_pct,
        "source": AALBORG_STUDY.name if edition == "stored" else "ITU-Rpy",
    }
    figure = draw_aalborg(study, edition)
    return _save(figure, output_dir, "p618_aalborg_freq_elevation", "rain-aalborg", edition, config)


def _save(
    figure: Figure, output_dir: Path, file_name: str, command: str, edition: str, config: dict
) -> list[Path]:
    is_stored = edition == "stored"
    origin = "Stored result of an older MATLAB release" if is_stored else "Computed now with ITU-Rpy"
    path = save_figure(
        figure,
        output_dir / f"{file_name}{'' if is_stored else '_current'}.png",
        command=figure_command(command, edition=None if is_stored else edition),
        config=config | {"edition": EDITION_NAMES[edition]},
        notes=f"{origin}, ITU-R {EDITION_NAMES[edition]}. docs/p618_comparison.md compares the two editions.",
    )
    return [path]
