"""The smallest Walker Star against orbit height for inclinations from 90 down to 84 degrees (report).

The further an orbit leans from the pole, the further apart the two planes at the seam drift on their way
north, so the closer their nodes must be. Fewer degrees are then left for the seam, and more satellites or
planes are needed.
"""

from pathlib import Path

import matplotlib as mpl
import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.angle_text import full_angle, latitude_text
from walkersim.config import load_preset
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import COLORMAP, TICK_LABEL_DISTANCE_PT, apply_style, axis_label, figure_title
from walkersim.synthesis.analytical import WalkerStarSweep, sweep_walker_star

INCLINATIONS_DEG = (84, 85, 86, 87, 88, 89, 90)
HEIGHT_STEP_KM = 0.5
LIGHTEST_COLOR = 0.92  # the last yellow of the colour map is hard to see on white


def design_sweeps(height_step_km: float = HEIGHT_STEP_KM) -> list[WalkerStarSweep]:
    """Return the smallest Walker Star for the paper's region over orbit height, one sweep per inclination."""
    region = load_preset("regional_delta")
    lowest_km, highest_km = region.orbit_heights_km.first, region.orbit_heights_km.last
    heights_km = np.linspace(lowest_km, highest_km, round((highest_km - lowest_km) / height_step_km) + 1)
    return [
        sweep_walker_star(
            heights_km * 1000, region.latitude_range_deg[0], region.min_elevation_deg, inclination_deg
        )
        for inclination_deg in INCLINATIONS_DEG
    ]


def draw(sweeps: list[WalkerStarSweep]) -> Figure:
    """Draw the satellite counts, one line per inclination."""
    apply_style()
    figure, axes = plt.subplots()
    colors = mpl.colormaps[COLORMAP](np.linspace(0, LIGHTEST_COLOR, len(sweeps)))
    for sweep, color in zip(sweeps, colors, strict=True):
        heights_km = sweep.orbit_heights_m / 1000
        axes.plot(
            heights_km,
            sweep.num_sats,
            color=color,
            linewidth=1.5,
            label=f"{full_angle(sweep.inclination_deg)}°",
        )
    axes.set(
        xlim=(heights_km[0], heights_km[-1]),
        ylim=(40, 200),
        xlabel=axis_label("orbit height", "km"),
        ylabel=axis_label("total satellites", None),
    )
    axes.tick_params(pad=TICK_LABEL_DISTANCE_PT)
    axes.legend(title="Inclination", loc="upper right", ncols=2)
    parameters = {
        "min. latitude": latitude_text(sweeps[0].min_latitude_deg),
        "min. elevation": f"{sweeps[0].min_elevation_deg:g}°",
    }
    axes.set_title(figure_title("smallest inclined walker star by street of coverage", parameters))
    return figure


def make(output_dir: Path) -> list[Path]:
    """Write `inclined_walker_star.png`."""
    sweeps = design_sweeps()
    path = save_figure(
        draw(sweeps),
        output_dir / "inclined_walker_star.png",
        command=figure_command("walker-star-inclined"),
        config={
            "orbit_heights_km": [sweeps[0].orbit_heights_m[0] / 1000, sweeps[0].orbit_heights_m[-1] / 1000],
            "height_step_km": HEIGHT_STEP_KM,
            "inclinations_deg": INCLINATIONS_DEG,
            "min_latitude_deg": sweeps[0].min_latitude_deg,
            "min_elevation_deg": sweeps[0].min_elevation_deg,
            "plane_spacing": sweeps[0].plane_spacing,
        },
    )
    return [path]
