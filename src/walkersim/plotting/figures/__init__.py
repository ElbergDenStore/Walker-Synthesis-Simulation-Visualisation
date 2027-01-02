"""The list of figures and tables of the paper and the report, and the module that makes each one.

    walkersim figure --list
    walkersim figure orbit-altitude --output figures

To add a figure, write a module in this folder and add one line to `FIGURES`. The module holds a function
`make(output_dir, **options)` that writes the files and returns their paths. If the figure has options of its
own, the module also holds `add_arguments(parser)`, which adds them to the command line. The modules are
imported only when their figure is made, so that listing the figures is quick.

Figures of the report are named by their label in its LaTeX source; their numbers change with the text.
`docs/figures.md` says what each figure shows and where its settings come from.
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
    maker: str
    """Module in this folder and function in it, "module.function"."""

    def module(self) -> ModuleType:
        """Import the module that makes this figure."""
        return import_module(f"{__name__}.{self.maker.partition('.')[0]}")

    def make_function(self) -> Callable[..., list[Path]]:
        """Return the function that writes the files into a folder and returns their paths."""
        return getattr(self.module(), self.maker.partition(".")[2])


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
        "Paper Fig. 8a", "planes and satellites per plane of the candidates", "gridsearch_figures.make_planes"
    ),
    "gridsearch-inclination": FigureEntry(
        "Paper Fig. 8b",
        "inclination and satellite count of the candidates",
        "gridsearch_figures.make_inclination",
    ),
    "gridsearch-phasing": FigureEntry(
        "Paper Fig. 8c", "phasing and planes of the candidates", "gridsearch_figures.make_phasing"
    ),
    "delta-vs-star": FigureEntry(
        "Paper Fig. 9", "smallest Walker Delta and Star against orbit height", "delta_vs_star.make_figure"
    ),
    "star-validation": FigureEntry(
        "Paper Fig. 10", "Walker Star from the formula and from the gridsearch", "star_validation.make"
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
        "Paper Table 3", "candidates and time per filter stage", "filter_performance_table.make"
    ),
    "table-walker-comparison": FigureEntry(
        "Paper Table 4, Report tab:walker_comparison",
        "Walker Star and Delta at four orbit heights",
        "delta_vs_star.make_table",
    ),
    "table-global-constellations": FigureEntry(
        "Paper Table 5", "constellations for global coverage", "global_constellations.make"
    ),
    "elevation-limits": FigureEntry(
        "Reviewer 3",
        "smallest Walker Delta and Star for minimum elevations of 10, 20 and 30 degrees",
        "elevation_limits.make_figure",
    ),
    "saving-vs-footprint": FigureEntry(
        "Reviewer 3",
        "what the Delta saves against the size of a footprint, for the same three limits",
        "elevation_limits.make_saving",
    ),
    "table-elevation-limits": FigureEntry(
        "Reviewer 3",
        "what the Delta saves for minimum elevations of 10, 20 and 30 degrees",
        "elevation_limits.make_table",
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
        "report_coverage.make_star",
    ),
    "mean-satellites-delta": FigureEntry(
        "Report fig:delta_coverage_1000",
        "mean satellites in view, Walker Delta at 1000 km",
        "report_coverage.make_delta",
    ),
    "coverage-gap-overview": FigureEntry(
        "Report fig:coverage_gap_1",
        "an example of a small coverage gap, seen from afar",
        "coverage_gap.make_overview",
    ),
    "coverage-gap-zoom": FigureEntry(
        "Report fig:coverage_gap_2", "the same gap, close up", "coverage_gap.make_zoom"
    ),
    "coverage-gap-closed": FigureEntry(
        "Report fig:coverage_gap_3", "the same place ten seconds later", "coverage_gap.make_closed"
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
        "report_coverage.make_elevation",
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
        "users drawn by population (needs the WorldPop raster)",
        "user_positions.make_population",
    ),
    "users-uniform": FigureEntry(
        "Report fig:ue_uniform",
        "users spread evenly",
        "user_positions.make_uniform",
    ),
    "throughput-population": FigureEntry(
        "Report fig:cdf_population",
        "throughput statistics, users by population (needs the WorldPop raster)",
        "user_throughput.make_population",
    ),
    "throughput-uniform": FigureEntry(
        "Report fig:cdf_uniform", "throughput statistics, users spread evenly", "user_throughput.make_uniform"
    ),
    "satellite-utilisation": FigureEntry(
        "Report fig:satellite_utilization",
        "users served by each satellite over time (needs the WorldPop raster)",
        "satellite_load.make_utilisation",
    ),
    "beam-load": FigureEntry(
        "Report fig:full_fov",
        "active beams at peak load (needs the WorldPop raster)",
        "satellite_load.make_beam_load",
    ),
    "beam-load-zoom": FigureEntry(
        "Report fig:zoom_fov",
        "active beams at peak load, close up (needs the WorldPop raster)",
        "satellite_load.make_beam_load_zoom",
    ),
    "interference-reuse-1": FigureEntry(
        "Report fig:BeamWorstFRF1",
        "beams at the worst interference, frequency reuse 1",
        "interference.make_reuse_1",
    ),
    "interference-reuse-3": FigureEntry(
        "Report fig:BeamWorstFRF3",
        "beams at the worst interference, frequency reuse 3",
        "interference.make_reuse_3",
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
        "propagator_table.make",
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
    "earth-turns": FigureEntry(
        "Website, 101", "moving picture: the Earth turns under a low orbit", "earth_turns.make"
    ),
    "geostationary": FigureEntry(
        "Website, 101", "how low a geostationary satellite stands in the north", "geostationary_view.make"
    ),
    "planes-drift": FigureEntry(
        "Website, 101", "moving picture: which orbital planes turn together", "planes_drift.make"
    ),
    "apogee-stays": FigureEntry(
        "Website, 101", "moving picture: the apogee stays at 63.4 degrees", "apogee_stays.make"
    ),
    "north-lower": FigureEntry(
        "Website, 101", "moving picture: J3 makes orbits lower in the north", "north_lower.make"
    ),
    "real-storm": FigureEntry(
        "docs/real_constellations.md",
        "height of real satellites and solar activity through the storm of May 2024",
        "real_constellations.make_storm",
    ),
    "real-places": FigureEntry(
        "docs/real_constellations.md",
        "how far real satellites move along their orbits, held and left alone",
        "real_constellations.make_places",
    ),
    "real-planes": FigureEntry(
        "docs/real_constellations.md",
        "how far the planes of real Starlink shells turn against each other",
        "real_constellations.make_planes",
    ),
    "real-zonal": FigureEntry(
        "docs/real_constellations.md",
        "satellites of a real shell in view, against longitude and latitude",
        "real_constellations.make_zonal",
    ),
    "real-24-hours": FigureEntry(
        "docs/real_regional_constellations.md",
        "lowest elevation and tracks of three systems that go around once a day",
        "real_regional_maps.make_24_hours",
    ),
    "real-ellipses": FigureEntry(
        "docs/real_regional_constellations.md",
        "lowest elevation and tracks of five systems on long ellipses",
        "real_regional_maps.make_ellipses",
    ),
    "real-bands": FigureEntry(
        "docs/real_regional_constellations.md",
        "lowest elevation of GLONASS and O3b, which serve bands of latitudes",
        "real_regional_maps.make_bands",
    ),
    "real-low-tracks": FigureEntry(
        "docs/real_regional_constellations.md",
        "the tracks of two low satellites that repeat",
        "real_regional_maps.make_low_tracks",
    ),
    "real-one-track": FigureEntry(
        "docs/real_regional_constellations.md",
        "five low satellites in five planes that share one daily track",
        "real_one_track.make_one_track",
    ),
    "real-track-places": FigureEntry(
        "docs/real_regional_constellations.md",
        "where the tracks of navigation satellites lie, flown and left alone",
        "real_in_step.make_track_places",
    ),
    "real-followers": FigureEntry(
        "docs/real_regional_constellations.md",
        "low satellites that follow each other on one track",
        "real_in_step.make_followers",
    ),
    "real-oneweb": FigureEntry(
        "docs/real_regional_constellations.md",
        "how the heights and inclinations of OneWeb's planes make them turn alike",
        "real_in_step.make_oneweb",
    ),
    "real-sun": FigureEntry(
        "docs/real_regional_constellations.md",
        "planes that turn with the Sun: height, inclination and local time",
        "real_in_step.make_sun",
    ),
    "repeating-tracks": FigureEntry(
        "docs/real_constellations.md",
        "time in view of a satellite whose ground track repeats, by longitude and latitude",
        "repeating_tracks.make",
    ),
    "regional-designs": FigureEntry(
        "docs/regional_designs.md",
        "satellites that one place or a narrow region saves against its whole band",
        "regional_designs.make",
    ),
    "irregular-place": FigureEntry(
        "docs/regional_beyond_walker.md",
        "an irregular constellation for one place: ground tracks, and satellites in view over a day",
        "irregular_designs.make_place",
    ),
    "irregular-denmark": FigureEntry(
        "docs/regional_beyond_walker.md",
        "the same for Denmark",
        "irregular_designs.make_denmark",
    ),
    "regional-outlines": FigureEntry(
        "docs/regional_designs.md",
        "a design for the outline of a country beside the band's minimum at the heights about it",
        "regional_outlines.make",
    ),
    "regional-overview": FigureEntry(
        "docs/regional.md",
        "satellites against distance, for every kind of design that serves one region",
        "regional_overview.make",
    ),
    "ellipses-against-walker": FigureEntry(
        "docs/regional_ellipses.md",
        "satellites that serve a region from orbits that linger, beside Walker constellations",
        "regional_ellipses.make_against_walker",
    ),
    "ellipses-by-width": FigureEntry(
        "docs/regional_ellipses.md",
        "satellites against the width of a region, on orbits that linger",
        "regional_ellipses.make_by_width",
    ),
    "ellipse-24h": FigureEntry(
        "docs/regional_ellipses.md",
        "where satellites on a 24-hour ellipse serve a region, and how high they stand",
        "lingering_orbits.make_ellipse_24h",
    ),
    "ellipse-16h": FigureEntry(
        "docs/regional_ellipses.md",
        "where satellites on a 16-hour ellipse serve a region, and how high they stand",
        "lingering_orbits.make_ellipse_16h",
    ),
    "ellipse-12h": FigureEntry(
        "docs/regional_ellipses.md",
        "where satellites on a 12-hour ellipse serve a region, and how high they stand",
        "lingering_orbits.make_ellipse_12h",
    ),
    "held-ellipse-24h": FigureEntry(
        "docs/regional_ellipses.md",
        "where satellites on a 24-hour ellipse at any inclination serve a region, and how high they stand",
        "lingering_orbits.make_held_24h",
    ),
    "circle-24h": FigureEntry(
        "docs/regional_ellipses.md",
        "where satellites on an inclined geosynchronous circle serve a region, and how high they stand",
        "lingering_orbits.make_circle_24h",
    ),
    "circle-12h": FigureEntry(
        "docs/regional_ellipses.md",
        "where satellites on a circle of 12 hours serve a region, and how high they stand",
        "lingering_orbits.make_circle_12h",
    ),
    "search": FigureEntry(
        "Any search", "smallest constellations against orbit height, from its folder", "search_figures.make"
    ),
    "run": FigureEntry("Any run", "maps and statistics of a simulation, from its folder", "run_figures.make"),
}

NOT_MADE_HERE = """\
Without a command, drawn by hand: Paper Figs. 1 to 4 and 12, Report fig:flowdiagram and fig:sat_geometry.
Copied from 3GPP TR 38.821: Report fig:attenuation_20 and fig:frf2.
Not results of the simulator: Report tab:inherited_requirements and tab:itu_pfd_ntn.
Timings of MATLAB: Report tab:aer_speedup and tab:worker_scaling."""
