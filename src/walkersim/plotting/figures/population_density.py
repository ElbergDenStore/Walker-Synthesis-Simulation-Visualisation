"""People per square kilometre in Northern Jutland, from the WorldPop raster (report, PopulationDensity).

The raster (870 MB) is not part of the repository. Its path comes from an environment variable. Only the
cells of the map are read.
"""

import os
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.regional_axes import (
    JUTLAND_LATITUDE_DEG,
    JUTLAND_LONGITUDE_DEG,
    PLATE,
    add_land,
    regional_map,
)
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import add_colorbar, apply_style, figure_title
from walkersim.users.population import PopulationCells, read_population

RASTER_VARIABLE = "WALKERSIM_WORLDPOP_TIF"
RASTER_NAME = "ppp_2020_1km_Aggregated.tif"
COLOR_LIMIT_PERCENTILE = 99


def raster_path() -> Path:
    """Return the path of the WorldPop raster, or end the program with a message that says how to set it."""
    path = os.environ.get(RASTER_VARIABLE)
    if not path:
        raise SystemExit(
            f"population-density needs the WorldPop raster {RASTER_NAME}, which is not in the repository. "
            f"Set the environment variable {RASTER_VARIABLE} to its path."
        )
    if not Path(path).is_file():
        raise SystemExit(f"the environment variable {RASTER_VARIABLE} names {path}, which does not exist")
    return Path(path)


def people_per_km2(cells: PopulationCells) -> np.ndarray:
    """Return the density in each cell, `[row, column]`, and NaN where nobody lives, such as the sea.

    A cell is R dphi high and R cos(phi) dlambda wide; it gets narrower towards the pole.
    """
    radius_km = EARTH_RADIUS_EQUATOR_m / 1000
    height_km = radius_km * np.radians(abs(cells.latitude_deg[0] - cells.latitude_deg[1]))
    width_at_equator_km = radius_km * np.radians(cells.longitude_deg[1] - cells.longitude_deg[0])
    width_km = width_at_equator_km * np.cos(np.radians(cells.latitude_deg))
    density = cells.people / (height_km * width_km[:, None])
    return np.where(cells.people > 0, density, np.nan)


def draw(cells: PopulationCells) -> Figure:
    """Draw the density. Cities above the 99th percentile share the brightest colour."""
    density = people_per_km2(cells)
    highest_color = np.nanpercentile(density, COLOR_LIMIT_PERCENTILE)

    apply_style()
    figure, axes = regional_map(JUTLAND_LATITUDE_DEG, JUTLAND_LONGITUDE_DEG)
    image = axes.pcolormesh(
        cells.longitude_deg,
        cells.latitude_deg,
        density,
        vmin=0,
        vmax=highest_color,
        shading="nearest",
        transform=PLATE,
        rasterized=True,
    )
    add_land(axes, "10m", face_color="none", edge_color="black")
    axes.set_extent((*JUTLAND_LONGITUDE_DEG, *JUTLAND_LATITUDE_DEG), crs=PLATE)
    add_colorbar(image, axes, "population density", "people/km²")
    parameters = {"source": "WorldPop 2020", "highest colour": f"{COLOR_LIMIT_PERCENTILE}th percentile"}
    axes.set_title(figure_title("population density of northern jutland", parameters))
    return figure


def make(output_dir: Path) -> list[Path]:
    """Write `PopulationDensity.png`."""
    raster = raster_path()
    figure = draw(read_population(raster, JUTLAND_LATITUDE_DEG, JUTLAND_LONGITUDE_DEG))
    path = save_figure(
        figure,
        output_dir / "PopulationDensity.png",
        command=figure_command("population-density"),
        config={
            "raster": raster.name,
            "latitude_limits_deg": JUTLAND_LATITUDE_DEG,
            "longitude_limits_deg": JUTLAND_LONGITUDE_DEG,
        },
        notes=f"The colours end at the {COLOR_LIMIT_PERCENTILE}th percentile of the inhabited cells. "
        "White: nobody lives there, or no data. "
        f"{RASTER_VARIABLE} must name the raster to make the figure again.",
    )
    plt.close(figure)
    return [path]
