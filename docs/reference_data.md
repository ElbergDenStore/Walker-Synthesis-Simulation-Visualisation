# Reference data

The MATLAB numbers the port is checked against, and the data files converted from MATLAB.

`export_matlab_reference.m` ran the MATLAB engine once (R2026b Update 4, 30 December 2026) and wrote one file
per section. The files in `tests/reference/data/` are those results, converted from MATLAB's `.mat` format to HDF5
with every bit kept. This page describes each file: what was run, what every variable means, and what to watch for.

## The files

| In `tests/reference/data/` | What it is |
|---|---|
| `*.h5` | the numbers, 14.7 MB in all |
| `export_matlab_reference.txt` | the MATLAB script that made them, as it ran. Read it to see which inputs a number belongs to. It is a record: nothing here runs it. |
| `export_log.txt` | MATLAB's log of the export, with the failed attempts |

- **Origin.** The attributes of each file say which file it was converted from, at which commit of this repository
  (`source_commit`, which also has the MATLAB code that was run), which function of the script wrote it, the
  MATLAB release and the time on the clock of that machine (UTC+1 in December).
- **Format.** HDF5, because the package's own results and the P.618 tables use it too, and any HDF5 viewer opens it. A
  struct is a group, a list is a group whose items are named `0`, `1`, ..., everything else is a dataset. Arrays
  are compressed without loss.
- **They do not change.** Every later version of the code is compared with them.

## Loading a file

In a test under `tests/reference/`, use the fixture. It skips the test with `no reference: <file>` when
the file is absent.

```python
def test_positions(matlab_reference):
    propagation = matlab_reference("propagation")
    positions = propagation.epochs[0].delta_fast_ecef  # [xyz, satellite, time]
```

Outside tests, import `load_matlab_reference` from `tests.reference.matlab_reference`; it raises
`FileNotFoundError` instead. `tools/compare_p618_sources.py` shows how.

What MATLAB's types became:

| MATLAB | Python |
|---|---|
| struct | object with attributes |
| struct array, cell row or column | list |
| cell matrix | list of rows |
| char | `str` |
| 1 x 1 number or logical | `float`, `int` or `bool` |
| row or column vector | 1-D array |
| anything larger | array with the same axes |

- **Axes keep MATLAB's order.** The loader never transposes. Positions are `[xyz, satellite, time]`, while
  the package uses `[time, satellite, xyz]`: convert with `positions.transpose(2, 1, 0)`.
- **Arrays are column-major in memory.** Code that needs C order must call `np.ascontiguousarray`.
- **Numbers are doubles unless a table says otherwise**, counts included: `Num_planes` is `4.0`.
- **Indices start at 1** (`SatID`, `serving_beam_idx`, `neighbor_idx`).
- **A list of one element does not look like a list.** MATLAB cannot tell a scalar from a one-element
  vector, so `ue_grids.grids[10].lats` (one UE) is a `float`. Use `np.atleast_1d` where that can happen.
- **Arrays are read-only**, because all tests share one loaded copy.

## Conventions in all files

- Times ending in `_posix`, `StartTime`, `StopTime` and `generated_utc` are seconds since 1970-01-01 UTC.
- Latitudes and longitudes are in degrees. UE positions are WGS84 geodetic at height 0.
- Orbit heights are above 6378.137 km.
- Satellites are ordered plane by plane: satellite `s` of plane `p` (both from 0) has index
  `p * sats_per_plane + s`.
- "Fast" results come from `fast_walker_ecef.m`, a circular two-body orbit with a simple sidereal-time
  rotation. "Toolbox" results come from the Satellite Communications Toolbox.

`Cfg` is the configuration passed to the simulator. Fields that occur in several files:

| Field | Unit | Meaning |
|---|---|---|
| `Orbit_height` | m | orbit height |
| `Inclination` | degrees | |
| `Num_planes`, `Sats_per_plane`, `Total_sats` | | constellation size |
| `Phasing` | | Walker phasing factor; ignored for a Walker Star, which uses a half-spacing stagger |
| `WalkerStar` | | true for Star, false for Delta |
| `Min_elevation_UE` | degrees | minimum elevation |
| `Lat_range_deg` | degrees | region; its lower limit sets the seam spacing of a Walker Star |
| `SampleTime`, `StartTime`, `StopTime` | s | time grid |
| `Flat_UE_array.Lats`, `.Lons` | degrees | UE positions |
| `RU` | | resource utilisation of the interfering beams, 0 to 1 |
| `FRF` | | frequency reuse factor |
| `Use_P618`, `Simple_Atmospheric_Loss_dB` | dB | P.618 table, or this fixed loss with a 290 K antenna |
| `Target_PFD_MHz` | dBW/m²/MHz | PFD target |
| `Share_bandwidth` | | UEs in one beam of one satellite split its bandwidth |
| `Modified_shannon` | | 0.56 x log2(1 + SINR / 2 dB) instead of log2(1 + SINR) |
| `DL.f`, `DL.B` | Hz | carrier frequency and bandwidth |
| `DL.G_tx`, `DL.G_rx`, `DL.NF` | dBi, dBi, dB | antenna gains and receiver noise figure |

A `BeamGrid` struct describes the beams of one satellite. `u` and `v` are direction cosines seen from the
satellite, with nadir at (0, 0).

| Field | Shape | Unit | Meaning |
|---|---|---|---|
| `num_beams` | | | number of beams |
| `u_center`, `v_center` | beam | | beam centres |
| `BeamCenter_EIRP_dBmHz` | beam | dBm/Hz | EIRP density at the beam centre |
| `neighbor_idx` | beam, 15 (OneWeb: 2) | | co-channel beams, nearest first; NaN fills missing ones |
| `Nu`, `Nv` | | | array elements along u and v |
| `Element_gain`, `Max_gain` | | dBi | gain of one element, and of the array |
| `Cos_exponent` | | | exponent of the element pattern |
| `OneWeb` | | | true if the elements are tilted towards the beam centre |

## environment.h5

The MATLAB installation. No calculation.

| Variable | Meaning |
|---|---|
| `matlab_version`, `computer` | release and platform |
| `product_names`, `product_versions` | lists of 8 installed products |
| `exported_utc` | time of this section, as text |

Caveat: it was written in the first of four export runs. `export_log.txt` shows that `lla2ecef` was
missing in the second and available in the third, so the **Aerospace Toolbox** was used but is not listed.

## analytical_star.h5

`calculate_walker_star.m` (street of coverage) for 8 cases at 500 to 1200 km in steps of 10 km.

| Variable | Shape | Unit | Meaning |
|---|---|---|---|
| `heights_km` | 71 | km | orbit heights |
| `cases_min_latitude_min_elevation_inclination` | 8, 3 | degrees | one case per row, columns as named |
| `planes`, `sats_per_plane`, `total_sats` | case 8, height 71 | | smallest Walker Star |
| `total_sats_default_inclination` | 71 | | case 1 without the inclination argument (90 degrees) |

Caveat: the last case has its inclination (55) below its latitude (60) and returns `Inf`, `0`, `Inf`.

## ue_grids.h5

`generate_equal_area_ues.m` for 11 boxes. `grids` is a list with, for each box:

| Field | Shape | Unit | Meaning |
|---|---|---|---|
| `lat_range`, `lon_range` | 2 | degrees | box limits |
| `num_ues` | | | requested count, always met: 200, 800, 2146, 6, 69, 420, 100, 1000, 200, 500, 1 |
| `lats`, `lons` | UE | degrees | positions, south to north, west to east within a row |

Caveat: on boxes spanning -180 to 180 degrees each row holds both ends, which are the same place.

## link_scalars.h5

Three set-up functions over a grid of inputs.

| Variable | Shape | Unit | Meaning |
|---|---|---|---|
| `heights_m` | 16 | m | 500 to 1200 km in steps of 50, and 8000 km |
| `frequencies_Hz` | 3 | Hz | 2.2, 12, 20 GHz |
| `elevations_deg` | 3 | degrees | minimum elevation 20, 30, 45 |
| `tx_gain_dBi` | height, frequency, elevation | dBi | `get_adjusted_tx_gain.m` |
| `target_PFD_MHz` | 3 | dBW/m²/MHz | -125, -116, -115 |
| `bandwidths_Hz` | 3 | Hz | 180 kHz, 50 MHz, 250 MHz |
| `gain_for_PFD_dBi` | | dBi | transmit gain used for `max_P_tx_dBm`, 38 |
| `max_P_tx_dBm` | height, PFD, bandwidth, elevation | dBm | `PFD_calc.m`, power that just meets the PFD |
| `nadir_heights_km` | 4 | km | 550, 1000, 1200, 8000 |
| `nadir_radii_km` | 4 | km | beam radius on the ground: 10, 16, 30, 100 |
| `nadir_gain_dBi` | height, radius | dBi | `gain_from_nadir_beam_size.m` |

Caveat: these functions use an Earth radius of 6371 km.

## beam_grids.h5

`hexagonal` is a list of 7 results of `calculate_hexagonal_beams.m`. `oneweb` is the `BeamGrid` of
`calculate_oneweb_beams.m`: 16 beams at 1200 km.

| Case | Orbit height | Minimum elevation | Frequency | PFD | Reuse factor | Beams |
|---|---|---|---|---|---|---|
| 0 | 1000 km | 20 | 12 GHz | -125 | 3 | 1891 |
| 1 | 1000 km | 20 | 12 GHz | -125 | 1 | 1891 |
| 2 | 1000 km | 20 | 12 GHz | -125 | 4 | 1891 |
| 3 | 1000 km | 20 | 12 GHz | -125 | 7 | 1891 |
| 4 | 550 km | 20 | 20 GHz | -115 | 3 | 1345 |
| 5 | 1200 km | 30 | 12 GHz | -116 | 3 | 2065 |
| 6 | 1000 km | 20 | 2.2 GHz | -116 | 3 | 367 |

Each entry holds its inputs `orbit_height_m`, `min_elevation_deg`, `frequency_Hz`, `target_PFD`
(dBW/m²/MHz) and `FRF`, the gain `G_tx_dBi` that sized the array, and the `BeamGrid`.

Caveat: neighbours at equal distance are ordered by rounding error in the distances, so matching
`neighbor_idx` exactly requires evaluating the distances in the same way.

## link_kernels.h5

The link-budget functions on random geometry in double precision: 40 UEs, 60 times, `rng(42)`, orbit
height 1000 km, 12 GHz, 250 MHz, PFD -125, reuse factor 3. About 10 % of the cells (242) have no link and
hold NaN in the inputs.

All arrays are `[ue 40, time 60]` except `lat_vec` and `lon_vec` (40).

| Variable | Unit | Meaning |
|---|---|---|
| `el_mat`, `az_mat` | degrees | elevation and azimuth of the serving satellite |
| `range_mat` | m | slant range (Earth radius 6378.137 km) |
| `lat_vec`, `lon_vec` | degrees | UE positions, used by the P.618 lookup |
| `sat_id_mat` | | serving satellite, 1 to 56 |
| `Cfg`, `link_cfg` | | configuration; `link_cfg` has the fields of `DL` and the `BeamGrid` |
| `serving_beam_idx` | | nearest beam, from `beam_gain_and_interference.m` |
| `carrier_density_dBmHz` | dBm/Hz | EIRP density towards the UE |
| `serving_signal_density_dBmHz` | dBm/Hz | the same numbers again |
| `interference_density_dBmHz` | dBm/Hz | summed EIRP density of the co-channel beams towards the UE |
| `link_static` | | `link_calc_matrix.m` with a fixed 1 dB atmospheric loss |
| `link_static_RU_half` | | the same with `RU` = 0.5 |
| `link_no_interference` | | the same with `Ignore_Interference` |
| `link_p618` | | the same with the P.618 table named in `p618_lut_file` |
| `throughput_shared_modified` | bit/s | `calculate_throughput_matrix.m` on `link_static`, modified Shannon |
| `throughput_shared_shannon` | bit/s | plain Shannon |
| `throughput_unshared_modified` | bit/s | modified Shannon, bandwidth not shared |

The four link structs have these fields:

| Field | Unit | Meaning |
|---|---|---|
| `Frequency`, `Bandwidth` | Hz | single values |
| `FSPL`, `Rx_steering_loss`, `Absorption_At` | dB | free-space, receive steering and atmospheric loss |
| `Total_loss` | dB | sum of the three |
| `T_antenna` | K | sky temperature |
| `PFD_W_MHz` | see caveat | power flux density |
| `Carrier_density_dBmHz`, `Interference_density_dBmHz`, `Noise_density_dBmHz` | dBm/Hz | at the receiver |
| `Rx_Power`, `P_noise` | dBm/Hz | copies of the carrier and noise densities |
| `interference_lin` | mW/Hz | received interference |
| `serving_beam_idx` | | as above |
| `serving_beam_signal_lin` | dBm/Hz | EIRP density towards the UE; not linear, despite its name |
| `SNR`, `SIR`, `SINR` | dB | |

Caveats:

- **`PFD_W_MHz` is 120 dB too low.** `link_calc_matrix.m` subtracts `10*log10(1e6)` when it converts from
  per Hz to per MHz, where it should add it. Adding 120 dB gives dBW/m²/MHz, with -125 at a beam centre.
- **No two UEs share a beam here**, so the shared and unshared throughputs are identical. Sharing is only
  tested by `simulator_link.h5`.
- `link_p618` uses the 13.5 GHz table for a 12 GHz link.
- Without a link the throughput is 0, not NaN. `Noise_density_dBmHz`, `Absorption_At` and `T_antenna` are
  finite there too; the P.618 lookup treats a NaN elevation as its lowest, 10 degrees.
- With `Ignore_Interference`, `SIR` is NaN, `interference_lin` is 0 and the interference density `-Inf`.

## propagation.h5

Satellite positions for a day (86 400 s, every 300 s, 289 times) from two epochs: 2025-06-01 12:00 UTC and
2026-05-20 06:00 UTC.

| Variable | Shape | Unit | Meaning |
|---|---|---|---|
| `delta` | | | Walker Delta: 1000 km, 75 degrees, 4 planes of 13, phasing 2 |
| `star` | | | Walker Star: 510 km, 90 degrees, 7 planes of 22, for 20 degrees elevation above `Min_latitude_deg` |
| `sample_time_s` | | s | 300 |
| `start_times_posix` | 2 | s | the epochs |
| `start_times_juliandate` | 2 | days | the epochs as Julian dates |
| `epochs` | list of 2 | | results per epoch, below |
| `tle_lines` | list of 4 | | per OneWeb satellite: name, line 1, line 2 |
| `tle_start_posix` | | s | 2026-05-20 06:00 UTC |
| `tle_sgp4_ecef`, `tle_sgp4_inertial` | xyz 3, satellite 4, time 241 | m | SGP4 from the two-line elements, 2 hours every 30 s |
| `tle_time_posix` | 241 | s | their times |

Each entry of `epochs`, with 52 satellites for `delta` and 154 for `star`:

| Field | Shape | Unit | Meaning |
|---|---|---|---|
| `time_steps_s` | 289 | s | time since the epoch |
| `delta_fast_ecef`, `star_fast_ecef` | xyz 3, satellite, time 289 | m | fast positions, Earth-fixed |
| `<design>_<propagator>_ecef` | xyz 3, satellite, time 289 | m | toolbox positions, Earth-fixed |
| `<design>_<propagator>_inertial` | xyz 3, satellite, time 289 | m | toolbox positions, frame `inertial` |
| `<design>_<propagator>_time_posix` | 289 | s | times the toolbox returned |

`<design>` is `delta` or `star`; `<propagator>` is `kepler` (`two-body-keplerian`) or `sgp4`.

Caveats:

- Fast and toolbox Earth-fixed positions are 43 to 47 km apart, for the satellite that differs most, at every time step because they
  read the orbits in other axes: fast about the Earth's own axis, the toolbox about that of the year 2000 (D39 in
  `PLAN.md`), and the x axes are 0.33 degrees apart. Satellites near the rotation axis move less, down to 3 km.
- SGP4 and Kepler start 15 km apart and end 375 km (`delta`) and 472 km (`star`) apart after a day.

## simulator_geometry.h5

`Constellation_simulator.m` without link budget for 200 UEs between 54.58 and 83.67 degrees north,
from 2025-06-01 12:00 UTC, every 60 s, minimum elevation 20 degrees.

`ue_lats` and `ue_lons` (200) hold the UE positions. The other eight variables are named
`<design>_<duration>_<backend>`:

- `star` (510 km, 90 degrees, 7 x 22) or `delta` (1000 km, 75 degrees, 4 x 13, phasing 2);
- `3h` (181 times) or `24h` (1441 times), both ends included;
- `toolbox` (two-body) or `fast`.

| Field | Shape | Unit | Meaning |
|---|---|---|---|
| `Cfg` | | | configuration |
| `Num_visible` | ue 200, time (int16) | | satellites at or above the minimum elevation |
| `prob_coverage` | 200 | % | share of the times with at least one satellite |
| `worst_coverage_percent` | | % | minimum of `prob_coverage` |
| `minNumberSatellites`, `meanNumberSatellites` | 200 | | minimum and mean of `Num_visible` over time |

Caveats:

- The two backends disagree in 4.4 to 4.6 % of the cells for `star` and 2.4 to 2.5 % for `delta`, because
  they read the orbits in other axes. Compare the toolbox with the port's `iau_2006`, and the fast backend with a
  uniform rotation by the angle and rate of MATLAB's code (`tests/reference/matlab_inputs.py`).
- Positions were held in single precision, so a satellite within about 0.001 degrees of the limit can fall
  on the other side (D8).

## simulator_link.h5

`Constellation_simulator.m` with link budget, from 2025-06-01 12:00 UTC, every 60 s. Eight runs:

| Variable | Constellation | UEs, times | Band |
|---|---|---|---|
| `example_star_toolbox` | Star, 1000 km, 5 x 13 | 100, 181 | 12 GHz, 250 MHz, PFD -125 |
| `example_star_fast` | the same | 100, 180 | the same |
| `default_walkerdelta_<band>_fast` | Delta, 1000 km, 4 x 14, 75.64 degrees | 69, 60 | below |
| `default_walkerstar_<band>_fast` | Star, 1000 km, 4 x 16 | 69, 60 | below |

`<band>` is `ku` (12 GHz, 50 MHz, PFD -115), `ka` (20 GHz, 50 MHz, PFD -115) or `fr1` (2.2 GHz, 180 kHz,
PFD -116). These runs use `default_config.m`, which takes the design from `optimal_constellations.mat`.

Every run has these fields; matrices are `[ue, time]`:

| Field | Type | Unit | Meaning |
|---|---|---|---|
| `Cfg`, `use_toolbox` | | | configuration and backend |
| `time_posix` | time | s | time grid |
| `Num_visible` | int16 matrix | | visible satellites |
| `SatID` | matrix | | serving satellite: the nearest visible one; 0 if none |
| `Range` | matrix | m | slant range |
| `Elevation_deg`, `Azimuth_deg` | matrix | degrees | direction of the serving satellite |
| `Throughput` | matrix | bit/s | |
| `prob_coverage` | ue | % | coverage per UE |
| `worst_coverage_percent` | | % | its minimum |
| `throughput_10pct`, `throughput_mean` | | bit/s | over all UEs and times |

plus the fields of the `link_kernels.h5` link structs, except `Rx_steering_loss`, `T_antenna`, `Rx_Power`,
`P_noise`, `Frequency` and `Bandwidth`. `FSPL`, `Total_loss`, `PFD_W_MHz`, `Carrier_density_dBmHz`,
`Interference_density_dBmHz`, `SNR`, `SIR`, `SINR` and `interference_lin` are single precision.

Caveats:

- **The `default_*` runs transmit about 111 dB too much power.** `default_config.m` passes
  `Max_EIRP_dBm_Hz` (about -4) where `calculate_hexagonal_beams.m` expects the PFD target (-115). The SNR is
  therefore 94 to 124 dB and `SINR` equals `SIR`. The runs still check the arithmetic, but their link
  levels mean nothing physical. The `example_*` runs are correct, with an SNR of -7 to 3 dB.
- `PFD_W_MHz` is 120 dB too low, as in `link_kernels.h5`.
- The toolbox run has one time more than the fast run: `StopTime` is 14:59:59, and the toolbox adds it as a
  last step after 59 s, while the fast grid ends at 14:59:00.
- `throughput_10pct` uses MATLAB's `prctile`, which is `np.percentile(..., method="hazen")`. NumPy's default
  method gives a different number.
- Every UE is covered at every time, so no run tests a cell without a link.
- UEs share a beam in 31 and 35 of about 18 000 cells in the example runs and in at most 14 of 4140 in the
  others.

## existing_results.h5

Files that the MATLAB toolkit had stored already, with MATLAB tables turned into structs of columns.

| Variable | Source | Content |
|---|---|---|
| `optimal_constellations` | `optimal_constellations.mat` | best designs at 1030 km, the only altitude in it |
| `population_star_global` | `star_global.mat` | designs for the population comparison, 8 altitudes |
| `population_delta_global` | `delta_global.mat` | |
| `population_delta_lowlat` | `delta_lowlat.mat` | Delta for 0 to 54.58 degrees |
| `population_delta_highlat` | `delta_highlat.mat` | Delta for 54.58 to 90 degrees |
| `population_results_avg_visible` | `results_avg_visible.mat` | mean visible satellites against latitude |
| `p618_lut_1`, `p618_lut_2` | `functions/data/p618_lookup_*.mat` | the 13.5 and 20 GHz tables |
| `p618_lut_1_file`, `p618_lut_2_file` | | their file names |
| `p618_aalborg_study` | `p618_aalborg_freq_elevation.mat` | the study, in its field `D` |

The population files are in `plotting_scripts/coverage_population_comparison/` (`data/` for the designs).

Design files (`optimal_constellations` and the four sweeps):

| Field | Shape | Unit | Meaning |
|---|---|---|---|
| `heights_km` | altitude | km | from 1200 down to 500 in the sweeps |
| `star_sats` | list per altitude | | Walker Star; its `Orbit_height` is in **km** here |
| `best_delta_sats` | columns over altitude | | Walker Delta, with `Orbit_height_km` |
| `all_delta_sats` | list per altitude | | all accepted Deltas (not in `star_global`) |
| `Master_config`, `gridsearch_dirs` | | | gridsearch settings and folders (not in `star_global`) |

`population_results_avg_visible`:

| Field | Shape | Unit | Meaning |
|---|---|---|---|
| `avg_visible_mat` | latitude 721, scenario 4, altitude 4 | | mean number of visible satellites |
| `total_sats_mat` | scenario 4, altitude 4 | | satellites in the constellation |
| `probe_lats`, `probe_lons_deg` | 721; 4 | degrees | probe points; the result is averaged over longitude |
| `pop_per_probe_lat` | 721 | people | population in each 0.25 degree band |
| `altitudes_km` | 4 | km | 500, 700, 1000, 1200 |
| `scenarios` | list of 4 | | `name`, `key`, `is_star`, `src`: Star, Delta global, Delta low, Delta high |
| `sim_hours`, `sample_time_s`, `min_elev_deg` | | h, s, degrees | 12, 60, 20 |
| `tif_lat_lim` | 2 | degrees | latitude limits of the population raster |

P.618 tables (fields of `p618_lut_*`; for the study `D` see [below](#data-files-that-began-as-matlab-files)):

| Field | Shape | Unit | Meaning |
|---|---|---|---|
| `lat_deg`, `lon_deg`, `el_deg` | 30; 107; 9 | degrees | grid |
| `At_dB` | latitude 30, longitude 107, elevation 9 (single) | dB | total attenuation |
| `Tsky_K` | the same | K | sky noise temperature |
| `frequency_hz`, `total_annual_exceedance_pct`, `station_height_m` | | Hz, %, m | conditions |
| `lat_limits_deg`, `lon_limits_deg` | 2 | degrees | requested region |
| `generated_utc`, `grid_shape` | | s; | generation time and `[30, 107, 9]` |

Caveats:

- `population_star_global.best_delta_sats` is a leftover: it equals that of `population_delta_lowlat`.
- `population_delta_global.Master_config` does not belong to its designs. It lists inclinations of 39.6 to
  54.6 degrees, while the designs have 75 to 80. Its `all_delta_sats` are empty.
- The grid steps by 1 degree from the lower limit and so ends at 83.58 degrees north and 32.83 degrees east,
  short of the requested 83.67 and 33.5. `link_calc_matrix.m` accepts UEs up to 0.1 degrees outside the
  grid. If any UE lies further out, as at 33.5 degrees east, all UEs of that call get the fixed loss.

## p618.h5

`p618PropagationLosses` at single points: 1 % of the year exceeded, station height 0.

| Variable | Shape | Unit | Meaning |
|---|---|---|---|
| `sites_lat_lon` | 7, 2 | degrees | Aalborg, Nuuk, Tromsø, Longyearbyen, Reykjavik, Madrid, Singapore |
| `frequencies_Hz` | 4 | Hz | 2.2, 12, 13.5, 20 GHz |
| `elevations_deg` | 5 | degrees | 10, 20, 30, 60, 90 |
| `exceedance_pct` | | % | 1 |
| `At_dB` | site, frequency, elevation | dB | total attenuation |
| `Ag_dB`, `Ac_dB`, `Ar_dB`, `As_dB` | the same | dB | gases, clouds, rain, scintillation |
| `Tsky_K` | the same | K | sky noise temperature |
| `num_failed_points`, `first_error` | | | 0 and empty: every point was evaluated |
| `digital_maps_file` | | | path of the maps on the machine that ran the export |

Caveat: `Ag_dB` and `Ac_dB` are the losses exceeded in 1 % of the year, but `At_dB` and `Tsky_K` are made from
those exceeded in 5 %, as P.618-14 has it. The four parts therefore do not add up to `At_dB`.

Caveat: R2026b evaluates P.618-14 with MathWorks' new digital maps. The tables in the repository are older
and higher: at Aalborg, 20 degrees and 12 GHz this file has 0.82 dB and the older study 1.16 dB; at 20 GHz it
is 2.79 against 3.97 dB (D17). Do not mix the two; `docs/p618_comparison.md` explains the difference.

## population.h5

Statistics of the WorldPop 2020 raster (`ppp_2020_1km_Aggregated.tif`) and UEs drawn from it by
`generate_population_ues.m`.

| Variable | Shape | Unit | Meaning |
|---|---|---|---|
| `raster_size`, `raster_class` | 2 | | rows and columns (18720, 43200); `single` |
| `latitude_limits`, `longitude_limits` | 2 | degrees | outer edges of the raster |
| `row_lats` | 18720 | degrees | latitude of each row's centre, north to south |
| `pop_per_row` | 18720 | people | sum of each row; negative and NaN pixels count as 0 |
| `regions` | list of 2 | | below |

| Field of a region | Unit | Region 0 | Region 1 |
|---|---|---|---|
| `lat_range` | degrees | 54.58 to 83.67 | 34.5 to 60.2 |
| `lon_range` | degrees | -73.17 to 33.5 | -10 to 30 |
| `people_per_ue` | people | 3000 | 20 000 |
| `total_pop` | people | 54 996 689 | 672 923 286 |
| `ue_lats`, `ue_lons` | degrees | 18 332 UEs | 33 646 UEs |

Caveats:

- The UEs were drawn after `rng(1)`. NumPy cannot reproduce MATLAB's random stream, so compare statistics
  (count, histogram over latitude), never single positions.
- `total_pop` excludes Canada, which the function cuts away: west of 55 degrees west below 75 degrees north,
  and west of 75 degrees west above.
- Every UE is moved by up to 0.006 degrees at random, so a few lie just outside the box.

## gridsearch_ladder.h5

The three gridsearch stages at 1000 km on a small candidate grid, all starting at 2025-06-01 00:00 UTC.

| Stage | Settings | UEs | Duration | Backend | Runs if |
|---|---|---|---|---|---|
| 1 | `Ultrafast` | 200 | 3 h | fast | always |
| 2 | `Fast` | 800 | 50 h | toolbox | stage 1 is at least 99 % |
| 3 | `Detailed` | 2146 | 393.4 h | toolbox | stage 2 is at least 99.9 % |

`start_time_posix` is the start time in s and `columns` names the columns of `grid`. `delta` (216 candidates:
4 to 5 planes, 12 to 15 satellites, 70 to 80 degrees in steps of 2, every phasing) and `star` (15: 4 to 6
planes, 11 to 15 satellites) each hold:

| Field | Shape | Unit | Meaning |
|---|---|---|---|
| `grid` | candidate, 5 | degrees for inclination | planes, satellites per plane, inclination, phasing, total |
| `coverage_stage1`, `_stage2`, `_stage3` | candidate | % | coverage of the worst UE; NaN if not run |
| `Master_config` | | | preset from `synthesis_preset.m`: `Duration_h`, `Num_UEs`, `SampleTime` 660 s |
| `orbit_height_km`, `max_stage3_runs` | | km | 1000, and the limit of 40 runs in stage 3 |

Of the Deltas 15 reach stage 2 and 2 reach stage 3; of the Stars 7 and 7. All nine pass stage 3 with
100 %. The limit of 40 was never reached.

Caveats:

- `Master_config` also lists the preset's full search ranges (`Num_Planes`, `Sats_Plane`, `Inc_vec`). Only the
  candidates in `grid` were run.
- MATLAB's real gridsearch draws its start time at random. This export fixes it.

## sweep_results.h5

**Missing.** It would hold the paper's altitude sweeps, but their folder `simulation_output/` was not on the
machine that ran the export. Its inventory test is reported as skipped.

## historic_sweep.h5

The altitude sweep behind the paper, run on 22 May 2026: the smallest Walker Star and Walker Delta at 71 heights from
1200 down to 500 km. It is not from the export. The author's `optimal_constellations.mat` held it until a
later run replaced the file, and it was taken from commit `5ac575c`.

The fields are those of the design files under [existing_results.h5](#existing_resultsh5). `all_delta_sats` is empty
at every height, and `gridsearch_dirs` names folders that no longer exist.

## Data files that began as MATLAB files

These files of `data/` hold values of the MATLAB toolkit. `tests/reference/test_converted_data.py` and
`test_paper_inputs.py` check that they equal the reference data above, the P.618 tables to the last bit. The original
files are in the repository's history: `git show 235445d:<path>`, with the path from the file's attribute
`source_file`.

### data/p618/arctic_13.5GHz.h5 and arctic_20.0GHz.h5

| Dataset | Shape | Type |
|---|---|---|
| `latitude_deg` | 30 | double |
| `longitude_deg` | 107 | double |
| `elevation_deg` | 9 | double |
| `attenuation_dB` | latitude, longitude, elevation | single, as in MATLAB |
| `sky_temperature_K` | latitude, longitude, elevation | single, as in MATLAB |

Attributes: `frequency_Hz`, `exceedance_pct` (percent of an average year), `station_height_m`, `source_file`,
`generated_utc`.

The axis order is that of MATLAB's `At_dB(lat, lon, el)`, so the ported lookup reads like the original, and
the elevations of one site lie next to each other in memory. The originals are HDF5 files too, but show the
axes reversed there, because MATLAB stores arrays column by column.

### data/p618/aalborg_study.h5

Attenuation at Aalborg (57.0488, 9.9217) over elevation (20 to 90 degrees in steps of 1) and frequency (2, 12
and 20 GHz). Datasets `elevation_deg` (71), `frequency_Hz` (3), and `attenuation_dB` and `sky_temperature_K` as
`[elevation, frequency]` in double precision. Attributes as above, with `location`, `latitude_deg` and
`longitude_deg` in place of `frequency_Hz`.

### data/optimal_constellations.csv

One row per altitude and `constellation_type` (`walker_star_analytical`, `walker_delta`). Only 1030 km is available. The
source is `optimal_constellations` in `existing_results.h5`.

### data/paper_delta_sweep.csv

The designs of `historic_sweep.h5`, one row per height and `constellation_type`. `python -m tests.reference.paper_inputs`
writes it, and the two tables in `src/walkersim/plotting/figures/data/`, from the reference data.
