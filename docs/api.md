# The Python package on one page

What a user of `walkersim` calls, by task. Everything else is a detail. Lengths are in metres, times in seconds,
angles in degrees, unless a name says otherwise. `[ue, time]` is the order of an array's axes. A user is a "ue".
Names follow `docs/conventions.md`. `tests/test_api_document.py` checks that this page has the names and arguments
of the code, every command and every configuration.

```python
from walkersim.config import load_preset
from walkersim.simulate import simulate

result = simulate(load_preset("default_walker_star"))
result.summary["worst_coverage_pct"]
result.link.budget.SINR_dB  # [ue, time]
```

The same from the command line (`uv run walkersim ...` in a clone): `walkersim simulate | synthesize analytical | synthesize numerical | synthesize best-elevation |
synthesize regional | synthesize beyond-walker | synthesize ellipses | synthesize grid | synthesize table | synthesize designs | synthesize explain | synthesize nearest-miss | real-constellations | atmosphere | certify | figure | view | serve`, each with `--help`.
The commands that take orbit heights (`synthesize analytical | numerical | best-elevation | grid | explain`)
spell them `--orbit-height-km 1000`, `500 800 1200` or `500:10:1200`.

## Configuration

From `walkersim.config`. All classes are frozen; change a value with `dataclasses.replace`. A TOML file has the
same names.

| Name | What it is |
|---|---|
| `SimulationConfig` | one simulation: time, region, constellation, users, optional link, `propagator` (a name in `walkersim.propagation.PROPAGATORS`, by default `kepler`) and `earth_frame` (`equator_of_date`, `iau_2006`) |
| `ConstellationConfig` | kind (`delta`, `star`), `orbit_height_m`, inclination, `num_planes`, `sats_per_plane`, phasing (a delta only); `num_sats` follows. A star closes at the region's latitude nearest the equator, unless `seam_latitude_deg` or `seam_ratio` say otherwise |
| `UserConfig` | how users are placed: `kind` (a name in `walkersim.users.DISTRIBUTIONS`), the settings that this kind needs, and `excluded_boxes` without users |
| `ExcludedBox` | a latitude and a longitude range |
| `LinkConfig` | the downlink: frequency and bandwidth of the system (Hz), PFD target (dBW/m²/MHz), receiver gain and noise, `rx_antenna` (`flat_array` facing the zenith, or a `dish` that turns), losses, `interference` (`all_satellites`, `serving_satellite`, `none`), `BeamConfig` |
| `SmallestSearchConfig` | the main search: `kind` (`delta`, `star`, `both`), orbit heights (km), region, minimum elevation, `min_satellites_in_view` (1 by default); optional limits `max_num_planes` and `inclination_range_deg`; `test_with_sgp4` (false by default) for a test with SGP4 after the proof |
| `BestElevationConfig` | the search for the best elevation: `num_sats`, the most satellites it may use, and the fields of `SmallestSearchConfig` but for the minimum elevation, which is the answer |
| `SynthesisConfig` | a grid search: `verification` (`exact`, `sampled`), orbit heights (km; an `EvenlySpaced` or a list), region, `min_satellites_in_view` (1 by default: how many satellites every place must have at or above `min_elevation_deg` at once; more than 1 only with `exact`), ranges of planes, satellites and inclination, `min_num_sats`, `max_num_sats`, `seam_ratio` (of a star: several distances between its planes, as an `EvenlySpaced`), `stop_at_fewest_planes` (of the smallest size, only the fewest planes); for a sampled search also `propagator` (`kepler`, `sgp4`), `user_layout` (`spiral` by default), `moment_layout` (`random` by default: once in every `sample_time_s`, at a moment drawn from the seed; `even`: every `sample_time_s`, as the published paper did), `closer_look` (on by default: the last stage begins with a closer look at one repeat of the pattern), stages, number of start times, seed, `num_confirming_start_times` (the last stage only for the design that is shown, from so many start times) |
| `BackhaulConfig` | how a satellite must reach the ground network to serve, for a simulation or a search: `ground_stations` and, optionally, `inter_satellite_links`. Without one, every satellite serves |
| `GroundStationConfig` | name, place and minimum elevation (default 10 degrees) of a ground station |
| `InterSatelliteLinkConfig` | `topology` (`grid`, `grid_and_seam`, `all_in_view`), minimum altitude of the line of sight (default 80 km), optional longest link (m) and number of hops |
| `StageConfig` | one stage of a sampled search: users, duration, and the coverage it asks for (%); 100, the default, allows no gap |
| `DetailedStageConfig` | the last stage, sized by the certainty it must give |
| `EvenlySpaced` | `count` values from `first` to `last` |
| `load_config(path)` | read a TOML file |
| `load_stored_config(path)` (`walkersim.config.toml_files`) | the same for the `config.toml` of a grid search that was made: what a sampled one from an older version does not name is what that version did, not today's default |
| `save_config(config, path)` | write one |
| `load_preset(name)` | a configuration that comes with the package |
| `preset_names(config_class)` | the names of all presets, or of those that hold a `SimulationConfig` or a `SynthesisConfig` |
| `preset_path(name)` | the TOML file of a preset, to copy and change |
| `load_config_or_preset(name_or_path, config_class)` | what the commands do with their argument: a file if it ends in `.toml`, otherwise a preset. An error if it holds the other class |

A number outside the plausible range of its field, usually one in the wrong unit, raises a `ValueError` that says how it
was read and what was probably meant. The ranges are written beside the fields.

## Orbits and propagation

From `walkersim.propagation`.

| Name | What it does |
|---|---|
| `walker_delta_orbits(orbit_height_m, inclination_deg, num_planes, sats_per_plane, phasing)` | list of `CircularOrbit`, plane by plane |
| `walker_star_orbits(orbit_height_m, inclination_deg, num_planes, sats_per_plane, min_latitude_deg, min_elevation_deg)` | the same for a Star; the last two set its plane spacing, as in its design |
| `walker_star_orbits_with_seam(orbit_height_m, inclination_deg, num_planes, sats_per_plane, seam_ratio)` | a Star with a known spacing at the seam, as a share of the spacing between the other planes |
| `create_propagator(name, orbits, epoch, earth_frame)` | the propagator called `name` in `PROPAGATORS`, for orbits given in the axes called `earth_frame` in `EARTH_FRAMES` |
| `earth_frame_at(epoch, name)` | the Earth frame itself, for `_core.inertial_to_ecef(earth_frame, seconds_since_epoch)` |
| `sgp4_propagator_from_tle(lines, epoch)` | SGP4 for published satellites |
| `velocities_ecef(propagator, seconds_since_epoch)` | Earth-fixed velocities `[time, satellite, xyz]` in m/s, of any propagator |

A propagator has `num_sats` and `positions_ecef(seconds_since_epoch)`, Earth-fixed positions `[time, satellite, xyz]`
in m. How to add one: `docs/conventions.md`.

The inclination and nodes of an orbit are angles in the axes of an Earth frame:

- `equator_of_date`, the default: the Earth's own equator and axis at the epoch, about which it then turns at a constant
  rate. 90 degrees passes over the poles.
- `iau_2006`: axes fixed to the stars (GCRF, the equator and equinox of 2000), in which the Earth's axis moves by
  precession and nutation, 0.14 degrees until 2025.

From `walkersim.geodesy`.

| Name | What it does |
|---|---|
| `geodetic_to_ecef(latitude_deg, longitude_deg, height_m)` | WGS84 coordinates to positions `[..., xyz]` in m |
| `ecef_to_geodetic(positions_m)` | positions to latitude, longitude (degrees) and height (m) |

## Users

From `walkersim.users`. A distribution returns `Users`, with `latitude_deg` and `longitude_deg` `[ue]`. `DISTRIBUTIONS`
lists them by the name that `UserConfig` uses; how to add one is in `docs/conventions.md`. `DISTRIBUTIONS["random"].place((55, 84), (-180, 180), num_ues=500, seed=1)`
places users without a configuration. The package itself also calls these by name:

| Name | What it does |
|---|---|
| `equal_area_users(latitude_range_deg, longitude_range_deg, num_ues)` | a regular grid with the same area per user |
| `spiral_users(latitude_range_deg, longitude_range_deg, num_ues)` | the same area per user, and a latitude of its own for each: what sampled searches use |
| `random_users(latitude_range_deg, longitude_range_deg, num_ues, seed)` | uniformly random over the area |
| `place_users(config, latitude_range_deg, longitude_range_deg)` | the users that a `UserConfig` describes |

From `walkersim.users.population`, with the extra `population`.

| Name | What it does |
|---|---|
| `population_users(raster_path, latitude_range_deg, longitude_range_deg, people_per_ue, seed, excluded_boxes)` | users where people live, as `PopulationUsers` |

## Coverage

From `walkersim.coverage`.

| Name | What it does |
|---|---|
| `time_grid(duration_s, sample_time_s)` | the time steps, in s |
| `simulate_coverage(propagator, latitude_deg, longitude_deg, seconds_since_epoch, min_elevation_deg, num_threads, backhaul, device)` | `Coverage`: only counts, so any size fits in memory. `device="gpu"` counts on a GPU, with the same result (`docs/gpu.md`) |
| `find_first_gap(propagator, latitude_deg, longitude_deg, seconds_since_epoch, min_elevation_deg, num_threads, backhaul)` | the first `CoverageGap`, or None if every user is always covered; stops as soon as it has one |
| `simulate_service(propagator, latitude_deg, longitude_deg, seconds_since_epoch, min_elevation_deg, num_threads, backhaul)` | `ServiceHistory`: the serving satellite at every time |
| `Coverage` | coverage probability (%), smallest and mean number of visible satellites, uncovered time steps, number of gaps and time steps of the longest, all `[ue]`; `worst_coverage_pct` |
| `CoverageGap` | time step, ue, the elevation (degrees) of the satellite that stood highest there, and `num_in_view`: 0 if the user saw no satellite, else how many it saw, none of them with backhaul |
| `ServiceHistory` | `num_visible`, `serving_satellite` (or `NO_SATELLITE`), slant range (m), elevation and azimuth, all `[ue, time]` |

With a `backhaul`, only satellites that reach a ground station at that time can serve, and only they count as visible.

From `walkersim.gpu`, with the optional GPU part (`make gpu`).

| Name | What it does |
|---|---|
| `devices()` | the devices that `device` can name, each with `name`, `driver_version`, `is_gpu` and `has_double_precision` |

From `walkersim.backhaul`.

| Name | What it does |
|---|---|
| `create_backhaul(config, kind, orbits, num_planes)` | the `Backhaul` that the functions above take, from a `BackhaulConfig` |
| `possible_links(topology, kind, orbits, num_planes)` | the pairs of satellites that a topology lets link, `[link, 2]` |
| `existing_links(satellites_m, backhaul)` | those that exist at one moment, from Earth-fixed positions `[satellite, xyz]` in m |
| `satellites_with_backhaul(satellites_m, backhaul)` | whether each satellite reaches a ground station at that moment, `[satellite]` |

## Simulation

From `walkersim.simulate`.

| Name | What it does |
|---|---|
| `simulate(config, link_setup, store_service, num_threads, device)` | run a `SimulationConfig`, return a `SimulationResult`. `device` as in `simulate_coverage`, only for a run without link or stored service |
| `orbits_from_config(config)` | the orbits it uses |
| `propagator_from_config(config)` | the propagator it uses |
| `backhaul_from_config(config)` | the backhaul it uses, or None |
| `users_from_config(config)` | the users it uses |

## Results

From `walkersim.results`.

| Name | What it is |
|---|---|
| `SimulationResult` | `users`, `times_s`, `coverage`, `service`, `link`, and `summary` (a few numbers by name) |
| `LinkResult` | set-up, atmospheric loss, `signals`, `budget` and `throughput` of a run with a link |
| `save_run(result, config, folder, overwrite)` | write a run folder: `config.toml`, `result.h5`, `summary.json` |
| `load_run(folder)` | read it back as a `SavedRun` |

## Link

From `walkersim.link.setup`.

| Name | What it does |
|---|---|
| `link_setup(link, orbit_height_m, min_elevation_deg)` | `LinkSetup`: transmit gain (dBi), power and EIRP of the strongest beam (dBm), and the beam grid |

From `walkersim.link.beams`. Beams are fixed to the satellite: `u_center` is the direction cosine along its flight,
`v_center` the one across it. A user without a serving beam has `NO_BEAM`.

| Name | What it does |
|---|---|
| `hexagonal_beams(tx_gain_dBi, orbit_height_m, min_elevation_deg, target_PFD_dBW_m2_MHz, frequency_reuse_factor)` | the `BeamGrid` that tiles the footprint |
| `num_hexagonal_beams(tx_gain_dBi, orbit_height_m, min_elevation_deg)` | only the number of beams |
| `oneweb_beams()` | the 16 fan beams of a OneWeb satellite |

From `walkersim.link.kernels`. The three steps of the link budget, arrays `[ue, time]`.

| Name | What it does |
|---|---|
| `beam_signals(propagator, beam_grid, link, latitude_deg, longitude_deg, seconds_since_epoch, serving_satellite, num_threads)` | serving beam, its EIRP density towards the user and that of all interfering beams (dBm/Hz) |
| `link_budget(link, signals, slant_range_m, elevation_deg, atmospheric_loss_dB, sky_temperature_K)` | losses (dB), PFD, noise, SNR, SIR and SINR (dB) |
| `throughput(link, SINR_dB, serving_satellite, serving_beam)` | throughput (bit/s) and users per beam |

From `walkersim.link.p618`.

| Name | What it does |
|---|---|
| `load_table(path)` | read an ITU-R P.618 table as `AtmosphereTable`; `walkersim atmosphere` makes new ones |
| `atmospheric_loss(table, ue_latitude_deg, ue_longitude_deg, elevation_deg)` | attenuation (dB) and sky temperature (K), `[ue, time]` |

From `walkersim.geometry.orbit_drift`. What the turning, flattened Earth does to an orbit. Closed formulas, first order in J2 and J3.

| Name | What it does |
|---|---|
| `node_drift_deg_per_day(semi_major_axis_m, eccentricity, inclination_deg)` | how fast the orbital plane turns about the Earth's axis; negative is west |
| `apogee_drift_deg_per_day(semi_major_axis_m, eccentricity, inclination_deg)` | how fast an ellipse turns within its plane; zero at `CRITICAL_INCLINATION_deg` |
| `frozen_shift_m(inclination_deg)` | how much lower in the far north, and higher in the far south, a frozen orbit is than a circle (J3); not near 63.4 degrees |
| `shift_south_m(orbit_height_m, inclination_deg, days)` | the same for an orbit that began as a circle and is left alone |
| `track_shift_deg_per_turn(orbit_height_m, inclination_deg)` | how far west the ground track of a circular orbit moves with each turn |
| `turns_per_day_under_plane(orbit_height_m, inclination_deg)` | turns of the satellite while the Earth turns once under its plane; a whole number means that the track repeats |
| `day_under_plane_s(orbit_height_m, inclination_deg)` | how long that takes |
| `synchronous_semi_major_axis_m(turns_per_earth_rotation)` | where a satellite goes around this often per turn of the Earth; 1 is geostationary |
| `geostationary_elevation_deg(latitude_deg)` | how high a geostationary satellite stands at best |

Closed formulas are in `walkersim.geometry.satellite_view` (slant range, nadir angle, footprint, `ground_position_deg`),
`walkersim.link.pfd` (power for a PFD) and `walkersim.link.tx_gain` (gain, beamwidth, steering loss).

## Synthesis

From `walkersim.synthesis.analytical`. The street-of-coverage method. `plane_spacing` is `ellipsoidal` (default, never
leaves a gap), `spherical`, `spherical_geocentric` or `linearised` (the published paper); `docs/baseline.md` compares them.

| Name | What it does |
|---|---|
| `design_walker_star(orbit_height_m, min_latitude_deg, min_elevation_deg, inclination_deg, plane_spacing, min_sats_per_plane)` | the smallest `WalkerStarDesign` at one height, or None; its `orbits()` places it |
| `sweep_walker_star(orbit_heights_m, min_latitude_deg, min_elevation_deg, inclination_deg, plane_spacing)` | the same at many heights |

From `walkersim.exact_coverage.exact_check`: does one design cover a band of latitudes at all times?

| Name | What it does |
|---|---|
| `Design` | one Walker constellation |
| `ZoneRequirement` | the band of latitudes, the minimum elevation, and `min_satellites_in_view`, the number of satellites needed at once (1 by default, at most 20) |
| `check_exactly(design, zone, tolerance_deg)` | an `ExactVerdict`: `is_covered`, `has_gap`, the lowest margin (degrees), where and when. If k satellites are needed, it is the margin of the k-th highest, and a gap is a place and time with fewer than k in view |
| `find_gap(design, zone, tolerance_deg)` | the same, but it stops at the first gap: much faster for a design that has one |

`src/walkersim/config/exact_search.py` says when this applies.

A simulation has no `min_satellites_in_view`. Its coverage stays the share of the time with at least one satellite, because
one satellite serves the user. How many a user has at the worst moment is in `Coverage.min_visible_satellites`, so whether
sampled users always have k is `coverage.min_visible_satellites.min() >= k`. The pictures of a simulation are told k with
`--min-satellites-in-view K` (`walkersim figure run`, `walkersim view`; in Python, `ViewOptions.min_satellites_in_view`).

The main search: the fewest satellites, and what fewer planes cost. It goes through every layout and every value of the
open angles; there is no grid.

From `walkersim.synthesis.smallest.command`. On the command line: `walkersim synthesize numerical`.

| Name | What it does |
|---|---|
| `find_smallest(config, folder, num_threads, resume, max_minutes, side)` | search every height of a `SmallestSearchConfig`; returns a `SmallestSearchResult` with `smallest`, `answer_is` and, per height, `designs`: those that no other beats in both satellites and planes. After `max_minutes` it returns what is proven until then; the same call continues later. `side` ("south" or "both") says where the users of the simulations stand |
| `family_of(config, kind)` | the constellations that a configuration allows: what the minimum is the minimum of |

With `test_with_sgp4 = true`, or the option `--test-with-sgp4` of the command, constellations around the proven ones are then flown with
SGP4 at the orbit height of the smallest, and the answer is written to `sgp4/` in the folder of the search: `answer.json`, `design.toml` to simulate or
view, and `delta/` and `star/`, each an ordinary grid search. Nothing of it is proven but what the exact check says of the same design on circles
(`on_circles`). A search that is finished in the folder is not done again, only tested. `docs/server.md` has the rule for the grid and what it costs.

From `walkersim.synthesis.smallest.sgp4_answer`.

| Name | What it does |
|---|---|
| `read_sgp4_answer(folder)` | the `Sgp4Answer` in the folder of a search, or None: `design`, `compared_with_proof` (`as many`, `more`, `fewer`, `none`), `on_circles`, `grids`, `lowest_elevation_deg` (the lowest that the highest satellite was found to stand), and at how many places and moments the design was tested |

From `walkersim.synthesis.smallest.sgp4_grid`.

| Name | What it does |
|---|---|
| `grid_around(search, kind, fewer_than, side)` | the grid search with SGP4, a `SynthesisConfig`, around the designs of one kind of a `SmallestSearchResult` |

From `walkersim.synthesis.smallest.sgp4_test`.

| Name | What it does |
|---|---|
| `answer_with_sgp4(search, num_threads, side)` | search these grids, write the folder `sgp4/` and return the `Sgp4Answer`. `side` as for `find_smallest` |

From `walkersim.synthesis.smallest.result_files`.

| Name | What it does |
|---|---|
| `read_search(folder)` | read such a search again, also while it runs. `is_finished` of the result, of a height and of a kind says whether it is over; `searched_to` of a kind, up to how many satellites nothing covers. A file without one of these fields is an error, because it would be read as proven |
| `simulation_of(config, design, side)` | a day with one of its designs, as a `SimulationConfig`. `side` as for `find_smallest` |
| `zone_of(config)` | its region as a `ZoneRequirement` |

`smallest` may be shown as "the smallest" only if `answer_is` says so. A search and each of its heights have both, and `answer.json` in
the folder has them, also while the search runs. Only with `the smallest` may a page say "fewer are not enough"; an undecided smaller
layout makes it `enough, fewer undecided`. The constants are in `walkersim.synthesis.smallest.search_result`.

| Value of `answer_is` | Constant | What it means |
|---|---|---|
| `the smallest` | `THE_SMALLEST` | every smaller constellation of those searched has a gap |
| `enough, fewer undecided` | `FEWER_UNDECIDED` | every smaller constellation was searched, but for some layout among them it could not be decided |
| `smallest so far` | `SMALLEST_SO_FAR` | an orbit height or a kind is still to be searched, or was not searched far enough |
| `none found` | `NONE_FOUND` | the search is over, and nothing covers as far as it went |
| `none found, some undecided` | `NONE_FOUND_SOME_UNDECIDED` | the same, but a layout that could not be decided may cover |
| `none so far` | `NONE_SO_FAR` | nothing yet, and the search is not over |

Once a height `is_finished`, each of its `designs` has the fewest satellites, of all constellations searched, for its number of planes or
fewer, but for what is in `undecided`: the layouts that would be a line of the choice if they cover (`undecided_with_fewer_satellites`: those
smaller than `smallest`). Before that, each is only proven to cover. A `HeightResult` also has `complete_up_to`, the size up
to which no line of the choice is missing; `fewer_planes`, what is proven of each number of planes below that of the last design
(`never_cover`, `undecided`, `not_enough`); `fewer_planes_never_cover`, whether it is proven that nothing covers with fewer, at any number
of satellites; `every_line_is_fewest`; and `with_far_fewer_planes`, a design with at most 5 % more satellites than `smallest` and fewer
than half its planes. Whatever says "proven" is False without a design. A `KindResult` (`walkersim.synthesis.smallest.kind_result`) has
`undecided_layouts` and its own `complete_up_to`. Of the whole search, `has_room` says whether the margin of `smallest` is at least what
it costs if all satellites fly 7 km lower (an estimate, `lower_orbits.py`), `without_room` has every design for which it is not, and `elevation_with_room_deg` which minimum elevation to ask
for instead. In `designs.csv`,
`fewest_of_its_kind` is `proven` or `undecided`: whether each design has the fewest satellites of its kind for its number of planes or fewer.

From `walkersim.synthesis.smallest.search`: the pieces, for another question.

| Name | What it does |
|---|---|
| `FamilySearch` | the search of one family at one height after the other, highest first. `designs_at(orbit_height_m)` gives the designs one by one; `smallest_known` may be set after the first to the number of satellites that is enough in another family; `first_design_between(orbit_height_m, first_size, last_size, most_planes)` says whether any layout of these sizes covers |
| `with_larger_margin(zone, family, found)` | the same numbers of planes and satellites with better phasing and angles |

One region instead of a band, on a ground track that repeats (`docs/regional_designs.md`). On the command line:
`walkersim synthesize regional`.

From `walkersim.geometry.repeating_track`.

| Name | What it does |
|---|---|
| `RepeatingTrack` | a track that closes after so many `turns` in so many `days`. `orbit_height_m(inclination_deg, mean_motion)` is the height that takes, by default that of a circle, which all designs have; with the mean motion of published orbits it is the mean height of a real satellite, up to 7 km away. `num_distinct_tracks(num_planes, sats_per_plane, phasing)` on how many different tracks a Walker Delta flies |

From `walkersim.exact_coverage.region_check`.

| Name | What it does |
|---|---|
| `Region` | what must be covered: `latitude_range_deg`, `longitude_range_deg` and `min_elevation_deg` |
| `StackOfStrips` | the same for an outline: `strips`, a `Region` for each strip of latitude with longitudes of its own, from south to north. Every function below that takes a region takes either |
| `worst_point_of_region(orbits, track, region, sats_per_track, tolerance_deg, stop_at_gap)` | the place and phase of lowest margin, proven like `check_exactly`. `lower_bound >= 0` means that the region is always covered |

From `walkersim.synthesis.regional`.

| Name | What it does |
|---|---|
| `designs.RegionalWalker` | a Walker Delta at a place over the Earth; `worst_point(region)` checks it |
| `walker_search.search_walkers(track, region, bound, band)` | for each cell of 2 degrees of inclination, a design for a region with fewer satellites than the band's minimum at its height, or the proof that there is none |
| `share_bound.ShareBound(track, region)` | how few satellites could ever be enough |
| `irregular.search_irregular(track, region, inclination_deg)` | the older, weaker search for irregular designs: a dense Walker pattern with the satellites taken away that the region does not need; proven to cover, not proven to be the smallest |
| `cases.answer_case(track, region, with_irregular)` | all of this for one region and track |
| `outlines.outline(name, min_elevation_deg)` | a region of the tables by its land, as a `StackOfStrips` of half a degree |
| `smallest_of_track.smallest_for_band(track, region)` | the smallest Walker Delta that covers the whole band from the track, over all inclinations from 0 to 180 degrees |
| `savings.height_for_band_m(region, num_sats, from_height_m)` | how high the whole band can be served with so many satellites |
| `sgp4_flight.lowest_elevation_deg(design, region, day, in_other_hemisphere)` | the worst elevation found over a region on a day, flown with SGP4; also for the mirror image at the opposite latitudes |

Beyond one Walker shell (`docs/regional_beyond_walker.md`). On the command line: `walkersim synthesize beyond-walker`.

| Name | What it does |
|---|---|
| `exact_coverage.locked_shells.locked_partner_deg(shell, track)` | the inclination at which a shell on another track stays in step with a `TrackShell` |
| `exact_coverage.locked_shells.worst_point_of_shells(shells, region)` | the same proof for shells that are locked to each other |
| `exact_coverage.planes_in_step.margin_at_every_offset(shells, latitude_range_deg, min_elevation_deg)` | whether shells whose planes turn alike cover a band at every offset between their satellites |
| `irregular_search.search_on_track(track, region, inclinations_deg)`, `search_for_band(region, orbit_height_m, inclinations_deg)` | a search for irregular designs; its `with_sats(num_sats, seed)` gives a design that is proven to cover, or how deep the gap of the best try is |
| `split_band.cheapest_pair(parts, first_height_m, second_height_m)` | two Walker shells that slip in planes and in satellites share out a band: the cheapest pair, and a proven limit |
| `mixture_bound.mixture_bound(region, orbit_height_m)` | how few satellites could serve a band, with one inclination and with any mixture |

One region from orbits that linger over it: ellipses, geosynchronous and medium orbits whose ground track repeats
(`docs/regional_ellipses.md`). On the command line: `walkersim synthesize ellipses`.

From `walkersim.geometry.repeating_ellipse`.

| Name | What it does |
|---|---|
| `RepeatingEllipse` | an orbit by its `track`, `eccentricity`, `inclination_deg` and `argument_of_perigee_deg`, with its heights, `repeat_s` and `apogee_drift_deg_per_year` |
| `repeating_semi_major_axis_m(track, eccentricity, inclination_deg)` | the semi-major axis at which the track repeats, with the turning of the plane by the flattened Earth |
| `positions_over_earth_m(semi_major_axis_m, eccentricity, inclination_rad, argument_of_perigee_rad, node_longitude_rad, mean_anomaly_rad)` | Earth-fixed positions of satellites on ellipses |

From `walkersim.exact_coverage.ellipse_check`.

| Name | What it does |
|---|---|
| `EllipseConstellation` | satellites on ellipses of one shape, each with a node over the Earth and a mean anomaly |
| `regular_constellation(ellipse, layout, first_node_deg)` | the same from a `Layout` (`walkersim.exact_coverage.ellipse_pattern`): Walker's planes, satellites per plane and phasing |
| `lowest_elevation(constellation, region, tolerance_deg, stop_below_deg)` | how high a satellite always stands over the region: `proven_deg` holds for every place and moment |

From `walkersim.synthesis.regional_ellipses`.

| Name | What it does |
|---|---|
| `orbit_kinds.OrbitKind` | a track and what is open: `circle`, `still apogee` (63.43 or 116.57 degrees), `held apogee` (any inclination) |
| `fewest.fewest_satellites(kind, region, first_size, most_sats, still_open)` | the smallest regular constellation, and the smaller layouts that could not be decided |
| `none_covers.settle(track, layout, region, limits, most_boxes)` | an orbit that lets one layout serve, or the proof that there is none |
| `geostationary.fewest_geostationary(region)` | the smallest constellation of geostationary satellites, in closed form, or None if the region reaches too far from the equator |
| `cost.cost_of(constellation, region)` | distance, delay, loss, motion across the sky, and the share of the time a satellite serves |
| `integrated.fly(constellations, days, look_every_days, forces)` | the motion added up from the uneven gravity of the Earth, the Sun and the Moon, without corrections, as a `Flight` with `positions_ecef` |
| `flown.looks_of_a_year(propagator, constellation, region)` | how such a flight, or one with SGP4 (`flown.sgp4_of(constellation)`), serves the region through a year |
| `flown.left_alone(looks, min_elevation_deg)` | from that: the first gap, and when a satellite is lost |

From `walkersim.synthesis.smallest.best_angles`. One layout: planes, satellites per plane and phasing, with its angles open
(`walkersim.synthesis.smallest.layouts`).

| Name | What it does |
|---|---|
| `first_design(zone, orbit_height_m, layout)` | any choice of angles that covers, or the proof that there is none (`best` is None) |
| `best_design(zone, orbit_height_m, layout)` | the choice with the largest margin, to within the tolerance of the layout |

From `walkersim.synthesis.smallest.size_bound`.

| Name | What it does |
|---|---|
| `fewest_satellites(zone, orbit_height_m, inclination_range_deg)` | a number of satellites below which nothing covers |
| `planes_never_cover(zone, orbit_height_m, family, num_planes)` | whether so many planes leave a gap however many satellites they hold |

The same search asked the other way round: the highest elevation at which at most so many satellites always keep one.

From `walkersim.synthesis.best_elevation.command`. On the command line: `walkersim synthesize best-elevation`.

| Name | What it does |
|---|---|
| `find_best_elevation(config, folder, num_threads, resume, max_minutes, side)` | search every height of a `BestElevationConfig`, the greatest first; returns a `BestElevationResult` with `best` and, per height, `designs` (the best for each number of planes that raises the elevation), `none_reaches_deg(num_planes)` (the other side: proven to be out of reach) and `uses_all` (the best with exactly so many satellites; if there is none, `none_that_uses_all_reaches_deg` is 0 if that is proven, more if it could not be decided, and 90 as long as the height is not finished). `open_limits` are the numbers of planes for which the two sides are more than 0.01 degrees apart. `max_minutes` and `side` are as for `find_smallest`; of a stopped search, `is_finished` is False and `planes_settled` says up to how many planes the other side is proven; `is_answered` is True if only `uses_all` is still open |

From `walkersim.synthesis.best_elevation.search`: the pieces.

| Name | What it does |
|---|---|
| `best_elevations(zone, orbit_height_m, family, num_sats, map_in_order, uses_all, known, follow)` | the same for one family and one height, as an `ElevationAnswer`. The search begins at the minimum elevation of `zone`. `follow` is told what is proven as it goes, and `known` is such an answer to go on from |
| `rate(design, zone, margin_deg)` | a design that is known to cover with this margin, as a `RatedDesign` with the highest hundredth of a degree that the margin allows |

Of a height and of one kind's `ElevationAnswer`, `has_proven_best` says whether the two sides of the answer are 0.01 degrees apart. Of a
height, `is_proven_best(rated)` says the same of one line of `designs`, `lines_in_doubt` has those that may not be the best though
everything with as few planes is settled, `none_covers(num_planes)` says whether none with so few planes stays above the horizon,
`limit_with_fewer_planes` what is proven of fewer planes than all of them, `none_with_all_reaches_deg` what none with exactly so many
satellites reaches, and `why_no_answer` why there is no `best`. Whatever says "proven" is False without a design. These are in
`walkersim.synthesis.best_elevation.search_result`, and both the command and the website take what they say from there.

From `walkersim.synthesis.best_elevation.result_files`: `read_search(folder)` and `simulation_of(config, rated)`, as for the main search.

What no constellation does is true of those searched only, in both searches.

From `walkersim.synthesis.smallest.those_searched`:

| Name | What it does |
|---|---|
| `one_searched(config, satellites, degrees)` | the subject of such a sentence with every limit of the search: "constellation of those searched, with at most 3 orbital planes," |

From `walkersim.synthesis.gridsearch`: the grid search.

| Name | What it does |
|---|---|
| `gridsearch(config, orbit_height_m, stages, num_threads, candidates)` | search one height; the result has every candidate, why it was rejected, `passing`, the proven `margin_deg`, and a summary per number of satellites in `sizes`. `num_threads` is the number of processors; `stages` is for a sampled search |

From `walkersim.synthesis.explain`. On the command line: `walkersim synthesize explain FOLDER`.

| Name | What it does |
|---|---|
| `find_candidate(config, num_planes, sats_per_plane, inclination_deg, phasing, plane_spacing_deg)` | one design of a search |
| `constellation_of(config, orbit_height_m, candidate)` | its `ConstellationConfig`, for a simulation of your own |
| `simulation_of(config, orbit_height_m, candidate, rejection)` | for a design with a gap (`explain_design` returns it as a `Rejection`): the `SimulationConfig` in which the gap shows. After a sampled search, the users of the stage that found it, until the moment of the gap, or with even steps the whole stage; after an exact one or a closer look, one user at the place of the gap, at the start and at the time of the gap |

From `walkersim.synthesis.explanation`.

| Name | What it does |
|---|---|
| `explain_exactly(design, zone)` | where and when a `Design` leaves a user of a `ZoneRequirement` without a satellite, in words, and as a `Rejection`; or its proven margin |
| `explain_design(config, orbit_height_m, candidate)` | the same for a design of a grid search; or, sampled, that no gap was found |
| `count_start_times_passed(config, orbit_height_m, candidate, num_start_times)` | sampled: from how many start times the stages find no gap, without the closer look |

From `walkersim.synthesis.sweep`. On the command line: `walkersim synthesize grid`.

| Name | What it does |
|---|---|
| `sweep(config, folder, num_threads, resume, store_candidates)` | search every height of a `SynthesisConfig`, with files per height; continues where it stopped |

From `walkersim.synthesis.sweep_files`.

| Name | What it does |
|---|---|
| `read_sweep(folder)` | a `SweepResult`: per height (km) all passing designs of the smallest size, and `selected`, the one shown |
| `filter_performance(folder)` | candidates, samples and times (s) per stage, over all heights |

From `walkersim.plotting.stated_search`. On the command line: `walkersim synthesize designs DIR`, with `--smallest FILE` for the
smallest design of several searches.

| Name | What it does |
|---|---|
| `write_designs(search, side)` | write the design at each height as it is stated: the inclination is rounded only as far as the design still covers. `side` ("south" or "both", optional) says where the users of its simulation stand |
| `read_stated_designs(folder)` | read them again. A `StatedDesign` also says how many satellites it keeps in view, `min_satellites_in_view`, and how far apart the planes of a Star are if the search tried several distances, `plane_spacing_deg` |
| `smallest_of(designs)` | the one with the fewest satellites |

Which smaller design comes closest to covering? On the command line: `walkersim synthesize nearest-miss DIR`.

From `walkersim.plotting.nearest_miss`, for a search without a grid, by `best_elevations` with one satellite less:

| Name | What it does |
|---|---|
| `closest_design(zone, orbit_height_m, families, fewer_than)` | the `Design` with fewer satellites that guarantees the highest elevation |

From `walkersim.plotting.nearest_miss_search`, for grid searches:

| Name | What it does |
|---|---|
| `nearest_miss_of(configs, orbit_height_m, fewer_than)` | of all designs of these searches with fewer satellites, the one whose worst moment is the least bad, and its search. The worst moment is that of the k-th highest satellite, if the searches want k in view |

From `walkersim.synthesis.stored_designs`.

| Name | What it does |
|---|---|
| `stored_design(kind, orbit_height_km)` | the smallest Delta or Star found for the paper's region, 500 to 1200 km in steps of 10, as a `ConstellationConfig` |

From `walkersim.synthesis.stages`.

| Name | What it does |
|---|---|
| `stages_of(config)` | the three `Stage` settings of a sampled search, to change and pass to `gridsearch` |

## Real constellations

What published orbits say about shells, planes and drag: `docs/real_constellations.md`. On the command line: `walkersim
real-constellations DIR --output DIR`, for files that `tools/fetch_orbit_history.py` has downloaded. With `--only calculated`, the tables that
need none.

From `walkersim.orbit_history.element_sets`.

| Name | What it does |
|---|---|
| `read_celestrak_csv(path)` | `ElementSets`, from a file that CelesTrak gives with `FORMAT=csv`: satellite, day, mean motion and angles of every set; `orbit_height_m()` is the mean height |
| `mean_semi_major_axis_m(mean_motion_turns_per_day, eccentricity, inclination_deg)` | the semi-major axis that a published mean motion stands for |

From `walkersim.orbit_history.daily`.

| Name | What it does |
|---|---|
| `daily_elements(sets, days)` | `DailyElements`: all orbits at each midnight UTC, `[day, satellite]`. `sets` must be `in_order()` |
| `latest_elements(sets, day)` | the same at one moment, from the latest set of each satellite |

From `walkersim.orbit_history.shells`.

| Name | What it does |
|---|---|
| `find_shells(orbit_height_m, inclination_deg, least_sats)` | each `Shell` (height, inclination) that many satellites share at one moment |
| `on_station(daily, shell)` | on which days each satellite is in place in a shell, `[day, satellite]` |
| `planes_from_nodes(node_deg)` | the orbital plane of each satellite |

From `walkersim.orbit_history.in_step`.

| Name | What it does |
|---|---|
| `places_deg(angle_deg)` | the place of each satellite in the pattern, without the motion that all share, `[day, satellite]` |
| `moved_deg(place_deg, num_days)` | how far each has moved against the others within so many days |

From `walkersim.orbit_history.synchronising`. What it takes to keep unlike orbits in step, as closed formulas.

| Name | What it does |
|---|---|
| `matching_height_m(orbit_height_m, inclination_deg, other_inclination_deg)` | the height at which planes of another inclination turn as fast |
| `slip_deg_per_day(orbit_height_m, other_height_m, inclination_deg)` | how far a satellite at another height runs ahead each day |
| `height_beside_m(orbit_height_m, inclination_deg, other_inclination_deg, turns_ratio)` | the height at which a satellite of another inclination goes around as fast, or `turns_ratio` times as fast |
| `shell_in_step(orbit_height_m, inclination_deg, turns_ratio)` | height and inclination of the one shell that keeps step in both planes and satellites; with a ratio of 1, the shell itself |

From `walkersim.orbit_history.repeating_tracks`. What a place gains from satellites whose ground track repeats.

| Name | What it does |
|---|---|
| `RepeatingOrbit` | a circular orbit whose track closes after so many `days` and `turns`, at an `inclination_deg`; `orbit_height_m` is the mean height that takes, as published orbits count it |
| `time_in_view(track, latitude_deg, longitude_deg, min_elevation_deg)` | the share of the time that one satellite is in view, `[latitude, longitude]` |
| `longest_mean_over_width(share, width)` | the mean share of a region at the best longitude for it |

What all kinds of design for one region cost, side by side: `docs/regional.md`. Its figure is `walkersim figure regional-overview`; in Python,
`marks()` and `low_orbit_cost(orbit_height_km, min_elevation_deg)` from `walkersim.plotting.figures.regional_overview` give its numbers.

Which real satellites keep a ground track, and what real regional systems serve: `docs/real_regional_constellations.md`. On the command line, `walkersim
real-constellations DIR --only regional --output DIR`.

From `walkersim.orbit_history.payloads`.

| Name | What it does |
|---|---|
| `read_payloads(path)` | every `Payload` of the catalogue, by number |
| `read_payload_series(folder, payloads)` | the element sets of all of them through the year |

From `walkersim.orbit_history.track_hold`.

| Name | What it does |
|---|---|
| `track_history(sets)` | `TrackHistory` of one satellite: `turns_per_day`, and the longitude of its track at every set for a cycle of so many turns and days |
| `best_held_cycle(history, limits)` | the `HeldCycle` that it keeps best, with the `band_deg` it stayed in and the `chance` of that |
| `Limits` | what a track must keep to count as held; `allow(cycle)` decides |

From `walkersim.orbit_history.held_tracks`.

| Name | What it does |
|---|---|
| `track_satellites(sets, payloads)` | a `TrackedSatellite` for each payload, with `is_held`, `is_flown` and `state` |

From `walkersim.orbit_history.common_tracks`.

| Name | What it does |
|---|---|
| `common_tracks(today, payloads)` | a `CommonTrack` for each low group whose satellites share one short repeating track, from one element set each |

From `walkersim.orbit_history.service`. Ellipses and high orbits included.

| Name | What it does |
|---|---|
| `positions_ecef(sets, days)` | SGP4 positions of real satellites, one element set each, `[time, satellite, xyz]` |
| `service_over(positions_m, num_needed)` | `Service` on a grid of the whole Earth: lowest elevation over the time, mean number in view, distance |
| `unevenness(mean_in_view)` | how much the longitudes of each latitude differ |

## Figures

From `walkersim.plotting.save`.

| Name | What it does |
|---|---|
| `save_figure(figure, path, command, config, seed, notes)` | the only way to save a figure: a PNG, and a JSON file that says how it was made |

From `walkersim.plotting.viewer`.

| Name | What it does |
|---|---|
| `view_constellation(config, options, camera, users)` | a 3D window |
| `render_constellation(config, path, command, options, camera, users, notes)` | the same scene as a PNG |

Labels, titles and colours are in `walkersim.plotting.style`; `docs/plotting.md` has the rules. The figures of the
paper and the report are commands: `walkersim figure --list`.
