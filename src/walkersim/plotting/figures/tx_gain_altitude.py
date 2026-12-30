"""Transmit gain that keeps a beam the same size on the ground, against orbit height (report)."""

from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.constants import ARRAY_ELEMENT_GAIN_dBi, REFERENCE_TX_FREQUENCY_Hz
from walkersim.link.tx_gain import height_adjusted_tx_gain_dBi
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.walker_star_analytical import TICK_LABEL_DISTANCE_PT
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import apply_style, axis_label, figure_title

HEIGHTS_KM = np.arange(500, 1201)
STRAIGHT_UP_DEG = 90.0
ELEMENT_TICKS = (500, 1000, 2000, 3000, 4000)


def required_gain_dBi(orbit_height_km: np.ndarray) -> np.ndarray:
    """Return the gain whose beam straight below is as large as with 42 dBi at 1200 km, at 20 GHz."""
    return height_adjusted_tx_gain_dBi(orbit_height_km * 1000, STRAIGHT_UP_DEG, REFERENCE_TX_FREQUENCY_Hz)


def gain_to_elements(gain_dBi: np.ndarray) -> np.ndarray:
    """Return how many elements an array needs for this gain, not rounded: G = element gain + 10 log10 N."""
    return 10 ** ((np.asarray(gain_dBi) - ARRAY_ELEMENT_GAIN_dBi) / 10)


def elements_to_gain(num_elements: np.ndarray) -> np.ndarray:
    """Return the gain of an array, the inverse of `gain_to_elements`."""
    return ARRAY_ELEMENT_GAIN_dBi + 10 * np.log10(np.maximum(num_elements, 1e-9))


def draw() -> Figure:
    """Draw the gain on the left axis; the right axis reads the same curve as a number of elements."""
    apply_style()
    figure, axes = plt.subplots()
    axes.plot(HEIGHTS_KM, required_gain_dBi(HEIGHTS_KM))
    axes.set(
        xlim=(HEIGHTS_KM[0], HEIGHTS_KM[-1]),
        ylim=(34, 42),
        xlabel=axis_label("orbit height", "km"),
        ylabel=axis_label("transmit gain", "dBi"),
    )
    axes.tick_params(pad=TICK_LABEL_DISTANCE_PT)
    elements_axis = axes.secondary_yaxis("right", functions=(gain_to_elements, elements_to_gain))
    elements_axis.set_ylabel(axis_label("array elements", None))
    elements_axis.set_yticks(ELEMENT_TICKS, [str(tick) for tick in ELEMENT_TICKS])
    elements_axis.minorticks_off()
    parameters = {
        "frequency": f"{REFERENCE_TX_FREQUENCY_Hz / 1e9:g} GHz",
        "element gain": f"{ARRAY_ELEMENT_GAIN_dBi:g} dBi",
    }
    axes.set_title(figure_title("transmit gain for a constant beam size below the satellite", parameters))
    return figure


def make(output_dir: Path) -> list[Path]:
    """Write `gain_altitude.png`."""
    path = save_figure(
        draw(),
        output_dir / "gain_altitude.png",
        command=figure_command("tx-gain-altitude"),
        config={
            "orbit_heights_km": [HEIGHTS_KM[0], HEIGHTS_KM[-1]],
            "elevation_deg": STRAIGHT_UP_DEG,
            "frequency_Hz": REFERENCE_TX_FREQUENCY_Hz,
            "element_gain_dBi": ARRAY_ELEMENT_GAIN_dBi,
        },
    )
    return [path]
