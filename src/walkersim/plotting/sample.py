"""A sample figure that uses every part of the style: lines, legend, grid, colour bar, labels and title."""

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.plotting.style import add_colorbar, apply_style, axis_label, figure_title

EARTH_RADIUS_KM = 6371.0
SPEED_OF_LIGHT_KM_S = 299_792.458

SAMPLE_CONFIG = {"frequency_GHz": 12.0, "orbit_heights_km": [500.0, 800.0, 1200.0]}


def make_style_sample() -> Figure:
    """Plot slant range against elevation at three orbit heights, coloured by free-space path loss."""
    apply_style()
    frequency_GHz = SAMPLE_CONFIG["frequency_GHz"]
    elevation_deg = np.arange(10.0, 91.0, 5.0)

    figure, axes = plt.subplots()
    for orbit_height_km in SAMPLE_CONFIG["orbit_heights_km"]:
        range_km = _slant_range_km(elevation_deg, orbit_height_km)
        axes.plot(elevation_deg, range_km, label=f"{orbit_height_km:.0f} km")
        points = axes.scatter(
            elevation_deg,
            range_km,
            c=_free_space_path_loss_dB(range_km, frequency_GHz),
            vmin=165,
            vmax=185,
            edgecolors="black",
            linewidths=0.6,
            zorder=3,
        )

    axes.set_xlabel(axis_label("elevation angle", "deg"))
    axes.set_ylabel(axis_label("slant range", "km"))
    axes.set_title(figure_title("slant range and path loss", {"frequency": f"{frequency_GHz:.0f} GHz"}))
    axes.legend(title="Orbit Height")
    add_colorbar(points, axes, "free-space path loss", "dB")
    return figure


def _slant_range_km(elevation_deg: np.ndarray, orbit_height_km: float) -> np.ndarray:
    """Return the distance to a satellite: the law of cosines on a spherical Earth."""
    vertical_km = EARTH_RADIUS_KM * np.sin(np.radians(elevation_deg))
    return np.sqrt(vertical_km**2 + orbit_height_km**2 + 2 * EARTH_RADIUS_KM * orbit_height_km) - vertical_km


def _free_space_path_loss_dB(range_km: np.ndarray, frequency_GHz: float) -> np.ndarray:
    """Return 20 log10(4 pi d f / c) (ITU-R P.525)."""
    return 20 * np.log10(4 * np.pi * range_km * frequency_GHz * 1e9 / SPEED_OF_LIGHT_KM_S)
