"""Electrical power of a satellite payload against the size of its antenna array (report, power_budget).

A simple model: every beam sends just enough power for the target PFD, every element has its own transceiver,
and the processing grows with the number of active beams.
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.constants import ARRAY_ELEMENT_GAIN_dBi, EARTH_RADIUS_MEAN_m
from walkersim.link.beams import hexagonal_beams
from walkersim.link.geometry import (
    earth_central_angle_deg,
    slant_range_to_ground_distance_m,
    spreading_loss_dB_m2,
)
from walkersim.link.tx_gain import steering_loss_dB
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import SERIES_COLORS, apply_style, axis_label, figure_title


@dataclass(frozen=True)
class PayloadModel:
    """The settings of the model. The defaults are the report's."""

    orbit_height_m: float = 1_000_000.0
    min_elevation_deg: float = 20.0
    target_PFD_dBW_m2_MHz: float = -125.0
    bandwidth_Hz: float = 50e6
    beam_utilisation: float = 0.2
    """Share of the beams that is active."""
    amplifier_efficiency: float = 0.1
    transceiver_W_per_element: float = 13 / 16
    """ADRV9040: 13 W for 8 transmitters and 8 receivers."""
    low_noise_amplifier_W_per_element: float = 0.1
    spectral_efficiency_bit_s_Hz: float = 0.5
    protocol_W_per_Gbps: float = 12.0
    beamforming_W_per_GMAC_s: float = 1.25e-3
    """Power for one thousand million multiply-accumulate operations per second."""


@dataclass(frozen=True)
class PayloadPower:
    """The parts of the power, each `[array size]` in W."""

    num_elements: np.ndarray
    amplifiers_W: np.ndarray
    transceivers_W: np.ndarray
    protocol_W: np.ndarray
    beamforming_W: np.ndarray

    def parts_W(self) -> dict[str, np.ndarray]:
        """Return the parts by name, in the order they are stacked."""
        return {
            "RF Power Amplifiers": self.amplifiers_W,
            "Transceivers and LNAs": self.transceivers_W,
            "5G Protocol": self.protocol_W,
            "Digital Beamforming": self.beamforming_W,
        }


GAIN_RANGE_dBi = (34.0, 42.0)
NUM_ARRAY_SIZES = 500
GAIN_TICKS_dBi = (35, 38, 40, 42)


def payload_power(gain_linear: np.ndarray, model: PayloadModel) -> PayloadPower:
    """Return the power for arrays of these gains (linear, not dBi)."""
    num_elements = np.ceil(gain_linear / 10 ** (ARRAY_ELEMENT_GAIN_dBi / 10))
    active_beams = model.beam_utilisation * num_beams(gain_linear, model)

    rf_power_W = mean_beam_power_times_gain_W(model) / gain_linear * active_beams
    throughput_Gbps = model.spectral_efficiency_bit_s_Hz * model.bandwidth_Hz * active_beams / 1e9
    # one operation per element, beam and sample, at two samples per hertz
    GMAC_per_s = 2 * model.bandwidth_Hz / 1e9 * num_elements * active_beams
    element_W = model.transceiver_W_per_element + model.low_noise_amplifier_W_per_element
    return PayloadPower(
        num_elements=num_elements,
        amplifiers_W=rf_power_W / model.amplifier_efficiency,
        transceivers_W=element_W * num_elements,
        protocol_W=model.protocol_W_per_Gbps * throughput_Gbps,
        beamforming_W=model.beamforming_W_per_GMAC_s * GMAC_per_s,
    )


def mean_beam_power_times_gain_W(model: PayloadModel) -> float:
    """Return the RF power of a beam times the array gain, averaged over the area of the footprint.

    A beam at slant range d and nadir angle eta needs P G = PFD 4 pi d^2 / cos(eta)^1.5. The ring at the
    central angle g from the point below the satellite has an area proportional to sin(g).
    """
    edge_rad = np.radians(earth_central_angle_deg(model.orbit_height_m, model.min_elevation_deg))
    central_angle_rad = np.linspace(0, edge_rad, 2000)
    distance_m = slant_range_to_ground_distance_m(
        model.orbit_height_m, EARTH_RADIUS_MEAN_m * central_angle_rad
    )
    nadir_deg = np.degrees(np.arcsin(EARTH_RADIUS_MEAN_m * np.sin(central_angle_rad) / distance_m))

    PFD_dBW_m2 = model.target_PFD_dBW_m2_MHz + 10 * np.log10(model.bandwidth_Hz / 1e6)
    power_times_gain_dBW = PFD_dBW_m2 + spreading_loss_dB_m2(distance_m) + steering_loss_dB(nadir_deg)
    ring_area = np.sin(central_angle_rad)
    return float(np.trapezoid(10 ** (power_times_gain_dBW / 10) * ring_area) / np.trapezoid(ring_area))


def num_beams(gain_linear: np.ndarray, model: PayloadModel) -> np.ndarray:
    """Return how many beams tile the footprint. Only the whole number of elements per side matters."""
    elements_per_side = np.round(np.sqrt(gain_linear / 10 ** (ARRAY_ELEMENT_GAIN_dBi / 10)))
    sides, index = np.unique(elements_per_side, return_inverse=True)
    counts = [
        hexagonal_beams(
            ARRAY_ELEMENT_GAIN_dBi + 20 * np.log10(side),
            model.orbit_height_m,
            model.min_elevation_deg,
            model.target_PFD_dBW_m2_MHz,
            frequency_reuse_factor=1,
        ).num_beams
        for side in sides
    ]
    return np.array(counts)[index]


def draw(power: PayloadPower, model: PayloadModel) -> Figure:
    """Draw the parts of the power on top of each other, with the array gain along the top."""
    apply_style()
    figure, axes = plt.subplots()
    parts_W = power.parts_W()
    axes.stackplot(power.num_elements, parts_W.values(), labels=parts_W, colors=SERIES_COLORS, linewidth=0)
    axes.set(
        xlim=(power.num_elements[0], power.num_elements[-1]),
        ylim=(0, None),
        xlabel=axis_label("array elements", None),
        ylabel=axis_label("total power", "W"),
    )
    axes.legend(loc="upper left", reverse=True)

    gain_axis = axes.secondary_xaxis("top")
    ticks = [10 ** ((gain_dBi - ARRAY_ELEMENT_GAIN_dBi) / 10) for gain_dBi in GAIN_TICKS_dBi]
    gain_axis.set_xticks(ticks, [f"{gain_dBi} dBi" for gain_dBi in GAIN_TICKS_dBi])
    parameters = {
        "orbit height": f"{model.orbit_height_m / 1000:g} km",
        "min. elevation": f"{model.min_elevation_deg:g}°",
        "bandwidth": f"{model.bandwidth_Hz / 1e6:g} MHz",
        "PFD": f"{model.target_PFD_dBW_m2_MHz:g} dBW/m²/MHz",
        "beam utilisation": f"{100 * model.beam_utilisation:g} %",
        "PA efficiency": f"{100 * model.amplifier_efficiency:g} %",
    }
    axes.set_title(figure_title("payload power against array size", parameters), fontsize=11)
    return figure


def make(output_dir: Path) -> list[Path]:
    """Write `power_budget.png`. The beam grids take about 10 s."""
    model = PayloadModel()
    lowest, highest = (10 ** (gain_dBi / 10) for gain_dBi in GAIN_RANGE_dBi)
    power = payload_power(np.linspace(lowest, highest, NUM_ARRAY_SIZES), model)
    path = save_figure(
        draw(power, model),
        output_dir / "power_budget.png",
        command=figure_command("payload-power"),
        config=model,
        notes=f"Gains from {GAIN_RANGE_dBi[0]:g} to {GAIN_RANGE_dBi[1]:g} dBi. "
        "The steps come from the beam grid, whose array has a whole number of elements per side.",
    )
    return [path]
