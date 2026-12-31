# Figure and table inventory

Which figures and tables the paper and the report really use, what makes each one, and what the port calls it.
`PLAN.md` holds the short version.

Checked against the paper repository at commit `80fed99` (`main.tex`; `submission/main.tex` is identical) and
the report repository at `21d3118` (`master.tex` and the `sections/` it includes). Line numbers refer to those
commits. A script was accepted as the source of an image only if the image's title, axis labels and legend agree
with what the script writes; differences are noted. No image in either repository is byte-identical to one that
was ever committed here, so no match is proven by file hash.

## What exists in the port

`walkersim figure --list` prints every figure and table of the paper and the report. `docs/plotting.md` says how to add one.

### Paper

| Command | Paper | Computed when it runs | Stored MATLAB result |
|---|---|---|---|
| `orbit-altitude` | Fig. 5 | everything | |
| `region-map` | Fig. 6 | everything; coastlines from Natural Earth | |
| `walker-star-analytical` | Fig. 7 | everything | |
| `gridsearch-planes`, `gridsearch-inclination`, `gridsearch-phasing` | Fig. 8a, 8b, 8c | drawing only | none; a stored search of the port: `data/gridsearch/regional_delta_1000km_target500/`, or `--result` |
| `delta-vs-star` | Fig. 9 | Stars | none; Deltas from a stored sweep of the port, or `--sweep CSV` |
| `star-validation` | Fig. 10 | drawing only | none; a stored sweep of the port: `data/sweeps/star/`, or `--sweep DIR` |
| `coverage-vs-population` | Fig. 11 | satellites in view, Star design | population per latitude; Deltas as for `table-global-constellations` |
| `table-search-space` | Table 1 | read from the preset | |
| `table-filter-stages` | Table 2 | read from the preset | |
| `table-filter-performance` | Table 3 | the sums | none; counts and times of `data/sweeps/regional_delta/`, or `--sweep DIR`. The caption says which rule made the numbers. An exact search has rows for rejected and proven designs instead of stages; a sampled search that rejects at the first gap gets a column more, the samples per candidate; one with coverage thresholds has the paper's columns |
| `table-walker-comparison` | Table 4 | Stars | none; Deltas as for `delta-vs-star` |
| `table-global-constellations` | Table 5 | Stars | none; Deltas from the exact searches in `data/reviewer_experiments/global/`. At most 25 planes and 82 degrees; `--designs any-planes` lifts both limits, `--designs paper` shows MATLAB's Deltas and marks those with gaps |
| `elevation-limits`, `saving-vs-footprint`, `table-elevation-limits` | new, for reviewer 3 | the sums | none; exact searches in `data/reviewer_experiments/elevation_limits/`. The Star is the half-stagger one, because the smallest Star of all is known for 20 degrees only; it differs at @NN@ of 71 heights (`docs/baseline.md`) |

Tables 1 and 2 equal the paper in every cell. So does Table 5 with `--designs paper`, but for the phasing and the decimals
that it adds, because without them a reader cannot check a design; without the option, the table has Deltas
that cover (`docs/findings.md`, 5). Tables 3 and 4 show the package's own sweep and Stars, so they differ
from the paper (`docs/findings.md`, 1, 3 and 10). Figs. 7, 9 and 10 draw Stars by the exact plane spacing, which needs fewer
satellites than the paper's at 14 of 71 heights (`docs/baseline.md`).

**Which sweep a figure shows.** `delta-vs-star`, `table-walker-comparison`, the four `delta-*` figures and the
`constellation-delta-*` views read `data/sweeps/regional_delta/optimal_constellations.csv`, a sweep of the port. With
`--sweep data/paper_delta_sweep.csv` they show MATLAB's sweep behind the published paper; the Deltas of Table 4 then equal
the paper's. Its Stars do not at 1000 and 1200 km, where the exact spacing gives 64 and 48 instead of 65 and 52. The sidecar names the sweep, its seed and its commit. These files are in the repository only, so an
installed package needs `--sweep`.

MATLAB's stored results are CSV files made by `tests/reference/paper_inputs.py`: `data/paper_delta_sweep.csv`, and two in
`src/walkersim/plotting/figures/data/`.

### Report

Each was compared by eye with the image in the report. "Same" means that the curves or points agree as far as an image
can be read.

| Command | Options | Against the report's image |
|---|---|---|
| `delta-inclination`, `delta-architecture`, `delta-planes`, `delta-phasing` | `--sweep` | the package's sweep: another size at 17 heights (`data/sweeps/README.md` says where and why), and elsewhere the design with the largest margin, so often other planes, phasing or inclination. With `--sweep data/paper_delta_sweep.csv`: same 71 designs |
| `constellation-delta-1000`, `-star-1000`, `-delta-700`, `-star-700` | `--sweep` | the smallest designs of the package's sweep and of the exact Star formula, at the report's instant and from the same side. The Delta at 700 km has 20 x 5 satellites instead of 12 x 8, which have a gap; the Star at 1000 km has 4 x 16 instead of 5 x 13. Drawn map instead of satellite photo |
| `seam-tracks`, `seam-gap` | | same |
| `walker-star-inclined` | | Stars from the ellipsoidal plane spacing instead of the linearised one, so the steps lie at other heights. Of the 71 heights in steps of 10 km, 4 (at 86 degrees) to 16 (at 84) have another count |
| `steering-loss` | `--orbit-height-km` | same |
| `array-pattern` | | same |
| `tx-gain-altitude`, `coverage-area`, `coverage-area-wide`, `payload-power` | | same to the eye; the Earth's radius is the equatorial one instead of 6371 km, which changes area and power by about 0.1 % |
| `rain-map`, `rain-aalborg` | `--edition current` | same with the stored tables (P.618-13); `current` gives about 30 % less at Aalborg |
| `beams-on-earth`, `beams-on-earth-zoom` | `--orbit-height-km`, `--tx-gain-dbi` | same beams, plus an outer ring of 90 that the report's image lacks, and mirrored: u points north here, east there (note 7) |
| `population-density` | | **not compared**: tested on a made-up raster only. `WALKERSIM_WORLDPOP_TIF` must name the WorldPop file |
| `propagator-altitude-time`, `propagator-altitude-latitude` | `--orbit-height-km`, `--inclination-deg` | Kepler and SGP4 same; no curve for MATLAB's numerical propagator |

`region-map` and `table-walker-comparison` serve both.

These simulate what they need, in seconds, or draw an existing run with `--run DIR`:

| Command | Options | Against the report's image |
|---|---|---|
| `mean-satellites-star`, `mean-satellites-delta` | `--run` | same numbers at all eight latitudes; only the 32 simulated points are coloured |
| `elevation-histogram` | `--run` | same shape, with a density instead of counts. The report's run is not recorded; it fits the Star 5 x 13 with 2000 users over 24 h |
| `users-uniform` | `--run` | same |
| `throughput-uniform` | `--run`, `--seam-latitude-deg` | **about a seventh of the throughput**: beams that keep the PFD target, a third of the band per beam, and more interference (`docs/findings.md`, 13; note 8) |
| `interference-reuse-1`, `interference-reuse-3` | `--run` | same pattern, a user in the corner of three beams; **another satellite and time**, since the report's constellation is not known (note 10) |
| `table-propagators` | | with orbits in the axes of the year 2000, as in the report: SGP4 row equal, Kepler row within 1 cm. About the Earth's own axis: Kepler 1.80, 1.82, 4.17 m; SGP4 16.47, 14 469.77, 15.87 m. No row for MATLAB's numerical propagator |
| `coverage-gap-overview`, `-zoom`, `-closed` | | **another gap**, as an example: the report's settings are not recorded (note 5) |
| `users-population`, `throughput-population` | as for uniform users | **not compared**: they need the WorldPop raster |
| `satellite-utilisation`, `beam-load`, `beam-load-zoom` | `--run`, `--tx-gain-dbi` | **not compared**: they need the WorldPop raster. Note 9 says what is assumed |

Without `WALKERSIM_WORLDPOP_TIF`, the figures that need the raster stop with a message that names it. They were tested
on made-up rasters only. The runs are described in `src/walkersim/plotting/figures/report_runs.py` and in the module of
each figure.

`walkersim figure run RUN` draws the standard figures of any simulation (`docs/plotting.md`).

## Counts

| | Paper | Report |
|---|---|---|
| Numbered figures | 12 | 25 |
| Image files and tikz drawings in them | 14 | 44 |
| ... made by a MATLAB script in this repository or its history | 9 | 37 |
| ... drawn by hand | 5 (4 tikz, 1 block diagram) | 2 (1 tikz, 1 block diagram) |
| ... copied from a 3GPP report | 0 | 2 |
| ... source not found | 0 | 3 (viewer screenshots) |
| Numbered tables | 5 | 6 |
| ... with settings or results of the code | 5 | 4 |

Not counted: three author photographs in the paper; logos, cover art and the signature in the report; the copy
of the paper that the report embeds as `paper.pdf`; commented-out figures (listed below).

## How to read the tables

- **PNG written**: the exact name the script uses. The author renamed the files when copying them to the papers.
- **Tasks**: numbers of the task table in `PLAN.md`. Every plotted figure also needs task 19 (plot style and
  save function), which is not repeated. *Geodetic* means a conversion from Earth-fixed position to geodetic
  latitude and altitude (MATLAB's `ecef2lla`): `walkersim.geodesy`, from task 6.
- **Command**: the name for `walkersim figure <name>`.
- Script paths are relative to `plotting_scripts/` unless they start with `/`, which is the repository root. The scripts,
  and the other `.m` and `.mat` files named here, are those of the MATLAB toolkit: `git show 235445d:<path>` prints one.

## Paper figures

All in `main.tex`; images in `figures/`.

| Fig. | Line, label | File | MATLAB script | PNG written | Input | Tasks | Command |
|---|---|---|---|---|---|---|---|
| 1 | 216 `fig:walker_comparison` | `tikz/walker_comparison.tex` | hand-drawn (tikz) | | | | |
| 2 | 254 `fig:sat_geometry` | `tikz/geometry.tex` | hand-drawn (tikz) | | | | |
| 3 | 262 `fig:street_coverage` | `tikz/SMADSingle.tex` | hand-drawn (tikz) | | | | |
| 4 | 270 `fig:adjacent_orbits` | `tikz/adjacent_orbits.tex` | hand-drawn (tikz) | | | | |
| 5 | 286 `fig:WGS84` | `WGS84.png` | `orbits/plot_circular_orbit_altitude.m` | `circular_orbit_altitude_1000km_i90.png` | nothing (one satellite, one orbit) | 7, geodetic | `orbit-altitude` |
| 6 | 382 `fig:roi` | `roi.png` | `ue_distribution/plot_roi.m` | `ROI_Map.png` | nothing | none | `region-map` |
| 7 | 393 `fig:Optimal-Walker-Star` | `Optimal-Walker-Star.png` | `old/find_valid_walker_star.m`, removed in `8617e38`; successor `/analytical_walker_star_synthesis.m` (note 1) | `Walker-Star.png`; successor `Walker-Star-Inclined.png` | nothing (closed form, 500 to 1200 km in 0.1 km steps) | 11 | `walker-star-analytical` |
| 8a | 518 `fig:coverage` | `num_plane_sats_per_plane.png` | `sweeps/plot_gridsearch.m` | `NumPlanes_SatsPerPlane.png` | one gridsearch at 1000 km (note 2) | 17 | `gridsearch-planes` |
| 8b | 522 `fig:inclination` | `inclination.png` | `sweeps/plot_gridsearch.m` | `Inclinations_NumSats.png` | the same gridsearch | 17 | `gridsearch-inclination` |
| 8c | 526 `fig:phasing` | `phasing.png` | `sweeps/plot_gridsearch.m` | `NumPlanes_Phasing.png` | the same gridsearch | 17 | `gridsearch-phasing` |
| 9 | 585 `fig:Comparison_Delta_Star` | `Comparison_Delta_Star.png` | `sweeps/plot_sweep_delta.m` | `Star_vs_Delta_Comparison.png` | Walker Delta altitude sweep (note 3) | 11, 18 | `delta-vs-star` |
| 10 | 618 `fig:WalkerStarValidation` | `WalkerStarValidation.png` | `sweeps/plot_sweep_star.m` | `Star_Analytical_vs_Numerical.png` | Walker Star altitude sweep (MATLAB's is missing) | 11, 18 | `star-validation` |
| 11 | 659 `fig:Coverage_vs_Population_1000km` | `Coverage_vs_Population_1000km.png` | `coverage_population_comparison/compare_constellation_population_coverage.m` | `Coverage_vs_Population_1000km.png` | four coverage simulations of 12 h and the population per latitude; both are stored in `results_avg_visible.mat`. WorldPop raster only to start from scratch | from stored data: 3; from scratch: 10, 16 | `coverage-vs-population` |
| 12 | 680 `fig:flowdiagram` | `flowdiagram.png` | hand-drawn block diagram | | | | |

There are no commented-out figures in `main.tex`.

The workshop abstract (`wsw_abstract/abstract.tex` in the report repository) includes **one** figure, line 78:
`Comparison_Delta_Star.png`, the same file as the paper's Fig. 9. `roi.png` lies in that folder but neither the
source nor the compiled `abstract.pdf` uses it.

**Note 1.** The title "Walker-Star Configuration" and the legend "Satellite Count" exist only in the removed
script. The current one plots the same quantities from `calculate_walker_star.m` with the same latitude,
elevation and altitude steps, under another title. The port needs one figure.

**Note 2.** This was a run of its own, not the 1000 km step of the sweep. The version of the paper embedded in the
report says "for a target of 500 constellations", and the plots show evaluated candidates from 54 satellites,
whereas the sweep starts 1000 km at 56 (its result for 1010 km) and stops after one valid design. The presets
and `run_single_gridsearch.m` as they are (targets 1 and 3, minimum 50 satellites) do not reproduce it, and the run's
`plot_data.mat` is missing. The port repeats the search with a target of 500 and a minimum of 54 satellites, the
minimum being read off the plot. The images compare as follows:

- Up to 69 satellites, the same combinations of planes, satellites per plane and phasing cover the region. The bands
  of inclination, as far as they can be read, end at the same value or one step (0.09 degrees) away: at the
  ends it depends on the random start time whether a design passes.
- The paper's designs with 70 satellites are missing. The port reaches 500 designs within 69 satellites and stops. So
  did MATLAB, whose dashed line "Exhausted Search Space Below" is at 69.5; its parallel workers had already
  simulated part of the next size.
- The port draws each simulated combination once, as one cross, and needs no dashed line, because every size shown was
  searched completely.

**Note 3. The paper's Walker Delta sweep is in the git history.** `optimal_constellations.mat` at commit
`5ac575c` holds the selected Delta design and the analytical Star design for all 71 altitudes, the search
configuration and the names of the 71 run folders, all inside `simulation_output/Master_Sweep_20260522_172327`. At
`228c5ea` the same table is stored without the configuration. It was checked in three ways:

- its rows at 500, 700, 1000 and 1200 km equal the paper's Walker comparison table in every parameter;
- its satellite counts give a difference of -2.9 % to 19.2 % against the analytical Star, the paper's
  "3 % more and 19 % fewer";
- the reduced grid computed from it is 50,265,462 candidates, exactly the number in the paper's filtering table.

Versions `a870a73` and `cc5c451` have the same satellite counts but some other parameters; `8bd8a64` is an older
sweep with other counts. The run folders' time stamps span about 4.2 hours, so the paper's 0.99 hours, and probably
its stage counts, come from a later sweep with the same satellite counts. That later sweep was not identified.

So Fig. 9, the comparison table and the report's Delta plots can be drawn and checked without repeating a
sweep. All 71 designs of both types are in `data/paper_delta_sweep.csv`. In the original, `all_delta_sats` is empty
and the designs are in the MATLAB table `best_delta_sats`, which `tests/reference/paper_inputs.py` decodes.

## Paper tables

All in `main.tex`, typed in as `tabular`.

| Table | Line, label | Made by | Where its numbers come from | Command |
|---|---|---|---|---|
| 1 | 401 `tab:sim_params` | typed by hand | Settings: preset `regional_delta` in `/functions/synthesis_preset.m`. Agrees in every row. **In the repository.** | `table-search-space` |
| 2 | 428 `tab:multistage_setup` | typed by hand | Settings: the same preset (stages `Ultrafast`, `Fast`, `Detailed`). Durations, UE counts, sample counts and time step agree. **In the repository.** | `table-filter-stages` |
| 3 | 539 `tab:multistage_results` | `sweeps/plot_sweep_delta.m`, writes `multistage_table.tex` (row names then edited) | Full and reduced grid: computed from the sweep in git history (note 3). Stage counts, average times, wall time and the 1135 valid designs: only in the 71 `plot_data.mat` files of the **missing `simulation_output/`**. | `table-filter-performance` |
| 4 | 590 `tab:walker_comparison` | `sweeps/plot_sweep_delta.m`, writes `walker_comparison_table.tex` | Star columns: `calculate_walker_star.m`; confirmed against the export. Delta columns: the sweep, **in git history** (note 3), not in the current files. | `table-walker-comparison` |
| 5 | 633 `tab:constellation_params` | `coverage_population_comparison/compare_constellation_population_coverage.m`, writes `tables/constellation_params_table.tex` | `data/star_global.mat`, `delta_global.mat`, `delta_lowlat.mat`, `delta_highlat.mat` next to the script. **In the repository**; the values agree with the paper. The sweeps behind them are in the missing `simulation_output/`. | `table-global-constellations` |

Tasks needed: 5 for Tables 1 and 2; 18 for Table 3; 11 and 18 for Table 4; 3 for Table 5 from the stored designs, 18 to
search them again. A commented-out older copy of
Table 3 is at lines 561 to 577.

The four sweeps behind Table 5 and Fig. 11 cannot be repeated from the presets:

- Preset `global_delta` covers 0 to 30 degrees north. None of these four designs used that band.
- `delta_lowlat.mat` records its search: 0 to 54.58 degrees, inclination 39.58 to 54.58 degrees.
- `delta_highlat.mat` records its search: 54.58 to 90 degrees, inclination 75 to 80 degrees.
- `delta_global.mat` carries the *low-latitude* configuration, although its designs have inclinations of 75 to
  80 degrees. The search that produced the global Delta column is therefore not recorded anywhere here.
- `star_global.mat` needs no search: its designs equal the closed form for a minimum latitude of 0 degrees.

**A population-weighted coverage table is not in the paper.** `tables/pop_weighted_coverage_table.tex` appears only in
the paper repository's `global.tex` (line 15), an old draft that `main.tex` does not include. The current script
no longer writes it (removed in commit `ebe9547`). It is not part of the port.

Some numbers in the paper's running text come from the same sweep and change with it: lines 580 and 705 (3 % more
to 19 % fewer), 581 and 709 (98.7 % reduction, 99.2 % rejected in stage 1, 0.99 hours, 0.84 minutes per step),
532 (candidate ranges at 1000 km). The workshop abstract states 98.4 %, 99 % and "2 % more" (lines 90, 91, 97),
which do not agree with the paper.

## Report figures

`PA` is `sections/problem_analysis.tex`, `EXT` `paper_extension.tex`, `NTN` `ntn_aspects.tex`, `DIS`
`discussion.tex`; images are in `figures/`.

| Line, label | File | MATLAB script | PNG written | Input | Tasks | Command |
|---|---|---|---|---|---|---|
| PA 8 `fig:roi` | `roi.png` (same file as the paper) | `ue_distribution/plot_roi.m` | `ROI_Map.png` | nothing | none | `region-map` |
| EXT 11 `fig:delta_across_altitude_inclination` | `Delta_Inclination_vs_Altitude.png` | `sweeps/plot_sweep_delta.m` | same name | Walker Delta sweep (note 3) | 18 | `delta-inclination` |
| EXT 14 `fig:delta_across_altitude_architectures` | `Delta_Architecture_Map.png` | `sweeps/plot_sweep_delta.m` | same name | same sweep | 18 | `delta-architecture` |
| EXT 17 `fig:delta_across_altitudes_planes` | `Delta_Planes_vs_Altitude.png` | `sweeps/plot_sweep_delta.m` | same name | same sweep | 18 | `delta-planes` |
| EXT 20 `fig:delta_across_altitudes_phasing` | `Delta_Phasing_vs_Altitude.png` | `sweeps/plot_sweep_delta.m` | same name | same sweep | 18 | `delta-phasing` |
| EXT 54 `fig:delta_1000` | `delta_1000.png` | `orbits/plot_constellation_comparison.m` with `/show_constellation.m` (note 4) | `constellation_walker_delta_1000km.png` | selected designs at 1000 km | 7, 18, 22 | `constellation-delta-1000` |
| EXT 57 `fig:star_1000` | `star_1000.png` | same | `constellation_walker_star_1000km.png` | same | 7, 11, 22 | `constellation-star-1000` |
| EXT 65 `fig:delta_700` | `delta_700.png` | same | `constellation_walker_delta_700km.png` | selected designs at 700 km | 7, 18, 22 | `constellation-delta-700` |
| EXT 68 `fig:star_700` | `star_700.png` | same | `constellation_walker_star_700km.png` | same | 7, 11, 22 | `constellation-star-700` |
| EXT 76 `fig:star_coverage_1000` | `star_coverage_1000.png` | `orbits/plot_star_vs_delta_comparison.m`, drawn by `/plot_simulation.m` | `Map_Mean_Sats.png` | one 48 h simulation, 8 x 4 UE grid; the link budget does not affect this map | 16, 21 | `mean-satellites-star` |
| EXT 79 `fig:delta_coverage_1000` | `delta_coverage_1000.png` | same | `Map_Mean_Sats.png` | same, Delta 56/4/2 at 77 degrees | 16, 21 | `mean-satellites-delta` |
| EXT 91 `fig:coverage_gap_1` | `coverage_gap_1.png` | **source not found** (note 5) | | constellation, UE grid and run unknown | 12, 22 | `coverage-gap-overview` |
| EXT 94 `fig:coverage_gap_2` | `coverage_gap_2.png` | **source not found** (note 5) | | same | 12, 22 | `coverage-gap-zoom` |
| EXT 97 `fig:coverage_gap_3` | `coverage_gap_3.png` | **source not found** (note 5) | | same, three seconds later | 12, 22 | `coverage-gap-closed` |
| EXT 109 `fig:seam_track_bowing` | `seam_track_bowing.png` | `orbits/plot_seam_geometry.m` | same name | nothing (closed form) | none | `seam-tracks` |
| EXT 112 `fig:seam_gc_gap` | `seam_gc_gap_vs_latitude.png` | `orbits/plot_seam_geometry.m` | same name | nothing (closed form) | none | `seam-gap` |
| EXT 120 `fig:inclined_walker_star` | `inclined_walker_star.png` | `sweeps/plot_sweep_star_inclined.m` | `walker_star_inclined_sweep.png` | nothing (closed form, inclinations 84 to 90 degrees) | 11 | `walker-star-inclined` |
| NTN 11 `fig:flowdiagram` | `flowdiagram.png` (same file as the paper) | hand-drawn block diagram | | | | |
| NTN 93 `fig:sat_geometry` | `geometry_tikz.tex` | hand-drawn (tikz) | | | | |
| NTN 102 `fig:steering_loss` | `SteeringLoss.png` | `link_budget/plot_steering_loss.m` | `steering_loss_1000km.png` | nothing | 13 | `steering-loss` |
| NTN 106 `fig:elevation_hist` | `elevation_hist.png` | `/plot_simulation.m` (note 6) | `Elevation_distribution.png` | one simulation; which one is not recorded | 16, 21 | `elevation-histogram` |
| NTN 187 `fig:20GHzAttenuation` | `Map_P618_el20deg_f20.0GHz_20260602_133311.png` | `p618/plot_p618_lookup_map.m` | `Map_P618_el20deg_f20.0GHz_<time>.png` | the 20 GHz P.618 table, in the repository | 3, 15 | `rain-map` |
| NTN 191 `fig:elevation_frequency` | `p618_aalborg_freq_elevation_20260602_134302.png` | `p618/plot_p618_aalborg_study.m` | `p618_aalborg_freq_elevation_<time>.png` | P.618 at one place; values stored in `functions/data/p618_aalborg_freq_elevation.mat` | 3, 15 | `rain-aalborg` |
| NTN 205 `fig:fullbeams` | `fullbeams.png` | `beams/plot_beams_on_earth.m` (note 7) | `beams_01_full_coverage.png` | one beam grid; satellite photo map from the internet | 13 | `beams-on-earth` |
| NTN 212 `fig:zoombeams` | `zoombeams.png` | same | `beams_02_jutland_zoom.png` | same | 13 | `beams-on-earth-zoom` |
| NTN 216 `fig:pop_density` | `PopulationDensity.png` | `ue_distribution/plot_population_density.m` | `jutland_population_density_km2.png` | WorldPop raster | 10 | `population-density` |
| NTN 227 `fig:ue_population` | `ue_population.png` | `ue_distribution/compare_ue_distribution.m`, drawn by `/plot_simulation.m` (note 8) | `population/Map_UE_Distribution.png` | WorldPop raster | 10, 21 | `users-population` |
| NTN 230 `fig:ue_uniform` | `ue_uniform.png` | same | `uniform/Map_UE_Distribution.png` | UE count from the population run (18 332) | 10, 21 | `users-uniform` |
| NTN 239 `fig:cdf_population` | `cdf_population.png` | same | `population/Global_Stats.png` | one 3 h simulation with link budget; WorldPop raster | 10, 16, 21 | `throughput-population` |
| NTN 242 `fig:cdf_uniform` | `cdf_uniform.png` | same | `uniform/Global_Stats.png` | one 3 h simulation with link budget | 10, 16, 21 | `throughput-uniform` |
| NTN 250 `fig:satellite_utilization` | `satellite_utilization.png` | `beams/plot_beam_utilization.m` (note 9) | `ActiveSatUtilization.png` | one geometry simulation; WorldPop raster | 10, 16 | `satellite-utilisation` |
| NTN 260 `fig:full_fov` | `full_fov.png` | same | `peak_sat_spatial_full_deg.png` | same | 10, 16 | `beam-load` |
| NTN 263 `fig:zoom_fov` | `zoom_fov.png` | same | `peak_sat_spatial_zoomed_deg.png` | same | 10, 16 | `beam-load-zoom` |
| NTN 281 `fig:attenuation_20` | `FR3.png` | copied from 3GPP TR 38.821 (cited in the caption) | | | | |
| NTN 285 `fig:frf2` | `FRF2.png` | copied from 3GPP TR 38.821 | | | | |
| NTN 299 `fig:BeamWorstFRF1` | `BeamWorstFRF1.png` | `link_budget/plot_interference.m` with `frf = 1` | `Beam_Snapshot_WORST.png` | one simulation, one UE in Aalborg, 0.1 s steps | 13, 14, 16 | `interference-reuse-1` |
| NTN 304 `fig:BeamWorstFRF3` | `BeamWorstFRF3.png` | same with `frf = 3`, as committed | `Beam_Snapshot_WORST.png` | same | 13, 14, 16 | `interference-reuse-3` |
| NTN 312 `fig:antenna` | `array_pattern.png` | `link_budget/plot_interference.m` | `Antenna_Pattern_1D.png` | element count of the beam grid only (42 per side: 12 GHz, 1000 km) | 13, 14 | `array-pattern` |
| DIS 26 `fig:altitude_time` | `altitude_time.png` | `orbits/plot_altitude_vs_latitude.m` | `propagator_alt_vs_time_1000km.png` | one satellite, two orbits; **MATLAB's numerical propagator** for one of three curves | 7, 9, geodetic | `propagator-altitude-time` |
| DIS 29 `fig:altitude_latitude` | `altitude_latitude.png` | same | `propagator_alt_vs_lat_1000km.png` | same | 7, 9, geodetic | `propagator-altitude-latitude` |
| DIS 86 `fig:gain_altitude` | `gain_altitude.png` | `link_budget/plot_tx_gain_vs_altitude.m` | `tx_gain_vs_altitude.png` | nothing | 13 | `tx-gain-altitude` |
| DIS 98 `fig:coverage_area_zoom` | `coverage_area.png` | `sweeps/plot_coverage_area_vs_altitude.m` | `coverage_area_vs_altitude.png` | nothing | 13 | `coverage-area` |
| DIS 101 `fig:coverage_area_wide` | `coverage_area_wide.png` | same | `coverage_area_vs_altitude_wide.png` | nothing | 13 | `coverage-area-wide` |
| DIS 128 `fig:power_budget` | `power_budget.png` | `link_budget/plot_payload_power_model.m` | `payload_power_breakdown.png` | nothing (beam count per gain from the hexagonal grid) | 13 | `payload-power` |

**Note 4.** The script draws one altitude at a time (`target_h_km`, now 700) and stops with an error today,
because the current `optimal_constellations.mat` holds 1030 km only. With the version at `5ac575c` it has both
altitudes. `plot_star_vs_delta_comparison.m` can also save such views at 1000 km, so for the two 1000 km
images the match is likely, not certain. `show_constellation.m` draws Delta with SGP4 and Star with Kepler.

**Note 5.** These are hand-made screenshots of the MATLAB viewer window (the title bar is visible) at
2025-06-01 12:02:04 and 12:02:07 UTC, on a scenario starting at 12:00:00. `validators/diagnose_coverage_gap.m`
is the only script about gaps, but it cannot have made them as it stands: it uses a random start time and shows
one UE, while the first image shows a grid. The caption and text do not name the constellation. The port draws
an example of such a gap, not this one: a Walker Delta 4 x 13 at 1000 km and 75 degrees leaves a place in the Baltic
Sea without a satellite for 10 seconds. Its gaps move over the ground, so the gap does not close; it moves on.

**Note 6.** Despite its name, this is not the output of `ue_distribution/plot_elevation_histogram.m`, which has
another title and a probability-density axis. That script made `figures/ElevationHistogram.png`, which nothing
includes. The caption's words "probability distribution" do not fit the axis, which counts occurrences. The bars add
up to about 2.9 million, and the peak near 36 degrees fits the Walker Star 5 x 13, not the Delta 4 x 14 (30 degrees).

**Note 7.** The images state 550 km, 12 GHz and 37 dBi. The script has since been changed to 8000 km and
53.5 dBi (commit `cc5c451`). The port uses the values in the images. They were made before commit `b587fd2`
(2026-05-26), which lets the grid reach one beam radius beyond the edge of coverage: 1507 beams now, 1417 then. In
these images u points east. The port draws a satellite that flies due north, whose u points along its flight, so the
pattern lies mirrored about the north-east diagonal.

**Note 8.** The exact configurations of four such runs are stored as `Config.mat` under
`plotting_scripts/figures/compare_ue_distribution/` and `plotting_scripts/figures/ue_distribution/`. All four agree with the
numbers printed in the two throughput images. In all of them every beam has the same EIRP density, -11.97 dBm/Hz:
until commit `ea81309` (2026-06-14), `calculate_hexagonal_beams.m` took a target above -50 for an EIRP density and gave
it to every beam. None of them stores the latitude range, so MATLAB spaced the Star's planes for latitude 0. With both, and
with MATLAB's link model, the port gave every number printed in the image for uniform users to 0.01. `docs/deviations.md` ends with
the code that repeats it. The report calls these two images
"Throughput ECDF"; each is the whole statistics panel with histogram, CDF and three text columns.

**Note 9.** The script reads `metrics.SimData`, a field the current simulator no longer returns (it is now
`metrics.UEs(i).SimData`), so it fails as it stands. It also builds its own beam grid for 40 dBi at 20 GHz, not with
`calculate_hexagonal_beams.m`, while the report's text says 38.5 dB. The port runs the preset `default_walker_delta` for
one hour. The report's busiest moment is its last time step, 12:59:59; here the last one is 13:00:00, a second later, in which 0.3 % of evenly spread users
change to another satellite. The figure has not been drawn with the WorldPop raster since this change. The beams are the
simulator's, for 38.5 dBi unless `--tx-gain-dbi` says otherwise.

**Note 10.** Both images show a satellite due north of Aalborg, 20 minutes after the start (t = 12 054 and 11 582, in steps
of 0.1 s). The script's Walker Delta has none there. Deltas of 3 to 7 planes with 8 to 16 satellites and Stars of 3 to 7
planes with 10 to 20 were tried, and none matches. The script draws the time of the lowest SIR, which depends on the power of
the beams and on how many of them count: -5.2 dB at reuse 1 and 4.6 dB at reuse 3 with every co-channel beam of the
serving satellite, each at the PFD target; -4.1 and 6.3 dB with equal EIRP and 15 beams, as in the report.

### Commented-out figures in the report (not counted)

| Place | Files |
|---|---|
| `introduction.tex` 58, 141 | `flowdiagram.png` (twice) |
| `introduction.tex` 111 | `roi.png` |
| `discussion.tex` 194 | `gain_altitude.png` |
| `discussion.tex` 205, 211 | `coverage_area.png`, `coverage_area_wide.png` |
| `discussion.tex` 235, 274 | `power_budget.png` (twice) |

Images that lie in the `figures/` folders without being included anywhere are not listed.

## Report tables

| Line, label | Made by | Where its numbers come from | Command |
|---|---|---|---|
| PA 17 `tab:inherited_requirements` | typed by hand | project reports, not the code | |
| EXT 30 `tab:walker_comparison` | `sweeps/plot_sweep_delta.m` | the 700 and 1000 km rows of the paper's Table 4 | `table-walker-comparison` |
| NTN 155 `tab:itu_pfd_ntn` | typed by hand | ITU Radio Regulations, not the code | |
| NTN 332 `tab:aer_speedup` | `/validators/benchmark_simulator_speed.m`, writes `aer_speedup_table.tex` | Timing against the toolbox's `aer()`. The report has 104 satellites; the file in `plotting_scripts/figures/optimisations/` has 56 and other times. **The report's run is not in the repository.** | none, see below |
| NTN 365 `tab:worker_scaling` | same script, writes `worker_scaling_table.tex` | Timing of the MATLAB simulator on 1 to 32 workers. The file in the repository has other values and stops at 8. **The report's run is not in the repository.** | none, see below |
| DIS 37 `tab:propagator` | `orbits/plot_delta_altitude_spread.m`, printed to the console and copied | Three propagators on a 56/4/2 Delta at 1000 km, 75 degrees. Columns are the printed `asc-desc`, `N-S` and `eq-spread`. The output is not stored. Tasks 7, 9 and geodetic. | `table-propagators` |

- The two timing tables measure MATLAB. Decision D2 drops those benchmarks, so the port cannot reproduce them;
  the report keeps its numbers as history, or they are replaced by timings of the new code. That is the user's choice.
- `tab:propagator` can be reproduced for its Kepler and SGP4 rows. The numerical row needs MATLAB's
  propagator, like the third curve of the two altitude figures.

## Text that names MATLAB, a toolbox or the propagator

These places must be reread once the port replaces the toolkit. Lines that only say "toolkit" are not listed.

### Paper, `main.tex`

| Line | What it says |
|---|---|
| 99 | acronym SGP4, defined but never used in the text |
| 192 | contribution: "open-source MATLAB toolkit built on the MATLAB Satellite Communications Toolbox" |
| 338 | "MATLAB and its Satellite Communications Toolbox can be used to propagate the satellites"; the only place that touches the propagator, without naming it |
| 417 | one second per evaluation, "comparable to the overhead of initialising a constellation object in MATLAB" |
| 445 | "distributed across workers using the Parallel Computing Toolbox"; also describes workers finishing smaller candidates, which decision D10 changes |
| 554, 709 | 16 parallel workers and the MATLAB run times |
| 675, 676 | "open-source MATLAB toolkit"; "built on the MATLAB Satellite Communications Toolbox" |
| 681 | caption of the block diagram: "Block diagram of the MATLAB toolkit" |
| 711 | conclusion: "open-source MATLAB toolkit", twice |
| 717 | acknowledgment: "open-source MATLAB toolkit" |
| 108, 110, 421, 424 | commented out. 421 and 424 say which stage used which two-body Keplerian propagator, the information a reviewer asked for |

Also `refs.bib` line 276 (`matlabSatComm`, cited at 192 and 676) and line 292 (`walker_sim`, whose link points
to release `v1.0.0`, the MATLAB version). `submission/` holds copies of both files. The unused draft
`global.tex` names MATLAB at 193 and 200. J2 precession at 622 and 629 is physics and stays.

### Report, `sections/`

| File | Lines |
|---|---|
| `titlepages.tex` | 35 (abstract: "open-source MATLAB toolkit") |
| `colophon.tex` | 6 (code generation in MATLAB) |
| `introduction.tex` | 16 |
| `problem_analysis.tex` | 47 (Satellite Communications Toolbox against STK and GMAT), 84 |
| `ntn_aspects.tex` | 7, 12 (caption of the block diagram), 87 (default exponent of the Phased Array System Toolbox), 125, 193 (caption: MATLAB P.618), 197, 321 (MATLAB P.618), 325, 329 (`AER()`), 336 and 340 to 342 (table against `aer()`), 359 (MATLAB P.618, 0.36 s per call), 364 and 367 (parallel workers, `constellation_simulator`), 387 (MATLAB profiling) |
| `discussion.tex` | 3 to 52 (section "Propagator"): the toolbox and its three propagators at 13, the calls at 15 to 19, figure text at 21 and 30, `WalkerDelta()` at 34, the table at 36 to 47, the choice of Kepler at 52. 54 to 59 (section "Ecosystem choice"): why MATLAB, toolbox limits, `walkerStar` |
| `conclusion.tex` | 12 |
| commented out | `titlepages.tex` 53; `introduction.tex` 48, 50, 53, 54, 59, 128, 142, 185, 198; `conclusion.tex` 35 |

Outside `sections/`: `wsw_abstract/abstract.tex` 38; `setup/preamble.tex` 54 (code listings set to MATLAB);
`bib/mybib.bib` 47 (`walker_sim`) and 346 (`matlabSatComm`, not cited in the report). `sections/paper.tex` embeds
`paper.pdf`, an earlier build of the paper (24 August 2026) with the same MATLAB wording.

The section "Propagator" describes how MATLAB's toolbox behaves. It stays true as an account of the thesis work, so
the author may prefer to keep it.

## MATLAB plotting code that no figure or table uses

| Script | What it draws |
|---|---|
| `beams/plot_beamgrid.m` | gain surface of a beam grid |
| `beams/plot_oneweb_beamgrid_example.m` | OneWeb beam grid |
| `iris2_europe_comparison/compare_iris2_europe.m` | IRIS2 coverage of Europe |
| `orbits/plot_frozen_eccentricity.m` | survey of frozen-orbit eccentricity |
| `orbits/plot_oneweb_tle_altitude.m` and `.py` | altitude of a OneWeb satellite from its two-line elements |
| `orbits/plot_orbit_asymmetry.m` | asymmetry of one orbit under several propagators |
| `orbits/plot_star_altitude_spread.m` | altitude spread of a Walker Star |
| `sweeps/summarize_sweep.m` | older duplicate of the tables of `plot_sweep_delta.m`; its layout is not the paper's |
| `ue_distribution/plot_elevation_histogram.m` | elevation histogram (note 6) |
| `/validators/analyse_low_snr.m` | what drives low SNR |
| `/validators/diagnose_coverage_gap.m` | gap search with the interactive viewer (note 5) |

Used only in part:

- `orbits/plot_delta_altitude_spread.m`: only its console table, none of its plots.
- `/validators/benchmark_simulator_speed.m`: only its two LaTeX tables, none of its plots.
- `/plot_simulation.m`: only `Global_Stats`, `Map_Mean_Sats`, `Elevation_distribution` and `Map_UE_Distribution`;
  not the maps of minimum satellites, coverage probability and mean throughput, nor the nadir-angle histogram.
