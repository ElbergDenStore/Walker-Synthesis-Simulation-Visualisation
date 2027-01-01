# Where the package differs from the MATLAB code

One row for each place where `walkersim`, as it runs by default, does something else than the MATLAB toolkit did: what
MATLAB did, what the package does, and what that does to results. The package does the correct thing and has no switch to
MATLAB's behaviour (decision D35 in `PLAN.md`). The tests in `tests/reference/` show that the kernels still give MATLAB's numbers
when they are handed MATLAB's inputs, which are in `matlab_inputs.py` and `matlab_link.py` there.
The MATLAB files named below are those of commit `235445d`.

What matters for the paper and the report is in [findings.md](findings.md). Not listed here: features that MATLAB did not have and that
change nothing unless they are asked for (ground stations and links between satellites, the dish antenna, the GPU).

| Section | |
|---|---|
| [Orbits and the Earth](#orbits-and-the-earth) | axes, rotation, SGP4 |
| [Walker Star](#walker-star) | formula and placing of the planes |
| [Search for the smallest constellation](#search-for-the-smallest-constellation) | acceptance, order, stored results |
| [Users](#users) | grids, random users, population |
| [Link](#link) | beams, band, interference, power, P.618 |
| [Simulation and data](#simulation-and-data) | time grid, precision, defaults |
| [How the link effects were measured](#how-the-link-effects-were-measured) | and how to repeat it |

## Orbits and the Earth

| MATLAB | Package | Effect on results |
|---|---|---|
| The toolbox reads inclination and nodes in the celestial frame, whose axis is that of the year 2000. | They count from the Earth's own equator and axis at the start time (`equator_of_date`, D39). `earth_frame = "iau_2006"` is the toolbox's reading. | In June 2025 the axes are 0.142° apart: a "polar" orbit of the toolbox misses the pole by up to that much, satellites are up to 18 km apart at 1000 km, and results change with the calendar year. The smallest Delta has another size at 9 of 71 heights (`data/certificate/corrected_counts.csv`). The motion of the axis after the start is left out: about 40 m in the 16.4 days of the longest search stage. |
| `fast_walker_ecef.m` turns the Earth about its own axis too, by the linear part of the sidereal-time formula of 1982 at the epoch and then by 7.2921150e-5 rad/s, 8.5e-12 rad/s less than the formula's own rate. | The Earth rotation angle at the epoch, and the rate that belongs to it, 7.292115146706979e-5 rad/s. | All nodes lie 0.326° (42 km at 1000 km) further east, the same for every satellite. Coverage of a band of latitudes does not depend on that. In MATLAB the same instant counted from epochs one day apart differs by 5.5 m. |
| With SGP4, the toolbox places the perigee of a circular orbit where rounding leaves it: at the satellite for about two thirds of the satellites, a quarter or half an orbit away for the rest. | Always at the satellite (D27). | Up to 30 m along the track against the toolbox. |
| A third propagator, numerical. | Kepler and SGP4 only (D5). | The report's propagator table and its two altitude figures lose one row and one curve each. |
| The polar Earth radius is typed as 6356752.3142 m. | The WGS84 value, equatorial radius times (1 - flattening). | A Walker Star satellite moves by 0.15 mm. |

## Walker Star

| MATLAB | Package | Effect on results |
|---|---|---|
| `calculate_walker_star.m` treats the parallel as a straight line when it turns street widths into plane spacings, and takes the user's footprint for a circle around the geodetic latitude. | Exact spherical spacing for a circle that fits inside the footprint on the ellipsoid (`plane_spacing = "ellipsoidal"`); the published formula is `"linearised"`. | Fewer satellites at 14 of 71 heights, by 1 to 6: 48 instead of 52 at 1200 km, 64 instead of 65 at 1000 km ([baseline.md](baseline.md)). |
| The search for the number of satellites per plane starts one too high (`ceil(pi/lambda_max) + 1`). | Every number is tried. | MATLAB misses a smaller design in 8 of the 497 exported cases. One is in the paper: 85 satellites (5 x 17) at 820 km, where its own equations allow 84 (6 x 14). |
| For an inclined Star, `calculate_walker_star.m` subtracts the drift of the tracks from the seam, but `generate_walker_star_scenario.m` and `fast_walker_ecef.m` place the planes as if there were none. | One seam ratio, that of the design, which counts the drift at the latitude where the streets part fastest. | At 1000 km and 87° the seam was 25.5° wide where at most 18.5° close; the 65 satellites had holes of 0.38° radius. Now it is 18.2°, without a hole. In the polar Stars of the paper the seam changes by up to 0.2°. |
| An inclination above 90° gives the drift the wrong sign. | A retrograde orbit is treated as the mirror image it is. | 98° gave 48 satellites at 1200 km where 82° gives 60. No stored result uses it. |
| `Constellation_simulator.m` closes the seam at `min(Lat_range_deg)`: the polar edge of a southern region, and -90 for the whole Earth. Scripts that never set the range get latitude 0. | The latitude of the region nearest the equator, 0 if it spans the equator. `seam_latitude_deg` or `seam_ratio` replace it. | None on the presets, which are northern. In `run_constellation_simulation_example.m` and four other scripts that never set the range, the planes stand 38.77° apart instead of 38.66°. |
| `compare_constellation_population_coverage.m` sets the range to -89 to 89, so the global Star's planes are spaced for -89°. | 0°, for which that Star is designed. | Mean satellites in view move by up to 0.010 in the toolbox's axes (0.03 with the package's axes as well). |
| Near the pole the number of planes can reach zero or below. | At least one plane. | No stored result is affected. |
| A one-plane Star without a continuous street computes its node as 0 times infinity. | The node is at 0. | Only one-plane Stars. |

## Search for the smallest constellation

The search decides coverage exactly (decisions D40 to D42 in `PLAN.md`): `verification = "exact"` in its configuration. Where that does
not apply, `verification = "sampled"` simulates users in stages, as MATLAB did.

| MATLAB | Package | Effect on results |
|---|---|---|
| Three stages accept a candidate whose worst user is covered at least 99, 99.9 and above 99.999 % of the time, from one random start time. A candidate that was seen to leave a user without a satellite can go on. | A candidate is accepted if the exact check proves that it covers, and rejected at the first gap met. In a sampled search it is rejected at its first uncovered sample, and accepted if it has none in three stages from three start times (D36). `configs/delta_sweep_coverage_threshold.toml` has the paper's rule. | With the paper's rule and another seed, the package finds the published size at 70 of 71 heights (11 minutes on two threads), and 120 instead of 110 satellites at 640 km. The published designs have gaps at 38 heights, and the corrected size differs at 17 ([certificate.md](certificate.md)). |
| The last stage looks for gaps with 2146 users on 22 common parallels. | The exact check has no users: it covers every place. In a sampled search each user stands on a latitude of its own (D41). `user_layout = "equal_area"` is the old grid. | The main reason why the 38 gaps were not found: at 20 of the 38 heights no parallel lies in the band of the gap (`data/certificate/false_acceptance.csv`). |
| Stage 1 propagates with `fast_walker_ecef.m`, about the Earth's own axis; stages 2 and 3 with the toolbox, about the axis of the year 2000. | One frame for all stages. Stage settings are data, so MATLAB's can be repeated (`stages_of` in `stages.py`). | 2.4 to 4.6 % of the visibility samples of stage 1 differ ([reference_data.md](reference_data.md), `simulator_geometry.mat`). |
| A stage looks every 660 s. | In a sampled search it looks at a random moment in every 660 s, drawn from the seed, and the last stage begins with a closer look at one repeat of the satellites' pattern (D66). `moment_layout = "even"` has the old moments. A stage with a coverage threshold has no closer look. | Even steps can keep time with the pattern: with SGP4, three designs of 110 satellites with a gap of 0.4 to 0.7° passed from all of 20 start times, and now from none. Of 121 Deltas with a shallow gap that had passed the short stages, 41 passed the last one; now 1 (`tools/known_gaps.py`). No stored result was made in the new way. |
| Stage 1 has 17 time steps (3 h at 660 s, no stop time). | The same 17. Stages 2 and 3 have only whole steps too, so stage 2 has 273 instead of 274. | Sampled searches only. |
| The start time is random and not recorded. | Drawn from the recorded seed and the candidate's number (D11). | Runs can be repeated, on any number of threads. |
| Costlier candidates are evaluated ahead of time and cancelled later. | One satellite count after the other (D10). | Stage counts and times differ from the paper's Table 3 ([findings.md](findings.md#a-what-must-change-in-the-paper), 10); the smallest size does not. |
| Of the designs of the smallest size, the sweep stores the one that a worker finished first. | It stores all of them, each with its proven margin, and shows the one with the largest (D42). A sampled search shows the fewest planes in a tolerant band of inclinations (D33). | Same size, but other planes, phasing or inclination in tables and figures. |
| A height starts at the smallest size of the height above. | A Walker Delta with a gap at a greater height is not tried again at a lower one, whatever its size: the satellites pass through the same directions, nearer to the Earth. Stars and SGP4 orbits are searched completely. | Fewer candidates; no other result. |
| The remaining candidates of a dead parallel worker are skipped with only a printed message, which can hide the optimum. | An error in a candidate ends the search. | None known on stored results. |
| If nothing passes at a height, the sweep crashes. | The height is stored without a design, and the sweep goes on. | None on stored results. |
| A sweep that is resumed takes its settings from the script, also other ones. | A folder continues only with an equal configuration. | None on stored results. |

## Users

| MATLAB | Package | Effect on results |
|---|---|---|
| `generate_equal_area_ues.m` puts the first and the last user of a row at the same place when the box goes round the whole Earth. | The users of a closed row are evenly spaced. | One user per row was counted twice: 7 of 200, 14 of 800 and 22 of 2146 in the search stages. |
| `generate_random_ues.m` samples values of the latitude grid and uses them as indices, so it stops with an error for most boxes. Nothing calls it. | Uniform random points over the area. | None on existing results. |
| `generate_population_ues.m` removes everybody west of 55° W (75° W above 75° N) as "Canada", whatever the region. | Nobody is removed unless the configuration names `excluded_boxes`. No preset does. The report's population figures exclude Canada with a border in Baffin Bay (55° W up to 70° N, 60° W up to 75° N). | The west coast of Greenland from 70° to 75° N, west of 55° W, keeps its users in those figures. Not measured: it needs the WorldPop raster. |
| It moves users by up to 0.006° from the centre of a cell 0.0083° wide. | Uniform within the cell, whatever its size. | Users no longer stand up to 0.0018° (200 m) outside their cell. |
| A box without area returns points; a positive no-data value counts as people. | An error; counted as nobody. | None on stored results. |

## Link

The effects were measured on 31 December 2026 with the package's present orbits and seam. "Ku and Ka" are the runs at 12 and
20 GHz, "2.2 GHz" the one for handheld users; all have reuse factor 3. Each number is the step from the row before to this one.

| MATLAB | Package | Effect on results |
|---|---|---|
| `default_config.m` hands the EIRP density (about -4 dBm/Hz) to `calculate_hexagonal_beams.m`, which expects the PFD target (-115 dBW/m²/MHz). `plot_interference.m`, `compare_ue_distribution.m` and `plot_star_vs_delta_comparison.m` make the same call. | The PFD target is passed. | Beams were 111 dB too strong: mean SNR 120 dB instead of 9 (Ku), 119 instead of 8 (Ka), 102 instead of -9 (2.2 GHz), so the SINR was the SIR. With beams at the target the mean throughput is 30, 37 and 95 % lower. |
| Beam coordinates come from the azimuth at the user, so the beam pattern turns with each user's meridian. | Beams are fixed to the satellite: u along its flight (inertial velocity), v across it, down to the Earth's centre. | Which users share a beam: 0 cells instead of 35 of 18 000 in the example run, 602 instead of 1503 of 180 500 in the Star preset. Mean SIR changes by at most 0.1 dB. |
| Interference counts the 15 nearest co-channel beams of the serving satellite. | Every co-channel beam of every satellite above the user's horizon, each with its own distance and pattern, and with the pattern of the user's antenna, which points at the serving satellite. `interference` can restrict it to the serving satellite. | All beams of the serving satellite: mean SIR 1.4 dB lower at 2.2 GHz, 1.7 to 1.8 dB in Ku and Ka. The other satellites: 6.2 to 6.3 dB more at 2.2 GHz, where the antenna has 3 dBi. In Ku and Ka they are suppressed (0.03 dB), except when two satellites stand close together in the sky: the lowest SIR of the example run falls from 4.5 to -4.9 dB. |
| Every beam transmits the whole band at any reuse factor. | `bandwidth_Hz` is the band of the system; a beam has one channel of it, for its throughput and for its power. | At reuse 3 a third of the throughput and 4.77 dB less power per beam. SNR, SIR and SINR do not change. |
| Beam centres up to one beam radius outside the footprint get the EIRP for the distance to their own centre. Where that centre misses the Earth, the slant range is the root of a negative number and the EIRP is complex. | The same reach, because without it users at the edge would be outside every beam. No beam is centred beyond the horizon, and one beyond the footprint gets only the EIRP that the edge needs. | The strongest beam at 1000 km and 12 GHz has 0.8 dB less EIRP; at 500 km and 2.2 GHz it has 6.7 dB less, and 24 of 151 beams are gone. At low minimum elevations the outermost users get the next beam: at 38.5 dBi and 1000 km up to 3.7 dB below its centre at 10° and 8.4 dB at 0°, instead of 3. |
| Closed formulas of the set-up (slant range, nadir angle, gain, power, beam grid) use a sphere of 6371 km, while orbit heights count from 6378.137 km. | The equatorial radius everywhere. | At 1000 km the gain changes by 0.0001 dB. |
| Boltzmann's constant is rounded to 1.38e-23. | The exact value, 1.380649e-23. | 0.002 dB more noise. The last three rows together move the mean SNR by at most 0.01 dB. The mean SIR rises by 0.02 to 0.04 dB in Ku and Ka and by 0.3 dB at 2.2 GHz. |
| The maximum EIRP is the power that makes up for the steering loss at the edge, plus the gain without that loss, so it counts the loss twice. | `max_EIRP_dBm` is the EIRP of the strongest beam and `max_tx_power_dBm` the power of the beam that needs the most, both over the band of one beam. | 3.5 dB less EIRP density at 1000 km. Reported only: the link budget takes its powers from the beams. Until June 2026 MATLAB gave this EIRP to every beam, which is how the report's throughput figures were made ([findings.md](findings.md#c-what-changes-in-the-report), 13). |
| With a reuse factor other than 1, 3 or 4, channels are dealt out by beam number. | By position, for every number a hexagonal grid allows (1, 3, 4, 7, 9, 12, ...); any other number is an error. | None for 1, 3 and 4. With 7, the mean SIR of the example run is 13.9 dB instead of 10.9, and the lowest 8.0 dB instead of -1.6 (serving satellite only). |
| A direction outside the unit circle (u² + v² >= 1) as a beam centre gets about +235 dB. | There is no such beam. | Only for very low orbits or very small arrays, for example 300 km at 28 dBi. Read from the code. |
| The reported PFD subtracts `10*log10(1e6)` instead of adding it. | Correct sign. | It was 120 dB too low. SNR, SINR and throughput do not use it. |
| Interference is never below 2^-52 mW/Hz, and without interference there is no SIR (NaN). | No lower limit; without interference the SIR is infinite. | None on SINR or throughput. |
| The P.618 lookup searches `functions/link_budget/data`, which does not exist. Without a file it uses a flat loss, with a warning. `plot_star_vs_delta_comparison.m` asks for P.618 and so most likely ran on the flat 1 dB. | A missing table is an error. | None on the report: the maps made by that script show satellites in view, not the link. |
| If one user lies more than 0.1° outside the P.618 table, every user of the batch gets the flat loss, with a warning. The tables end at 32.83° E, the region at 33.5° E. | Up to one grid step outside, a user gets the nearest edge value, with a logged warning; further out is an error. | Runs over the whole region used the flat loss for the batches with such a user. Read from the code, not run. |
| `generate_p618_lookup_table.m` stops its grid short of the region's upper limits, searches neighbouring points where the ITU maps have holes, and saves to `functions/functions/data`. | Generated grids reach the upper limits, a table with a hole is refused, and the caller names the file. | New tables cover the whole region. |
| The stored tables follow the older ITU editions (P.618-13, P.676-12, P.840-8). | The same tables, until the author chooses; new ones can be generated for either edition. | The current editions give about 30 % less loss over the Arctic region ([p618_comparison.md](p618_comparison.md)). |

**All together**, MATLAB's link model with beams at the PFD target against the package:

| Run | Mean SNR (dB) | Mean SIR (dB) | Mean SINR (dB) | Mean throughput (Mbit/s) | 10th percentile (Mbit/s) |
|---|---|---|---|---|---|
| `configs/walker_star_ku_example.toml`, 250 MHz | -0.99 → -1.00 | 8.60 → 6.85 | -1.48 → -1.73 | 77.5 → 24.5 | 49.1 → 16.1 |
| `configs/walker_star_ka_12h.toml`, 50 MHz | 7.64 → 7.62 | 8.66 → 6.87 | 5.02 → 4.09 | 44.7 → 13.0 | 36.2 → 11.2 |
| `configs/walker_delta_fr1.toml`, 180 kHz | -9.36 → -9.39 | 8.25 → 0.87 | -9.45 → -9.82 | 0.0108 → 0.0033 | 0.0060 → 0.0018 |
| preset `default_walker_delta`, Ku, 50 MHz | 8.93 → 8.90 | 8.64 → 6.95 | 5.66 → 4.64 | 48.5 → 14.0 | 40.3 → 12.4 |
| preset `default_walker_star`, Ku, 50 MHz | 9.10 → 9.08 | 8.59 → 6.85 | 5.73 → 4.67 | 49.0 → 14.1 | 40.9 → 12.5 |

Which reuse factor is better now depends on the noise. In the first run, with an SNR near -1 dB, MATLAB's model gives 78 Mbit/s at reuse 3 and
46 at reuse 1, the package 25 and 41. In the preset `default_walker_delta`, with an SNR near 9 dB, the package gives 14.0 and 12.9.

## Simulation and data

| MATLAB | Package | Effect on results |
|---|---|---|
| Two time grids: when the duration is not a whole number of samples, the toolbox backend adds the stop time as a last, shorter step and the fast one does not. | The steps are 0, dt, 2 dt, ..., and the stop time is one only if it falls on that grid. | The example run (2 h 59 min 59 s) has 180 steps instead of the toolbox's 181. |
| Positions of satellites and users in single precision. | Double (D8). | Satellites within about 0.001° of the elevation limit can fall on the other side: at most 1e-5 of the visibility cells. Levels differ by up to 6e-4 dB and throughput by up to 8e-5, except in one cell of each of two Ka runs (1.12e-3 dB, 1.06e-4; D28). |
| When two satellites are equally far from a user, rounding decides which one serves. | The same, with other rounding. | One cell of 4140 in the exported Walker Star runs of `default_config.m`. |
| Without a link the simulator returns the matrix of visible satellites. | Only counts per user, unless `store_service` is set (D9). | None on the summary. |
| Only the coverage probability is reported. | Also the number of gaps and the longest one, per user and in the summary (`max_num_gaps`, `longest_gap_s`). | None on existing numbers. |
| `default_config.m` takes the stored design nearest in height without saying so, and only 1030 km is stored. | `stored_design(kind, orbit_height_km)` returns the design of the package's own sweep for that height, and an error if there is none. The link presets fly designs for 1000 km. | The default Delta at 1000 km had 75.64° inclination, which leaves gaps there: 4 x 14 covers from 76.18° to 77.18°. The preset has 76.91°. |

## How the link effects were measured

Each configuration was run with MATLAB's link model, plane spacing and Earth rotation, then with one of them after the other replaced by the
package's. This repeats the first and the last step, and the report's throughput figure. Run it from the root of the repository, with
`PYTHONPATH=. uv run python FILE`:

```python
from dataclasses import replace
from unittest.mock import patch

import numpy as np

from tests.reference import matlab_inputs, matlab_link
from walkersim.config import load_config
from walkersim.plotting.figures.report_runs import star_config
from walkersim.simulate import simulate


def as_matlab(config, seam_latitude_deg, equal_EIRP=False):
    """Run a configuration with MATLAB's link model, plane spacing and Earth rotation."""
    orbit = config.constellation.orbit_height_m, config.min_elevation_deg
    setup = matlab_link.link_setup_of_matlab(config.link, *orbit)
    if equal_EIRP:  # what the report's figures were made with
        every_beam = np.full(setup.beam_grid.num_beams, setup.max_EIRP_density_dBm_Hz)
        setup = replace(setup, beam_grid=replace(setup.beam_grid, EIRP_density_dBm_Hz=every_beam))
    config = matlab_inputs.with_matlab_seam(config, seam_latitude_deg)
    with patch("walkersim.simulate.create_propagator", matlab_inputs.create_propagator):
        return matlab_link.simulate_as_matlab(config, setup).summary


example = load_config("configs/walker_star_ku_example.toml")
print(as_matlab(example, 0.0)["mean_throughput_bit_s"])  # 77.52e6
print(simulate(example).summary["mean_throughput_bit_s"])  # 24.51e6

report = star_config()  # 18 332 users; needs 1.6 GB
toolbox = replace(report, earth_frame="iau_2006")
with patch("walkersim.simulate.time_grid", matlab_inputs.time_grid):  # which ends with the stop time
    print(as_matlab(toolbox, 0.0, equal_EIRP=True)["mean_throughput_bit_s"])  # 59.30e6, as in the report
print(simulate(report).summary["mean_throughput_bit_s"])  # 8.82e6
```
