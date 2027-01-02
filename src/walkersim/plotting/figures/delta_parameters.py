"""The parameters of the smallest Walker Delta at each orbit height (report, the four `Delta_*` figures).

At most orbit heights several designs of the smallest size pass. A sweep of this program shows the one that
`walkersim.synthesis.passing_designs.representative_design` picks.
"""

from dataclasses import asdict
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

from walkersim.angle_text import latitude_text
from walkersim.config import load_preset
from walkersim.plotting.figures.designs import WalkerDesign
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.stored_sweeps import (
    DELTA_SWEEP,
    add_arguments,
    option_unless_default,
    read_deltas,
    sweep_origin,
)
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import add_colorbar, apply_style, axis_label, figure_title

__all__ = ["add_arguments", "make_architecture", "make_inclination", "make_phasing", "make_planes"]


def phasing_angle_deg(design: WalkerDesign) -> float:
    """Return the phasing F as an angle, 360 F / P, so that designs with different planes can be compared.

    The satellites of one plane are ahead of those in the plane before by F / P of the spacing between two
    satellites. At 0 degrees neighbouring planes are in phase; at 180 they are half a spacing apart.
    """
    return 360 * design.phasing / design.num_planes


def draw(
    designs: list[WalkerDesign], x: list[float], y: list[float], x_label: str, y_label: str, subject: str
) -> Figure:
    """Draw one point per orbit height, coloured by it. Of equal designs, the highest orbit is on top."""
    region = load_preset("regional_delta")
    south_deg, north_deg = region.latitude_range_deg

    apply_style()
    figure, axes = plt.subplots()
    heights_km = [design.orbit_height_km for design in designs]
    points = axes.scatter(x, y, c=heights_km, s=45, edgecolors="black", linewidths=0.5, zorder=2)
    axes.set(xlabel=x_label, ylabel=y_label)
    for axis in (axes.xaxis, axes.yaxis):
        axis.set_major_locator(MaxNLocator(integer=True))
    add_colorbar(points, axes, "orbit height", "km")
    parameters = {
        "latitude": f"{latitude_text(south_deg)} to {latitude_text(north_deg)}",
        "min. elevation": f"{region.min_elevation_deg:g}°",
    }
    axes.set_title(figure_title(subject, parameters))
    return figure


def make_inclination(output_dir: Path, sweep: Path = DELTA_SWEEP) -> list[Path]:
    """Write `Delta_Inclination_vs_Altitude.png`."""
    designs = read_deltas(sweep)
    figure = draw(
        designs,
        [design.inclination_deg for design in designs],
        [design.orbit_height_km for design in designs],
        axis_label("inclination", "deg"),
        axis_label("orbit height", "km"),
        "inclination of the smallest walker deltas",
    )
    return _save(figure, output_dir / "Delta_Inclination_vs_Altitude.png", "delta-inclination", sweep)


def make_planes(output_dir: Path, sweep: Path = DELTA_SWEEP) -> list[Path]:
    """Write `Delta_Planes_vs_Altitude.png`."""
    designs = read_deltas(sweep)
    figure = draw(
        designs,
        [design.num_planes for design in designs],
        [design.orbit_height_km for design in designs],
        axis_label("planes", None),
        axis_label("orbit height", "km"),
        "planes of the smallest walker deltas",
    )
    figure.axes[0].set_xlim(0, None)
    return _save(figure, output_dir / "Delta_Planes_vs_Altitude.png", "delta-planes", sweep)


def make_architecture(output_dir: Path, sweep: Path = DELTA_SWEEP) -> list[Path]:
    """Write `Delta_Architecture_Map.png`."""
    designs = read_deltas(sweep)
    figure = draw(
        designs,
        [design.num_planes for design in designs],
        [design.sats_per_plane for design in designs],
        axis_label("planes", None),
        axis_label("satellites per plane", None),
        "planes and satellites per plane of the smallest walker deltas",
    )
    figure.axes[0].set(xlim=(0, None), ylim=(0, None))
    return _save(figure, output_dir / "Delta_Architecture_Map.png", "delta-architecture", sweep)


def make_phasing(output_dir: Path, sweep: Path = DELTA_SWEEP) -> list[Path]:
    """Write `Delta_Phasing_vs_Altitude.png`."""
    designs = read_deltas(sweep)
    figure = draw(
        designs,
        [phasing_angle_deg(design) for design in designs],
        [design.num_planes for design in designs],
        axis_label(r"phasing $360°\,F/P$", "deg"),
        axis_label("planes", None),
        "phasing of the smallest walker deltas",
    )
    figure.axes[0].set(xlim=(0, 360), xticks=np.arange(0, 361, 60), ylim=(0, None))
    return _save(figure, output_dir / "Delta_Phasing_vs_Altitude.png", "delta-phasing", sweep)


def _save(figure: Figure, path: Path, name: str, sweep: Path) -> list[Path]:
    region = load_preset("regional_delta")
    origin = sweep_origin(sweep)
    return [
        save_figure(
            figure,
            path,
            command=figure_command(name, sweep=option_unless_default(sweep, DELTA_SWEEP)),
            config={
                "sweep": asdict(origin),
                "latitude_range_deg": region.latitude_range_deg,
                "min_elevation_deg": region.min_elevation_deg,
            },
            seed=origin.seed,
            notes=f"Walker Deltas: {origin.sentence()}. One point per orbit height; where several heights "
            "have the same parameters, the highest one is visible.",
        )
    ]
