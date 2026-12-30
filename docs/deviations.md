# Deviations from the MATLAB code

Every place where the port does something else than the MATLAB toolkit did, or deliberately keeps something
that looks wrong. One row each: what MATLAB did, what the port does, the effect on results.

| MATLAB | Port | Effect on results |
|---|---|---|
| P.618 lookup searches `functions/link_budget/data`, which does not exist; without an explicit file it falls back to a flat loss with a warning. `plot_star_vs_delta_comparison.m` sets `Use_P618 = true` and so most likely ran on the flat 1 dB. | A missing table is an error. | That figure changes when P.618 is really applied. |
| `generate_random_ues.m` samples values of the latitude grid and uses them as indices. | Uniform random points in the box. | Only for runs that used it. |
| `generate_p618_lookup_table.m` saves to `functions/functions/data`. | Saves to `data/p618/`. | None. |
| Gridsearch start time is random and unseeded. | Seeded (D11). | A borderline candidate can pass in one and fail in the other; both are valid draws. |
| Stage 1 uses the simple frame, stages 2 and 3 the toolbox's. | One frame for all stages (D7). | Stage-1 coverage values shift slightly. |
| Speculative evaluation of costlier candidates, later cancelled. | Tier by tier (D10). | Stage counts and timings in the multi-stage table change; the selected constellation does not. |
| Candidates of equal cost: which are reported depends on worker timing. | All of the winning tier are evaluated. | The candidate list becomes deterministic. |
| Positions in single precision. | Double (D8). | Cells at the elevation limit, at most 1e-5 of them. |
| `default_config.m` passes the EIRP density (about -4 dBm/Hz) where `calculate_hexagonal_beams` expects the PFD target (-115 dBW/m2/MHz). `plot_interference.m`, `compare_ue_distribution.m` and `plot_star_vs_delta_comparison.m` make the same call. | The PFD target is passed. | Beam EIRP was about 111 dB too high: SNR of 94 to 124 dB, so SINR equals SIR. Every link result made through these paths changes. The exported `default_*` runs carry the bug; the `example_*` runs do not. |
| `link_calc_matrix.m` computes `PFD_W_MHz` with `- 10*log10(1e6)` instead of `+`. | Correct sign. | The reported PFD was 120 dB too low. SNR, SINR and throughput do not use it. |
| P.618: if one UE lies more than 0.1 degrees outside the table, every UE gets the flat loss, with a warning. The tables end at 32.83 E, the region at 33.5 E. | No silent fallback (task 15 decides between clamping with a warning and an error). | Full-region runs used the flat 1 dB loss in MATLAB. |
| `generate_random_ues.m` uses latitude values as indices and stops with an error for most boxes. Nothing calls it. | Uniform random points over the area. | None on existing results. |
| `generate_population_ues.m` removes everything west of 55 W (75 W above 75 N) as "Canada", and jitters by 0.006 degrees although a cell is 0.0083 wide. | Kept as the default, so results match; `exclude_canada=False` switches the mask off. | None. |
| `calculate_walker_star.m` starts its search for the number of planes one too high (`ceil(pi/lambda_max) + 1`). | Kept in the default mode, so counts equal MATLAB's; `plane_spacing="exact_spherical"` searches everything. | MATLAB misses a smaller design at 9 of 497 exported cases, for example 85 satellites (5 x 17) at 820 km where its own equations allow 84 (6 x 14). Whether to fix the default is the user's call. |
| For an inclined Walker Star, `calculate_walker_star.m` subtracts the track drift from the seam, but `generate_walker_star_scenario.m` and `fast_walker_ecef.m` place the planes with a seam ratio that ignores it. | Reproduced (`seam_ratio` as MATLAB computes it). | At 1000 km and 87 degrees the seam is placed 25.5 degrees wide where the design assumes 18.4. Polar designs are not affected. |
| Inclination above 90 degrees gives the drift the wrong sign in `calculate_walker_star.m`. | Fixed: a retrograde orbit is treated as the mirror image it is. | 98 degrees gave 48 satellites at 1200 km where 82 degrees gives 60. No stored result uses it. |
| Near the pole the number of planes can reach zero or below. | At least one plane. | No stored result is affected. |
| The polar Earth radius is typed as 6356752.3142 m. | The WGS84 value, equatorial radius times (1 - flattening). | A Walker Star satellite moves by 0.15 mm. |
| `fast_walker_ecef.m` takes the sidereal angle from the GMST formula at the epoch and then turns the Earth at 7.2921150e-5 rad/s, which is 8.5e-12 rad/s slower than the formula's own rate. | Reproduced in frame model `gmst`. | The same instant counted from epochs one day apart differs by about 5.5 m at 1000 km. |
| `Constellation_simulator.m` gives the Walker Star seam the latitude `min(Lat_range_deg)`. Scripts that never set the range get latitude 0; a range from -90 to 90 gets the polar radius. | The seam latitude is an explicit input; the simulator front end (task 16) passes what MATLAB passed where results must match. | Plane spacing changes by a few tenths of a degree (38.77 against 38.63 degrees in the example run). |
| A one-plane Walker Star without a continuous street computes its node as 0 times infinity. | The node is at 0. | Only one-plane Star runs. |
| A box without area returns points from `generate_equal_area_ues.m`; a positive no-data value counts as people in `generate_population_ues.m`. | An error; counted as nobody. | None on stored results. |
| `run_constellation_simulation_example.m`, `analyse_low_snr.m`, `compare_ue_distribution.m`, `compare_iris2_europe.m` and `plot_star_vs_delta_comparison.m` never store `Lat_range_deg`. | See the seam row above. | Their Walker Star planes are spaced for latitude 0. |
| `default_config.m` takes the stored design nearest in altitude without saying so, and only 1030 km is stored. | The same, stated in the docstring. | Every default run uses the 1030 km design. |
| Boltzmann's constant is rounded to 1.38e-23. | Kept. | 0.002 dB. |
| `calculate_hexagonal_beams.m` places beam centres up to one beam radius outside the footprint. Where such a centre misses the Earth, the slant range is the root of a negative number and the beam's EIRP becomes complex. | Those beams get the power for the distance to the horizon, which is the real part of MATLAB's value. | No exported grid has such beams. At 20 degrees minimum elevation, 500 km at 2.2 GHz has them (24 of 151 beams), and so does every case tried at 10 degrees. |
| With a frequency reuse factor other than 1, 3 or 4, channels are dealt out by beam number, not by position. | Kept, and said in the docstring. | With reuse 7, 39 % of beams have an adjacent co-channel beam, so interference is higher than a real reuse-7 pattern gives. Fixing it is the user's call. |
