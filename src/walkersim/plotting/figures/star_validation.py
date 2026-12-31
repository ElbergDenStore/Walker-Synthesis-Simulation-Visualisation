"""The smallest Walker Star from the street-of-coverage formula and from the search (paper Fig. 10).

The search comes from the folder of an altitude sweep over Walker Stars, the formula is computed for the same
heights and region. Where an exact search finds fewer satellites, the formula asks for more than coverage
needs; where a sampled one does, it may also have missed a gap.
"""

import argparse
from dataclasses import asdict
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.angle_text import latitude_text
from walkersim.config import SynthesisConfig, load_config
from walkersim.geometry.plane_spacing import latitude_nearest_equator_deg
from walkersim.plotting.figures.designs import WalkerDesign, read_designs
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.stored_sweeps import (
    STAR_SWEEP_FOLDER,
    check_sweep_folder,
    option_unless_default,
    sweep_origin,
)
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import BLUE, ORANGE, apply_style, axis_label, figure_title
from walkersim.synthesis.analytical import WalkerStarDesign, design_walker_star


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the option of this figure."""
    parser.add_argument(
        "--sweep",
        type=Path,
        default=STAR_SWEEP_FOLDER,
        metavar="DIR",
        help="folder of an altitude sweep over Walker Stars",
    )


def read_star_pairs(sweep: Path) -> list[tuple[WalkerStarDesign, WalkerDesign]]:
    """Return the Star of the formula and that of the search, at each orbit height where one was found."""
    config = load_config(sweep / "config.toml")
    min_latitude_deg = latitude_nearest_equator_deg(config.latitude_range_deg)
    return [
        (
            design_walker_star(design.orbit_height_km * 1000, min_latitude_deg, config.min_elevation_deg),
            design,
        )
        for design in read_designs(sweep / "optimal_constellations.csv", "walker_star_numerical")
    ]


def draw(pairs: list[tuple[WalkerStarDesign, WalkerDesign]], config: SynthesisConfig) -> Figure:
    """Draw both satellite counts. The search is on top, so the formula shows only where they differ."""
    heights_km = [numerical.orbit_height_km for _, numerical in pairs]
    apply_style()
    figure, axes = plt.subplots()
    axes.plot(
        heights_km,
        [star.num_sats for star, _ in pairs],
        "o",
        color=ORANGE,
        markersize=4.5,
        label="Analytical",
    )
    axes.plot(
        heights_km, [star.num_sats for _, star in pairs], "o", color=BLUE, markersize=4.5, label="Numerical"
    )
    axes.set(xlabel=axis_label("orbit height", "km"), ylabel=axis_label("total satellites", None))
    axes.legend(loc="upper right")
    south_deg, north_deg = config.latitude_range_deg
    parameters = {
        "latitude": f"{latitude_text(south_deg)} to {latitude_text(north_deg)}",
        "min. elevation": f"{config.min_elevation_deg:g}°",
    }
    axes.set_title(figure_title("walker star: analytical and numerical", parameters))
    return figure


def describe_difference(pairs: list[tuple[WalkerStarDesign, WalkerDesign]]) -> str:
    """Return a sentence that says how often, and by how much, the two satellite counts differ."""
    saved = np.array([analytical.num_sats - numerical.num_sats for analytical, numerical in pairs])
    fewer = saved[saved > 0]
    by = f" (by {fewer.min()} to {fewer.max()})" if len(fewer) else ""
    return (
        f"The search needs fewer satellites than the formula at {len(fewer)} of {len(saved)} orbit "
        f"heights{by}, and more at {np.count_nonzero(saved < 0)}."
    )


def make(output_dir: Path, sweep: Path = STAR_SWEEP_FOLDER) -> list[Path]:
    """Write `WalkerStarValidation.png`."""
    check_sweep_folder(sweep)
    pairs = read_star_pairs(sweep)
    config = load_config(sweep / "config.toml")
    origin = sweep_origin(sweep)
    path = save_figure(
        draw(pairs, config),
        output_dir / "WalkerStarValidation.png",
        command=figure_command("star-validation", sweep=option_unless_default(sweep, STAR_SWEEP_FOLDER)),
        config={"sweep": asdict(origin), "search": asdict(config)},
        seed=origin.seed,
        notes=f"Numerical: {origin.sentence()}. Analytical: computed now. {describe_difference(pairs)}",
    )
    return [path]
