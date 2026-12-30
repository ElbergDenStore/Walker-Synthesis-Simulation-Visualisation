"""The smallest Walker Star against orbit height for inclinations from 90 down to 84 degrees (report).

What is drawn is the number of satellites the design equations give. They subtract the drift of the tracks
from the seam; the simulator, like MATLAB, places the planes with a seam that ignores it.
"""

from pathlib import Path

import matplotlib as mpl
import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.config import load_preset
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.walker_star_analytical import TICK_LABEL_DISTANCE_PT
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import COLORMAP, apply_style, axis_label, figure_title
from walkersim.synthesis.analytical import WalkerStarSweep, design_walker_star, sweep_walker_star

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
        axes.plot(heights_km, sweep.total_sats, color=color, linewidth=1.5, label=f"{sweep.inclination_deg}°")
    axes.set(
        xlim=(heights_km[0], heights_km[-1]),
        ylim=(40, 200),
        xlabel=axis_label("orbit height", "km"),
        ylabel=axis_label("total satellites", None),
    )
    axes.tick_params(pad=TICK_LABEL_DISTANCE_PT)
    axes.legend(title="Inclination", loc="upper right", ncols=2)
    parameters = {
        "min. latitude": f"{sweeps[0].min_latitude_deg:.1f}°",
        "min. elevation": f"{sweeps[0].min_elevation_deg:g}°",
    }
    axes.set_title(figure_title("smallest inclined walker star by street of coverage", parameters))
    return figure


def seam_note(
    sweep: WalkerStarSweep, orbit_height_m: float = 1_000_000.0, inclination_deg: float = 87.0
) -> str:
    """Say what is drawn, and how the placed seam differs from the designed one in one example."""
    design = design_walker_star(
        orbit_height_m, sweep.min_latitude_deg, sweep.min_elevation_deg, inclination_deg
    )
    return (
        "Drawn: the satellite counts of the design equations, which subtract the drift of the tracks from "
        "the seam. The simulator places the planes with a seam that ignores the drift. "
        f"At {orbit_height_m / 1000:g} km and {inclination_deg:g} degrees the design allows a seam of "
        f"{design.max_counter_rotating_spacing_deg:.1f} degrees and the simulator places "
        f"{design.counter_rotating_spacing_deg:.1f} degrees, so simulating an inclined design can show gaps "
        "at the seam."
    )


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
        notes=seam_note(sweeps[0]),
    )
    return [path]
