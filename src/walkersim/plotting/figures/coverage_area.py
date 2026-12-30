"""Area that one satellite covers, against orbit height: 500 to 1200 km, and up to 50 000 km (report)."""

from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.link.geometry import coverage_area_m2
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.walker_star_analytical import TICK_LABEL_DISTANCE_PT
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import GREEN, ORANGE, PURPLE, apply_style, axis_label, figure_title

MIN_ELEVATION_DEG = 20.0
M2_PER_MILLION_KM2 = 1e12
LEO_HEIGHTS_KM = np.arange(500, 1201)
ALL_HEIGHTS_KM = np.arange(1, 50_001)
EXAMPLE_ORBITS = (("LEO", 1000, ORANGE, "--"), ("MEO", 20_000, GREEN, "-."), ("GEO", 35_786, PURPLE, ":"))


def area_million_km2(orbit_height_km: np.ndarray) -> np.ndarray:
    """Return the area from which the satellite is seen above the minimum elevation, in 10^6 km^2."""
    return coverage_area_m2(np.asarray(orbit_height_km) * 1000, MIN_ELEVATION_DEG) / M2_PER_MILLION_KM2


def draw(heights_km: np.ndarray) -> Figure:
    """Draw the area over these orbit heights."""
    apply_style()
    figure, axes = plt.subplots()
    axes.plot(heights_km, area_million_km2(heights_km))
    axes.set(
        xlim=(heights_km[0], heights_km[-1]),
        ylim=(0, None),
        xlabel=axis_label("orbit height", "km"),
        ylabel=axis_label("coverage area", r"$10^6$ km$^2$"),
    )
    axes.tick_params(pad=TICK_LABEL_DISTANCE_PT)
    parameters = {"min. elevation": f"{MIN_ELEVATION_DEG:g}°"}
    axes.set_title(figure_title("area covered by one satellite", parameters))
    return figure


def make_leo(output_dir: Path) -> list[Path]:
    """Write `coverage_area.png`."""
    return _save(draw(LEO_HEIGHTS_KM), LEO_HEIGHTS_KM, output_dir / "coverage_area.png", "coverage-area")


def make_wide(output_dir: Path) -> list[Path]:
    """Write `coverage_area_wide.png`, with one example height for each class of orbit."""
    figure = draw(ALL_HEIGHTS_KM)
    (axes,) = figure.axes
    axes.set_xlim(0, ALL_HEIGHTS_KM[-1])
    for name, height_km, color, line_style in EXAMPLE_ORBITS:
        axes.axvline(height_km, color=color, linestyle=line_style, label=f"{name} ({height_km} km)")
    axes.legend(loc="lower right")
    return _save(figure, ALL_HEIGHTS_KM, output_dir / "coverage_area_wide.png", "coverage-area-wide")


def _save(figure: Figure, heights_km: np.ndarray, path: Path, name: str) -> list[Path]:
    config = {"orbit_heights_km": [heights_km[0], heights_km[-1]], "min_elevation_deg": MIN_ELEVATION_DEG}
    return [save_figure(figure, path, command=figure_command(name), config=config)]
