"""Distributions over all users and times of a simulation run, and the panel that sums the run up.

Port of the histograms and of `generate_global_stats` in plot_simulation.m.
"""

from collections.abc import Sequence

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.link.geometry import nadir_angle_deg
from walkersim.plotting.figures.run_maps import throughput_unit
from walkersim.plotting.figures.run_titles import (
    bandwidth_text,
    constellation_name,
    geometry_parameters,
    link_parameters,
    region_parameters,
    rx_antenna_text,
)
from walkersim.plotting.style import (
    BLUE,
    ORANGE,
    PURPLE,
    SERIES_COLORS,
    apply_style,
    axis_label,
    figure_title,
)
from walkersim.results import SavedRun

THROUGHPUT_BINS = 100
MAX_CDF_POINTS = 2000
LINE_STYLES = ("-", "--", "-.", ":")
PANEL_FONT_SIZE_PT = 8.0
PANEL_ROW_HEIGHT = 0.105  # as a share of the text area


def serving_elevation_deg(run: SavedRun) -> np.ndarray:
    """Return the elevation of the serving satellite for every user and time that has one, `[link]`."""
    elevation_deg = run.result.service.elevation_deg
    return elevation_deg[~np.isnan(elevation_deg)]


def steering_angle_deg(run: SavedRun) -> np.ndarray:
    """Return the angle at the satellite between straight down and the user, for every link, `[link]`.

    It is the angle by which an array that faces the Earth's centre must steer its beam. As in MATLAB, the
    Earth is a sphere with the equatorial radius, from which the orbit height is counted.
    """
    return nadir_angle_deg(
        run.config.constellation.orbit_height_m, serving_elevation_deg(run), EARTH_RADIUS_EQUATOR_m
    )


def cumulative_distribution(values: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return values in rising order and the share of all `values` that are at most as large.

    NaN is left out. Of many values only `MAX_CDF_POINTS` are returned, evenly spread over the shares; each
    point is still exact.
    """
    ordered = np.sort(values[~np.isnan(values)], axis=None)
    ranks = np.unique(np.linspace(1, len(ordered), MAX_CDF_POINTS).round().astype(int))
    return ordered[ranks - 1], ranks / len(ordered)


def draw_elevation(run: SavedRun) -> Figure:
    """Draw the distribution of the elevation at which users see their serving satellite."""
    return _draw_angle_distribution(run, serving_elevation_deg(run), "elevation angle")


def draw_steering_angle(run: SavedRun) -> Figure:
    """Draw the distribution of the angle by which the satellites steer their beams."""
    return _draw_angle_distribution(run, steering_angle_deg(run), "nadir steering angle")


def draw_throughput_cdf(runs: dict[str, SavedRun]) -> Figure:
    """Draw the throughput CDF of one or several runs. A user without a satellite counts with 0."""
    unit_size, unit = throughput_unit(next(iter(runs.values())))
    throughputs = {
        name: run.result.link.throughput.throughput_bit_s / unit_size for name, run in runs.items()
    }
    return _draw_cdfs(runs, throughputs, "throughput", unit)


def draw_sinr_cdf(runs: dict[str, SavedRun]) -> Figure:
    """Draw the SINR CDF of one or several runs, over the users and times that have a satellite."""
    return _draw_cdfs(
        runs, {name: run.result.link.budget.SINR_dB for name, run in runs.items()}, "SINR", "dB"
    )


def draw_panel(run: SavedRun) -> Figure:
    """Draw the throughput distribution twice, as density and as CDF, above the settings and results."""
    unit_size, unit = throughput_unit(run)
    throughput = run.result.link.throughput.throughput_bit_s.ravel() / unit_size

    apply_style()
    figure = plt.figure()
    grid = figure.add_gridspec(2, 2, height_ratios=(1.25, 1))
    density_axes, cdf_axes = figure.add_subplot(grid[0, 0]), figure.add_subplot(grid[0, 1])
    density_axes.hist(throughput, bins=THROUGHPUT_BINS, density=True, color=ORANGE)
    density_axes.set_ylabel(axis_label("density", f"1/{unit}"), fontsize=10)
    cdf_axes.plot(*cumulative_distribution(throughput), color=PURPLE)
    cdf_axes.set_ylabel(axis_label("cumulative probability", None), fontsize=10)
    cdf_axes.set_ylim(0, 1)
    for axes in (density_axes, cdf_axes):
        axes.set_xlabel(axis_label("throughput", unit), fontsize=10)
        axes.set_xlim(left=0)
        axes.tick_params(labelsize=9)

    text_axes = figure.add_subplot(grid[1, :])
    text_axes.set_axis_off()
    _write_column(text_axes, 0.0, 0.17, "Constellation", _constellation_rows(run))
    _write_column(text_axes, 0.31, 0.19, "Downlink", _link_rows(run))
    _write_column(text_axes, 0.69, 0.18, "Results", _result_rows(run, unit_size, unit))
    parameters = geometry_parameters(run.config) | region_parameters(run.config) | link_parameters(run)
    title = figure_title(f"run statistics: {constellation_name(run.config)}", parameters)
    figure.suptitle(title, fontsize=10, weight="bold")
    return figure


def _draw_angle_distribution(run: SavedRun, angle_deg: np.ndarray, quantity: str) -> Figure:
    """Draw a histogram whose bars have a total area of 1, so that runs of any length can be compared."""
    apply_style()
    figure, axes = plt.subplots()
    edges_deg = np.arange(np.floor(angle_deg.min()), np.floor(angle_deg.max()) + 2)  # bars of 1 degree
    axes.hist(angle_deg, bins=edges_deg, density=True, color=BLUE, edgecolor="white", linewidth=0.4)
    axes.set(xlabel=axis_label(quantity, "deg"), ylabel=axis_label("probability density", "1/deg"))
    parameters = geometry_parameters(run.config) | region_parameters(run.config)
    axes.set_title(figure_title(f"{quantity}: {constellation_name(run.config)}", parameters))
    return figure


def _draw_cdfs(runs: dict[str, SavedRun], values: dict[str, np.ndarray], quantity: str, unit: str) -> Figure:
    """Draw one CDF per run. The title names what the runs share, the legend what differs between them."""
    shared, labels = shared_and_different(runs)
    subject = f"{quantity} CDF"
    if "constellation" in shared:
        subject += f": {shared.pop('constellation')}"

    apply_style()
    figure, axes = plt.subplots()
    for number, name in enumerate(runs):
        axes.plot(
            *cumulative_distribution(values[name]),
            color=SERIES_COLORS[number % len(SERIES_COLORS)],
            linestyle=LINE_STYLES[number // len(SERIES_COLORS) % len(LINE_STYLES)],
            label=labels[name],
        )
    axes.set(xlabel=axis_label(quantity, unit), ylabel=axis_label("cumulative probability", None))
    axes.set_ylim(0, 1)
    if len(runs) > 1:
        axes.legend()
    axes.set_title(figure_title(subject, shared))
    return figure


def shared_and_different(runs: dict[str, SavedRun]) -> tuple[dict[str, str], dict[str, str]]:
    """Return the parameters that all runs share, and a label per run with the others."""
    parameters = {
        name: {"constellation": constellation_name(run.config)}
        | geometry_parameters(run.config)
        | region_parameters(run.config)
        | link_parameters(run)
        for name, run in runs.items()
    }
    first = next(iter(parameters.values()))
    shared = {
        key: value
        for key, value in first.items()
        if all(others.get(key) == value for others in parameters.values())
    }
    labels = {}
    for name, own in parameters.items():
        different = [
            value if key == "constellation" else f"{key.capitalize()}: {value}"
            for key, value in own.items()
            if key not in shared
        ]
        labels[name] = "\n".join([name, *different])
    return shared, labels


def _constellation_rows(run: SavedRun) -> list[tuple[str, str]]:
    config = run.config
    constellation = config.constellation
    rows = [
        ("Type", f"Walker {constellation.kind.title()}"),
        ("Satellites", f"{constellation.num_sats}"),
        ("Planes × Sats", f"{constellation.num_planes} × {constellation.sats_per_plane}"),
        ("Inclination", f"{constellation.inclination_deg:.4g}°"),
        ("Orbit Height", f"{constellation.orbit_height_m / 1e3:g} km"),
        ("Min. Elevation", f"{config.min_elevation_deg:g}°"),
    ]
    if constellation.kind == "delta":
        rows.insert(4, ("Phasing", f"{constellation.phasing:g}"))
    return rows


def _link_rows(run: SavedRun) -> list[tuple[str, str]]:
    """Return the link settings. The power and EIRP are those of the strongest beam."""
    link = run.config.link
    setup = run.result.link.setup
    rows = [
        ("Frequency", f"{link.frequency_Hz / 1e9:g} GHz"),
        ("Bandwidth", bandwidth_text(link.bandwidth_Hz)),
        ("Band per Beam", bandwidth_text(link.beam_bandwidth_Hz)),
        ("Tx Gain", f"{setup.tx_gain_dBi:.1f} dBi"),
        ("Max. Tx Power", f"{setup.max_tx_power_dBm:.1f} dBm"),
        ("Max. EIRP", f"{setup.max_EIRP_dBm:.1f} dBm"),
        ("Rx Antenna", rx_antenna_text(link)),
        ("Noise Figure", f"{link.noise_figure_dB:g} dB"),
        ("Utilisation", f"{100 * link.resource_utilisation:g} %"),
    ]
    if link.beams.layout == "hexagonal":  # OneWeb beams have a PFD of their own
        rows.insert(4, ("Target PFD", f"{link.target_PFD_dBW_m2_MHz:g} dBW/m²/MHz"))
    return rows


def _result_rows(run: SavedRun, unit_size: float, unit: str) -> list[tuple[str, str]]:
    summary = run.result.summary
    rows = [
        ("Mean Throughput", f"{summary['mean_throughput_bit_s'] / unit_size:.2f} {unit}"),
        ("10th Percentile", f"{summary['percentile_10_throughput_bit_s'] / unit_size:.2f} {unit}"),
        ("Worst Coverage", f"{summary['worst_coverage_pct']:.2f} %"),
        ("Mean Coverage", f"{summary['mean_coverage_pct']:.2f} %"),
    ]
    for statistic in ("mean", "min", "max"):
        snr_dB, sinr_dB = summary[f"{statistic}_SNR_dB"], summary[f"{statistic}_SINR_dB"]
        rows.append((f"{statistic.title()} SNR, SINR", f"{snr_dB:.2f}, {sinr_dB:.2f} dB"))
    return rows


def _write_column(
    axes: Axes, left: float, width: float, heading: str, rows: Sequence[tuple[str, str]]
) -> None:
    """Write a heading and, below it, names with their values `width` further right (shares of the axes)."""
    style = {"transform": axes.transAxes, "va": "baseline", "fontsize": PANEL_FONT_SIZE_PT}
    axes.text(left, 0.95, heading, weight="bold", **style)
    for number, (name, value) in enumerate(rows, start=1):
        height = 0.95 - number * PANEL_ROW_HEIGHT
        axes.text(left, height, name, **style)
        axes.text(left + width, height, value, **style)
