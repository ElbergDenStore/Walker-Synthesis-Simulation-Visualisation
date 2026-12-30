"""The list of figures and tables of the paper and the report, and the module that makes each one.

    walkersim figure --list
    walkersim figure orbit-altitude --output figures

To add a figure, write a module in this folder and add one line to `FIGURES`. The module holds a function
`make(output_dir, **options)` that writes the files and returns their paths. If the figure has options of its
own, the module also holds `add_arguments(parser)`, which adds them to the command line. The modules are
imported only when their figure is made, so that listing the figures is quick.

Figures of the report are named by their label in its LaTeX source; their numbers change with the text.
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
COVERAGE_RUN = "a coverage simulation of 48 h and its map (figures of a run)"
POPULATION_RUN = "a simulation with users drawn from the WorldPop raster"
LINK_RUN = "a simulation with link budget"
UNKNOWN_GAP = "the constellation of the original screenshot, which is not recorded"

FIGURES = {
    "orbit-altitude": FigureEntry(
        "Paper Fig. 5", "altitude of a circular orbit above the ellipsoid", "orbit_altitude.make"
    ),
    "region-map": FigureEntry(
        "Paper Fig. 6, Report fig:roi", "map of the region to cover", "region_map.make"
    ),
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
        "Paper Table 4, Report tab:walker_comparison",
        "Walker Star and Delta at four orbit heights",
        "delta_vs_star.make_table",
    ),
    "table-global-constellations": FigureEntry(
        "Paper Table 5", "constellations for global coverage", "global_constellations.make"
    ),
    "delta-inclination": FigureEntry(
        "Report fig:delta_across_altitude_inclination",
        "inclination of the smallest Walker Deltas",
        "delta_parameters.make_inclination",
    ),
    "delta-architecture": FigureEntry(
        "Report fig:delta_across_altitude_architectures",
        "planes and satellites per plane of the smallest Walker Deltas",
        "delta_parameters.make_architecture",
    ),
    "delta-planes": FigureEntry(
        "Report fig:delta_across_altitudes_planes",
        "planes of the smallest Walker Deltas against orbit height",
        "delta_parameters.make_planes",
    ),
    "delta-phasing": FigureEntry(
        "Report fig:delta_across_altitudes_phasing",
        "phasing and planes of the smallest Walker Deltas",
        "delta_parameters.make_phasing",
    ),
    "constellation-delta-1000": FigureEntry(
        "Report fig:delta_1000",
        "3D view of the Walker Delta at 1000 km",
        "constellation_views.make_delta_1000",
    ),
    "constellation-star-1000": FigureEntry(
        "Report fig:star_1000", "3D view of the Walker Star at 1000 km", "constellation_views.make_star_1000"
    ),
    "constellation-delta-700": FigureEntry(
        "Report fig:delta_700", "3D view of the Walker Delta at 700 km", "constellation_views.make_delta_700"
    ),
    "constellation-star-700": FigureEntry(
        "Report fig:star_700", "3D view of the Walker Star at 700 km", "constellation_views.make_star_700"
    ),
    "mean-satellites-star": FigureEntry(
        "Report fig:star_coverage_1000",
        "mean satellites in view, Walker Star at 1000 km",
        waits_for=COVERAGE_RUN,
    ),
    "mean-satellites-delta": FigureEntry(
        "Report fig:delta_coverage_1000",
        "mean satellites in view, Walker Delta at 1000 km",
        waits_for=COVERAGE_RUN,
    ),
    "coverage-gap-overview": FigureEntry(
        "Report fig:coverage_gap_1", "a coverage gap of three seconds, seen from afar", waits_for=UNKNOWN_GAP
    ),
    "coverage-gap-zoom": FigureEntry(
        "Report fig:coverage_gap_2", "the same gap, close up", waits_for=UNKNOWN_GAP
    ),
    "coverage-gap-closed": FigureEntry(
        "Report fig:coverage_gap_3", "the same place three seconds later", waits_for=UNKNOWN_GAP
    ),
    "seam-tracks": FigureEntry(
        "Report fig:seam_track_bowing",
        "tracks of the two planes at a Walker Star seam",
        "seam_geometry.make_tracks",
    ),
    "seam-gap": FigureEntry(
        "Report fig:seam_gc_gap", "distance across a Walker Star seam by latitude", "seam_geometry.make_gap"
    ),
    "walker-star-inclined": FigureEntry(
        "Report fig:inclined_walker_star",
        "smallest Walker Star for inclinations of 84 to 90 degrees",
        "walker_star_inclined.make",
    ),
    "steering-loss": FigureEntry(
        "Report fig:steering_loss",
        "steering loss of satellite and user against elevation",
        "steering_loss.make",
    ),
    "elevation-histogram": FigureEntry(
        "Report fig:elevation_hist",
        "how often users see each elevation",
        waits_for="a simulation; which one the report used is not recorded",
    ),
    "rain-map": FigureEntry(
        "Report fig:20GHzAttenuation", "atmospheric loss over the region at 20 GHz", "p618_figures.make_map"
    ),
    "rain-aalborg": FigureEntry(
        "Report fig:elevation_frequency",
        "atmospheric loss at Aalborg by elevation and frequency",
        "p618_figures.make_aalborg",
    ),
    "beams-on-earth": FigureEntry(
        "Report fig:fullbeams", "all beams of one satellite on the Earth", "beams_on_earth.make_full"
    ),
    "beams-on-earth-zoom": FigureEntry(
        "Report fig:zoombeams", "the beams over Northern Jutland", "beams_on_earth.make_zoom"
    ),
    "population-density": FigureEntry(
        "Report fig:pop_density",
        "population density of Northern Jutland (needs the WorldPop raster)",
        "population_density.make",
    ),
    "users-population": FigureEntry(
        "Report fig:ue_population",
        "users drawn by population",
        waits_for="the WorldPop raster and the map of users (figures of a run)",
    ),
    "users-uniform": FigureEntry(
        "Report fig:ue_uniform",
        "users spread evenly",
        waits_for="the user count of users-population and the map of users (figures of a run)",
    ),
    "throughput-population": FigureEntry(
        "Report fig:cdf_population",
        "throughput statistics, users by population",
        waits_for=f"{POPULATION_RUN} and link budget",
    ),
    "throughput-uniform": FigureEntry(
        "Report fig:cdf_uniform", "throughput statistics, users spread evenly", waits_for=LINK_RUN
    ),
    "satellite-utilisation": FigureEntry(
        "Report fig:satellite_utilization",
        "users served by each satellite over time",
        waits_for=POPULATION_RUN,
    ),
    "beam-load": FigureEntry("Report fig:full_fov", "active beams at peak load", waits_for=POPULATION_RUN),
    "beam-load-zoom": FigureEntry(
        "Report fig:zoom_fov", "active beams at peak load, close up", waits_for=POPULATION_RUN
    ),
    "interference-reuse-1": FigureEntry(
        "Report fig:BeamWorstFRF1", "beams at the worst interference, frequency reuse 1", waits_for=LINK_RUN
    ),
    "interference-reuse-3": FigureEntry(
        "Report fig:BeamWorstFRF3", "beams at the worst interference, frequency reuse 3", waits_for=LINK_RUN
    ),
    "array-pattern": FigureEntry(
        "Report fig:antenna", "gain around a beam and its nearest co-channel beams", "array_pattern.make"
    ),
    "propagator-altitude-time": FigureEntry(
        "Report fig:altitude_time",
        "altitude over time, Kepler and SGP4",
        "propagator_altitude.make_over_time",
    ),
    "propagator-altitude-latitude": FigureEntry(
        "Report fig:altitude_latitude",
        "altitude over latitude, Kepler and SGP4",
        "propagator_altitude.make_over_latitude",
    ),
    "table-propagators": FigureEntry(
        "Report tab:propagator",
        "altitude asymmetries of a Walker Delta by propagator",
        waits_for="a table module (no simulation); the numerical propagator is not ported",
    ),
    "tx-gain-altitude": FigureEntry(
        "Report fig:gain_altitude", "transmit gain for a constant beam size", "tx_gain_altitude.make"
    ),
    "coverage-area": FigureEntry(
        "Report fig:coverage_area_zoom",
        "area covered by one satellite, 500 to 1200 km",
        "coverage_area.make_leo",
    ),
    "coverage-area-wide": FigureEntry(
        "Report fig:coverage_area_wide",
        "area covered by one satellite, up to 50 000 km",
        "coverage_area.make_wide",
    ),
    "payload-power": FigureEntry(
        "Report fig:power_budget", "payload power against array size", "payload_power.make"
    ),
    "run": FigureEntry("Any run", "maps and statistics of a simulation, from its folder", "run_figures.make"),
}

NOT_MADE_HERE = """\
Without a command, drawn by hand: Paper Figs. 1 to 4 and 12, Report fig:flowdiagram and fig:sat_geometry.
Copied from 3GPP TR 38.821: Report fig:attenuation_20 and fig:frf2.
Not results of the simulator: Report tab:inherited_requirements and tab:itu_pfd_ntn.
Timings of MATLAB: Report tab:aer_speedup and tab:worker_scaling."""
