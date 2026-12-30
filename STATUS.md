# Status

Last updated: 2026-12-30. Branch: `claude/inspiring-bell-p4sltp`, pull request 1 into `dev`.

## Now

- Milestone M0 is done: workflow files, build (`make`, `make lint`, `make check`, CI), reference loader,
  figure inventory. Plot style (task 19) and UE grids (task 10) are done too.
- In progress: configuration (task 5), Walker elements with Kepler and the `gmst` frame (tasks 6 and 7),
  analytical synthesis (task 11), P.618 (task 15).
- MATLAB's reference results are exported: 13 of 14 sections.
- Target: port finished on 3 January 2027.

## What works

- The MATLAB toolkit, as described in `README.md`.
- `python3 tools/tasks.py`: lists, claims and closes the port's tasks.
- `make check`: lint, build of `walkersim._core`, and the tests (130 pass, 4 skip for missing inputs).
- `tests/reference/`: the `matlab_reference` fixture loads any exported file; `docs/reference_data.md` says
  what each holds.
- `walkersim.users`: equal-area grid (bit-identical to MATLAB), random and population users.
- `walkersim.plotting`: the style and `save_figure` with its JSON sidecar.

## Next tasks

`python3 tools/tasks.py` shows which are free and what each one waits for. Delete a line when its issue is closed.

M1, geometry
- #6 Constants, configuration and presets
- #7 Walker elements, Delta and Star
- #8 Kepler propagator, propagator interface, `gmst` frame
- #9 The toolbox frame
- #10 SGP4
- #12 Analytical Walker Star synthesis
- #13 Visibility kernel and thread pool

M2, simulator
- #14 Tx gain, PFD, link geometry, beam grids
- #15 Beam gain, interference, link budget, throughput
- #16 P.618 lookup and generation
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

- **Which P.618 rain-loss values should the paper use?** The sources disagree. For Aalborg at 12 GHz, 20 degrees
  elevation, 1 % of the time: MATLAB R2026b gives 0.83 dB, the repository's older study 1.16 dB, ITU-Rpy
  0.81 dB. Options: keep the older values, or move to the new ones and update the paper. See D17 in `PLAN.md`.
  The port goes on meanwhile: it converts the existing tables and reports the differences.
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

- The simple `gmst` frame and MATLAB's toolbox frame differ by 43 to 47 km. Issue 9 has to reproduce the
  toolbox frame. See D7 in `PLAN.md`.
- `.gitignore` ignores every `.json` and `.png` file until issue 3 replaces it.
