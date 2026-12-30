# Status

Last updated: 2026-12-30. Branch: `claude/inspiring-bell-p4sltp`, pull request 1 into `dev`.

## Now

- The plan is written (`PLAN.md`) and its 24 tasks are GitHub issues 2 to 25.
- MATLAB's reference results are exported: 13 of 14 sections. The old sweep results are missing (see below).
- Tasks 1 to 4 (milestone M0) are in progress. Nothing is ported yet.
- Target: port finished on 3 January 2027.

## What works

- The MATLAB toolkit, as described in `README.md`.
- `python3 tools/tasks.py`: lists, claims and closes the port's tasks.

## Next tasks

`python3 tools/tasks.py` shows which are free and what each one waits for. Delete a line when its issue is closed.

M0, bootstrap
- #2 Workflow files (in progress)
- #3 Build skeleton (in progress)
- #4 Reference loader and data conversion (in progress)
- #5 Confirm the figure inventory (in progress)

M1, geometry
- #6 Constants, configuration and presets
- #7 Walker elements, Delta and Star
- #8 Kepler propagator, propagator interface, `gmst` frame
- #9 The toolbox frame
- #10 SGP4
- #11 UE grids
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
- #20 Plot style and save function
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
- **The old sweep results are not available.** The folder `simulation_output/` was not on the machine that ran
  the export, and git does not have it. The sweep figures can therefore only be checked against the paper's
  own tables and images. If you still have the folder, run the export's `sweep_results` section on it
  (`PLAN.md`, "Reference data").

## Known issues

- The simple `gmst` frame and MATLAB's toolbox frame differ by 43 to 47 km. Issue 9 has to reproduce the
  toolbox frame. See D7 in `PLAN.md`.
- `.gitignore` ignores every `.json` and `.png` file until issue 3 replaces it.
