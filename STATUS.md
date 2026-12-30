# Status

Last updated: 2026-12-30. Branch: `claude/inspiring-bell-p4sltp`, pull request 1 into `dev`.

## Now

- Milestones M0 (bootstrap) and M1 (geometry) are done. Of M2, the link set-up and P.618 are done.
- In progress: link kernels (task 14), gridsearch (task 17), 3D viewer (task 22), paper figures that need no
  sweep (task 20, first part).
- Waiting: simulator front end (task 16, after 14), altitude sweep (task 18, after 17), the remaining
  figures, cut-over.
- Target: port finished on 3 January 2027.

## What works

- `make check`: lint, build of `walkersim._core`, 551 tests (4 skip for missing inputs, 4 are expected
  failures that document decision D27). CI runs the same on every push.
- `tests/reference/`: the `matlab_reference` fixture loads any exported file; `docs/reference_data.md` says
  what each holds.
- **Propagation** (`walkersim.propagation`): Walker Delta and Star elements; Kepler and SGP4 behind one
  interface; Earth frames `toolbox` (default; MATLAB's positions to 9.8 mm) and `gmst` (MATLAB's fast code to
  0.15 mm).
- **Coverage** (`walkersim.coverage`): visible satellites per user and time, in C++ with a thread pool. Equal
  to MATLAB in all but 1 of 649 000 cells; 21 460 users by 21 460 steps in about 20 s and 34 MB.
- **Configuration** (`walkersim.config`): typed, TOML, presets in `src/walkersim/presets/`.
- **Users** (`walkersim.users`): equal-area grid (bit-identical to MATLAB), random, population.
- **Analytical Walker Star** (`walkersim.synthesis.analytical`): equal to MATLAB in 1775 of 1775 values; an
  exact spherical plane spacing as an option.
- **Link set-up** (`walkersim.link`): transmit gain, PFD power, hexagonal and OneWeb beam grids, P.618 table
  lookup and generation with ITU-Rpy.
- **Plotting** (`walkersim.plotting`): the style and `save_figure` with its JSON sidecar.
- `python3 tools/tasks.py`: lists, claims and closes the port's tasks.

## Next tasks

`python3 tools/tasks.py` shows which are free and what each one waits for. Delete a line when its issue is closed.

M2, simulator
- #15 Beam gain, interference, link budget, throughput
- #17 Simulator end to end and run folders

M3, synthesis
- #18 Gridsearch in tiers
- #19 Altitude sweep

M4, paper figures
- #21 Tier-1 figures and tables

M5, report figures and viewer
- #22 Standard figures of a run
- #23 3D viewer
- #24 Tier-2 figures

M6, cut-over
- #25 README, deviations, remove MATLAB, final report

## Needs the user

- **Which P.618 editions should the paper use?** This replaces the earlier question. Nothing is broken: the
  repository's tables follow the previous ITU editions, MATLAB R2026b the current ones, and ITU-Rpy reproduces
  both. The current editions give about 40 % less loss over the Arctic region (Aalborg, 12 GHz, 20 degrees:
  0.825 against 1.160 dB). `docs/p618_comparison.md` has the numbers and recommends the current editions. The
  port can generate tables for either; none is generated until you choose.
- **SGP4 for circular designs agrees with the toolbox to 30 m, not the planned 10 m** (decision D27). The
  toolbox's perigee position for a circular orbit is rounding noise and cannot be followed. Coverage results
  are not affected. Say if you want this looked at further.
- **Several findings touch the paper** (`docs/findings.md`): an off-by-one in the analytical baseline's plane
  search, the footnote to equation (6), reviewer 1's 48 satellites at 1200 km being marginal, and ready-made
  sentences naming the propagators and frames.
- **Three modelling choices in the link budget look wrong and are yours to decide** (`docs/findings.md`, 10a
  to 10c). The port reproduces MATLAB in all three until you say otherwise:
  (a) the beam pattern turns with each user's meridian, which makes distant users near the pole share a beam;
  (b) every beam gets the full bandwidth whatever the reuse factor, so reuse 3 shows three times the
  throughput it would have if the band were split, as the report's text says it is;
  (c) only the 15 nearest co-channel beams of the serving satellite count as interference.
- **Link results made through `default_config` are wrong in MATLAB, and the port will change them.**
  `default_config.m` hands the beam set-up the EIRP density where it expects the PFD target, which makes the
  beams about 111 dB too strong (SNR of 94 to 124 dB). `plot_interference.m`, `compare_ue_distribution.m` and
  `plot_star_vs_delta_comparison.m` do the same. The port passes the PFD target, so the report's interference,
  CDF and Star-against-Delta link figures will look different. Nothing to decide unless you want the old
  behaviour kept; then say so.
- **One small file is waiting on the ThinkPad.** The paper's Delta sweep was found in git history (commit
  `5ac575c`). Its flattened export, `port/matlab_reference/historic_sweep.mat`, is in the clone on the
  ThinkPad (`~/Walker-Synthesis-Simulation-Visualisation`) with a changed `export_log.txt`. The session was
  not allowed to bring the clone up to date and push from there. To add it: in that clone,
  `git stash -u && git pull && git stash pop`, then commit and push those two files.
- **Stage counts and timings of the paper's filtering table cannot be checked.** They are only in the
  `plot_data.mat` files of `simulation_output/`, which is on neither machine nor in git. If you have the
  folder, run the export's `sweep_results` section on it (`PLAN.md`, "Reference data").
- **The population reader has not seen the real WorldPop file.** It is on the ThinkPad, not in the cloud. Run
  there: `WALKERSIM_WORLDPOP_TIF=functions/data/ppp_2020_1km_Aggregated.tif uv run pytest
  tests/reference/test_population.py`.
- **Two report tables time MATLAB itself** (`aer()` speed-up, worker scaling). The port drops those
  benchmarks (D2). Keep the old numbers in the report, or time the new code instead?
- **The report's coverage-gap screenshots** were made by hand in MATLAB's viewer and their settings are not
  recorded. The port can show an example gap, not the same one, unless you remember the constellation.

## Known issues

- The default Earth frame is `toolbox`. MATLAB's stage 1 used the simple `gmst` frame; the two differ by 43
  to 47 km (D7). Tests that compare with MATLAB's fast code name `gmst` explicitly.
- A running C++ simulation cannot be interrupted with Ctrl-C.
