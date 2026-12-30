# Status

Last updated: 2026-12-30. Branch: `claude/inspiring-bell-p4sltp`, pull request 1 into `dev`.

## Standing instructions from the user

- 2026-12-30, evening: "please just improve things, review and update as you like. Dont stop before 18.00
  tomorrow, just autonomously continue, plan, think about elegant implementations, uv usage, readme, github
  whatever so its superb when i look at it tomorrow and especially 3 of january. If you can run things on the
  thinkpad please just do, dont ask me."
- 2026-12-30, later: "if you see something stupid, dont port stupidity, i need you to be intelligent and
  reflective not just doing tasks fast. This is what the subagents are for, you need to think." Hence D35 and
  D36 in `PLAN.md`: right by default, MATLAB's behaviour only as explicit inputs of the reference tests.
- So: work on unattended until at least 18:00 on 31 December; never ask; the ThinkPad (clone at
  `~/Walker-Synthesis-Simulation-Visualisation`, MATLAB R2026b in `~/MATLAB/R2026b`, the WorldPop raster in
  the clone's `functions/data/`) may be used without asking. Decisions that are the user's still go under
  "Needs the user" and do not block the rest.

## Now

- The port's engine and every figure of the paper and the report are done and checked against MATLAB.
- The user asked on 30 December for extensions (D29 in `PLAN.md`): milestone M7, tasks 25 to 31.
- In progress: the pass over public names with a propagator factory (task 25).
- Cut-over (removing MATLAB) is the last task (D31).

## What works

Four commands: `walkersim simulate`, `walkersim synthesize analytical | numerical`, `walkersim figure`,
`walkersim view`. `make check` runs lint, the build and 930 tests (5 skip for missing inputs, 6 are expected
failures that document decisions D27 and D28); CI runs the same on every push.

| Part | Against MATLAB |
|---|---|
| Walker elements, Kepler, `sidereal_rotation` frame | 2e-9 m (Delta), 0.15 mm (Star) |
| `iau_2006` frame (IAU 2006/2000A, the default) | 9.8 mm |
| SGP4 | 11 mm from two-line elements; 30 m for circular designs (D27) |
| Visible satellites per user and time | 1 of 649 000 cells differs |
| Link kernels | 4e-13 dB; serving beam exact |
| Full simulator with link | 5.5e-4 dB on the example runs; two cells at 1.12e-3 dB (D28) |
| Gridsearch | the reference ladder with zero difference |
| Altitude sweep, 71 altitudes | the paper's satellite count at 70 (1060 km: 52 against 50) |
| UE grids, analytical Walker Star, beam grids, configuration | equal |

- **Results the port made itself** are in `data/sweeps/` (both 71-altitude sweeps) and `data/gridsearch/`
  (502 designs at 1000 km).
- **Figures:** `walkersim figure --list` names every figure and table of the paper and the report.
  `walkersim figure run RUN` draws the maps and statistics of a simulation folder.
- **What the port found** is in `docs/findings.md`; where it differs from MATLAB, in `docs/deviations.md`.

## Next tasks

`python3 tools/tasks.py` shows which are free and what each one waits for. Delete a line when its issue is closed.

- #26 One pass over public names, and one propagator factory (task 25)

M7, extensions asked for on 30 December (D29)
- #27 Reject at the first witnessed gap, and say where and when (task 26)
- #33 The link budget as it should be (task 32)
- #34 Geometry and synthesis right by default, and the right baseline (task 33)
- #28 Ground stations with their own elevation limit (task 27)
- #29 Optical inter-satellite links, 80 km minimum altitude (task 28)
- #30 A stricter check of the selected designs, for the review (task 29)
- #31 Benchmark, then a swarm of speed-up attempts (task 30)
- #32 A GPU backend (task 31)

M6, cut-over, last (D31)
- #25 README, deviations, remove MATLAB, final report (task 24)

## Needs the user

- **The ThinkPad stops answering when nobody is at it.** Commands there that its own Claude Code does not
  approve automatically wait for a click, and time out after 30 minutes. That hit `rm` of a leftover file and
  the command that brings the clone up to date (the long `git diff` listing that must precede a fast-forward).
  The clone is therefore at commit `f1d191c` and has a leftover `port/matlab_reference/historic_sweep.mat`
  that makes one inventory test fail there. Until someone approves prompts on that machine, or its permission
  settings allow these commands, the ThinkPad cannot follow the branch, so the six population figures, the
  population test on the real raster with the current code, and the GPU benchmark wait. Everything else runs
  in the cloud. (At `f1d191c`, `make check` on the ThinkPad passed 948 tests, including the population reader
  on the real WorldPop raster.)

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
- **Stage counts and timings of the paper's filtering table cannot be checked.** They are only in the
  `plot_data.mat` files of `simulation_output/`, which is on neither machine nor in git. If you have the
  folder, run the export's `sweep_results` section on it (`PLAN.md`, "Reference data").
- **Six report figures and one test need the WorldPop raster**, which is on the ThinkPad and not in the cloud:
  `population-density`, `users-population`, `throughput-population`, `satellite-utilisation`, `beam-load`,
  `beam-load-zoom`. With `WALKERSIM_WORLDPOP_TIF` set to the file, each is one `walkersim figure` command.
- **The population reader has not seen the real WorldPop file.** It is on the ThinkPad, not in the cloud. Run
  there: `WALKERSIM_WORLDPOP_TIF=functions/data/ppp_2020_1km_Aggregated.tif uv run pytest
  tests/reference/test_population.py`.
- **Two report tables time MATLAB itself** (`aer()` speed-up, worker scaling). The port drops those
  benchmarks (D2). Keep the old numbers in the report, or time the new code instead?
- **The report's coverage-gap screenshots** were made by hand in MATLAB's viewer and their settings are not
  recorded. The port can show an example gap, not the same one, unless you remember the constellation.

## Known issues

- The default Earth frame is `iau_2006`. MATLAB's stage 1 used the simple `sidereal_rotation` frame; they differ by 43
  to 47 km (D7). Tests that compare with MATLAB's fast code name `sidereal_rotation` explicitly.
- A running C++ simulation cannot be interrupted with Ctrl-C.
