"""The smallest Walker Star against orbit height, by the street-of-coverage formula (paper Fig. 7)."""

from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.angle_text import full_angle, latitude_text
from walkersim.config import load_preset
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import (
    BLUE,
    ORANGE,
    TICK_LABEL_DISTANCE_PT,
    apply_style,
    axis_label,
    figure_title,
)
from walkersim.synthesis.analytical import WalkerStarSweep, sweep_walker_star

HEIGHT_STEP_KM = 0.1


def paper_star_sweep(height_step_km: float = HEIGHT_STEP_KM) -> WalkerStarSweep:
    """Return the smallest Walker Star for the paper's region at every orbit height."""
    region = load_preset("regional_delta")
    lowest_km, highest_km = region.orbit_heights_km.first, region.orbit_heights_km.last
    num_steps = round((highest_km - lowest_km) / height_step_km)
    heights_km = np.linspace(lowest_km, highest_km, num_steps + 1)
    return sweep_walker_star(heights_km * 1000, region.latitude_range_deg[0], region.min_elevation_deg)


def draw(sweep: WalkerStarSweep) -> Figure:
    """Draw planes and satellites per plane on the left axis, their product on the right one."""
    heights_km = sweep.orbit_heights_m / 1000

    apply_style()
    figure, axes = plt.subplots()
    total_axes = axes.twinx()
    lines = [
        *axes.plot(heights_km, sweep.num_planes, color=ORANGE, linewidth=1.5, label="Planes"),
        *axes.plot(heights_km, sweep.sats_per_plane, color=BLUE, linewidth=1.5, label="Satellites per Plane"),
        *total_axes.plot(heights_km, sweep.num_sats, color="black", label="Total Satellites"),
    ]
    axes.set(
        xlim=(heights_km[0], heights_km[-1]),
        ylim=(0, 1.2 * np.nanmax(sweep.sats_per_plane)),
        xlabel=axis_label("orbit height", "km"),
        ylabel=axis_label("planes, satellites per plane", None),
    )
    total_axes.set(ylim=(0, 1.5 * np.nanmax(sweep.num_sats)), ylabel=axis_label("total satellites", None))
    total_axes.grid(False)
    axes.tick_params(pad=TICK_LABEL_DISTANCE_PT)
    total_axes.legend(handles=lines, loc="upper right")

    parameters = {
        "min. latitude": latitude_text(sweep.min_latitude_deg),
        "min. elevation": f"{sweep.min_elevation_deg:g}°",
        "inclination": f"{full_angle(sweep.inclination_deg)}°",
    }
    axes.set_title(figure_title("smallest walker star by street of coverage", parameters))
    return figure


def make(output_dir: Path) -> list[Path]:
    """Write `Optimal-Walker-Star.png`."""
    sweep = paper_star_sweep()
    path = save_figure(
        draw(sweep),
        output_dir / "Optimal-Walker-Star.png",
        command=figure_command("walker-star-analytical"),
        config={
            "orbit_heights_km": [sweep.orbit_heights_m[0] / 1000, sweep.orbit_heights_m[-1] / 1000],
            "height_step_km": HEIGHT_STEP_KM,
            "min_latitude_deg": sweep.min_latitude_deg,
            "min_elevation_deg": sweep.min_elevation_deg,
            "inclination_deg": sweep.inclination_deg,
            "plane_spacing": sweep.plane_spacing,
        },
    )
    return [path]
