"""The list of figures and tables of the paper, and the module that makes each one.

    walkersim figure --list
    walkersim figure orbit-altitude --output figures

To add a figure, write a module in this folder and add one line to `FIGURES`. The module holds a function
`make(output_dir, **options)` that writes the files and returns their paths. If the figure has options of its
own, the module also holds `add_arguments(parser)`, which adds them to the command line. The modules are
imported only when their figure is made, so that listing the figures is quick.

`docs/figures.md` says where each figure comes from in MATLAB.
"""

from collections.abc import Callable
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from types import ModuleType


@dataclass(frozen=True)
class FigureEntry:
    """One figure or table: where it is used, what it shows, and what makes it."""

    used_in: str
    description: str
    maker: str | None = None
    """Module in this folder and function in it, "module.function"; None if it cannot be made yet."""
    waits_for: str | None = None
    """What is missing, for a figure that cannot be made yet."""

    def module(self) -> ModuleType:
        """Import the module that makes this figure."""
        return import_module(f"{__name__}.{self.maker.partition('.')[0]}")

    def make_function(self) -> Callable[..., list[Path]]:
        """Return the function that writes the files into a folder and returns their paths."""
        return getattr(self.module(), self.maker.partition(".")[2])


ONE_GRIDSEARCH = "a gridsearch at 1000 km with a target of 500 constellations"
STAR_SWEEP = "a gridsearch over all altitudes for the Walker Star"
DELTA_SWEEP = "a gridsearch over all altitudes for the Walker Delta that records its stage counts and times"

FIGURES = {
    "orbit-altitude": FigureEntry(
        "Paper Fig. 5", "altitude of a circular orbit above the ellipsoid", "orbit_altitude.make"
    ),
    "region-map": FigureEntry("Paper Fig. 6", "map of the region to cover", "region_map.make"),
    "walker-star-analytical": FigureEntry(
        "Paper Fig. 7", "smallest Walker Star against orbit height", "walker_star_analytical.make"
    ),
    "gridsearch-planes": FigureEntry(
        "Paper Fig. 8a", "planes and satellites per plane of the candidates", waits_for=ONE_GRIDSEARCH
    ),
    "gridsearch-inclination": FigureEntry(
        "Paper Fig. 8b", "inclination and satellite count of the candidates", waits_for=ONE_GRIDSEARCH
    ),
    "gridsearch-phasing": FigureEntry(
        "Paper Fig. 8c", "phasing and planes of the candidates", waits_for=ONE_GRIDSEARCH
    ),
    "delta-vs-star": FigureEntry(
        "Paper Fig. 9", "smallest Walker Delta and Star against orbit height", "delta_vs_star.make_figure"
    ),
    "star-validation": FigureEntry(
        "Paper Fig. 10", "Walker Star from the formula and from the gridsearch", waits_for=STAR_SWEEP
    ),
    "coverage-vs-population": FigureEntry(
        "Paper Fig. 11", "satellites in view and population by latitude", "coverage_vs_population.make"
    ),
    "table-search-space": FigureEntry(
        "Paper Table 1", "search space of the Walker Delta synthesis", "settings_tables.make_search_space"
    ),
    "table-filter-stages": FigureEntry(
        "Paper Table 2", "settings of the three filter stages", "settings_tables.make_filter_stages"
    ),
    "table-filter-performance": FigureEntry(
        "Paper Table 3", "candidates and time per filter stage", waits_for=DELTA_SWEEP
    ),
    "table-walker-comparison": FigureEntry(
        "Paper Table 4", "Walker Star and Delta at four orbit heights", "delta_vs_star.make_table"
    ),
    "table-global-constellations": FigureEntry(
        "Paper Table 5", "constellations for global coverage", "global_constellations.make"
    ),
    "run": FigureEntry("Any run", "maps and statistics of a simulation, from its folder", "run_figures.make"),
}

DRAWN_BY_HAND = "Paper Figs. 1 to 4 and 12 are drawn by hand and have no command."
