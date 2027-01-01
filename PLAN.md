# Plan: port from MATLAB to C++ and Python

The *why* of the port: goal, decisions, how it is checked, milestones and tasks.
Written 2026-12-30 from a planning session with the user. Target: done on 2027-01-03, without the user.
**The port was finished on 2027-01-01** and MATLAB is out of the repository. This document stays as the record: new
decisions are new rows, and the tables that name MATLAB files say where each part came from.

## Goal

Replace the MATLAB toolkit with a C++ core and a Python package that do the same work, are easier to read
and change, and need no commercial licence. MATLAB leaves the repository at the end.

Why now: the paper ("Optimal Regional LEO Walker NTN Constellation Synthesis", IEEE Access) was returned for
resubmission, with one resubmission allowed. Reviewer 1 points out that the pipeline rests on a commercial
toolbox and that the propagator is not named. Several reviewers ask for runs that are far heavier than the
MATLAB code manages (see "After the port"). The port removes the first problem and makes the second possible.

**Done on 3 January means:** the engine, the paper's figures and tables, and the tests are ported and agree
with the MATLAB reference export on small and medium cases. Re-running the full altitude sweeps is *not*
part of done; it is the first thing to do afterwards.

## Decisions

Each row: what was decided, why, what was rejected. "User" marks an answer the user gave on 2026-12-30.

| # | Decision |
|---|---|
| D1 | **C++ core as a Python module** (user). C++20 kernels in `src/core`, bound with pybind11 as `walkersim._core`. Python does configuration, running, files and every plot. Rejected: separate C++ programs plus Python scripts; Python first with C++ only where slow. |
| D2 | **Scope: the whole engine, and the figures the paper and the report use** (user). Paper first (tier 1), report second (tier 2). Scripts neither uses, and the benchmarks against the MATLAB toolbox, are dropped. The table "What becomes what" is the list. |
| D3 | **One MATLAB export is the reference** (user). `port/export_matlab_reference.m`, run once by the user, writes `port/matlab_reference/`. The tolerance table below is binding; loosening one needs a new decision row that says why. |
| D4 | **Every C++ kernel has a NumPy twin** in `src/walkersim/reference/`, written to be read: the formula as the paper states it. The twin is tested against the MATLAB export, the kernel against the twin on random inputs. Three-way agreement, and the twin doubles as documentation. |
| D5 | **Propagators: two-body Kepler and SGP4** (user). SGP4 is Vallado's public C++ code, vendored in `third_party/`, usable from two-line elements and from mean elements. No numerical J2 propagator; `generate_walker_states.m` is dead code (its `propagate_rk4_j2` was never in the repository) and is dropped. |
| D6 | **A propagator is one small interface**: elements and times in, Earth-fixed positions out, in blocks. The simulator knows nothing else about it. Kepler and SGP4 on the CPU now; a GPU Kepler or GPU SGP4 is a new file behind the same interface, with no change to the simulator (user: expected soon, must be cleanly expandable). |
| D7 | **One Earth-fixed frame conversion, two models** (default and names replaced by D39). MATLAB's fast code `fast_walker_ecef` turns the Earth about its own axis by a sidereal-time formula. `iau_2006` is what MATLAB's `states()` does, identified from the export: two-body motion in the GCRF, rotated with IAU 2006/2000A precession-nutation and the Earth rotation angle, UT1 = UTC, no polar motion (ERFA 2.0.1, vendored unchanged in `third_party/erfa`). It reproduces the toolbox's Earth-fixed positions to 9.8 mm; the rest is MATLAB holding the date in one double. The two models differ by 43 to 47 km, about 0.35 degrees, which is precession since J2000; the 1 km the MATLAB validator allows does not hold. Coverage statistics barely move (worst-UE coverage 98.47 against 98.40 %), but 2 to 5 % of visibility cells differ. MATLAB used the simple rotation in stage 1 only and the toolbox after it. `iau_2006` costs 30 microseconds per time step. Until task 25 the models were called `gmst` and `toolbox`, after MATLAB's code. |
| D8 | **Double precision throughout.** MATLAB held positions in single precision, so a satellite within about 0.001 degrees of the elevation limit can fall on the other side. The tolerance table allows exactly that and no more. |
| D9 | **Results are arrays, not a list of per-UE structs.** `num_visible[ue, time]`, `serving_satellite[ue, time]`, `snr_dB[ue, time]` and so on. The coverage-only path keeps per-UE counts and never stores the matrix, so a check with 21 460 UEs and 21 460 time steps fits in memory. |
| D10 | **Gridsearch: same stages, clean internals** (user). Stages, thresholds (below 99 fails, below 99.9 fails, above 99.999 passes), sample counts and cheapest-first order are kept. Candidates are evaluated tier by tier (all with the same satellite count together), and the search stops after the tier in which the target count is reached. No queues, heartbeats or cancel tokens. *Changes the stage counts in the paper's multi-stage table, because nothing is evaluated speculatively any more.* *Later changed by D36.* |
| D11 | **Every random draw is seeded and recorded.** A candidate's start time comes from the seed and the candidate's index, so a result does not depend on the thread count. MATLAB drew it unseeded on each worker. |
| D12 | **Hardware and threading are out of sight.** One small thread pool in `src/core/machinery/`; kernels in `src/core/physics/` are plain functions on plain data. A lint test fails if a physics file includes threading or machinery headers. No OpenMP dependency. |
| D13 | **Configuration is typed and has units in its names**: `orbit_height_m`, `min_elevation_deg`, `target_PFD_dBW_m2_MHz`. Loaded from TOML; the presets (`regional_delta`, `global_delta`, `star`, `iris2`, `high_precision`) are files in `src/walkersim/presets/` (package data, so an installed wheel has them); `configs/` holds user examples. Rejected: `default_config`'s positional arguments. |
| D14 | **A run writes a folder**: `runs/<name>/` with its `config.toml`, `result.h5` (arrays), `summary.json` (numbers, seed, commit, versions, wall time) and figures. Sweeps checkpoint per altitude and resume. `optimal_constellations.csv` replaces the `.mat`. |
| D15 | **Both Earth radii stay where MATLAB uses them**, under explicit names: 6371 km (link geometry, UE grid) and 6378.137 km (orbits, beams). Numbers then match the reference. Unifying them changes results and is the user's call later. |
| D16 | **Bugs are fixed and logged** (user) in `docs/deviations.md`: what MATLAB did, what the port does, the effect on results. The list found so far is under "Known deviations". |
| D17 | **P.618: convert the two tables, generate new ones with ITU-Rpy** (user). The lookup and its interpolation are ported exactly. ITU-Rpy's values are compared against MATLAB's at the export's spot points and the difference is reported, not hidden. *The export shows MATLAB disagrees with itself: R2026b evaluates P.618-14 with new digital maps and gives 0.83 dB for Aalborg at 12 GHz, 20 degrees, 1 %, where the repository's older Aalborg study has 1.16 dB (20 GHz: 2.79 against 3.97 dB). ITU-Rpy gave 0.81 dB. Compare ITU-Rpy with both and report; which values the paper should use is the user's call.* |
| D18 | **Population data stays outside git.** A rasterio reader for the WorldPop GeoTIFF, its path from the configuration. The cloud cannot download it (`data.worldpop.org` is blocked), so tests use a small synthetic GeoTIFF plus the export's statistics, and the real-file check is a run for the user. |
| D19 | **Maps with Cartopy, 3D view with PyVista** (user). Natural Earth land data downloads in the cloud. Off-screen rendering needs `libosmesa6`, `libegl1`, `libgl1`. |
| D20 | **Figures: the same style rules, a new renderer** (user). One save function. PNG, 300 dpi, 6 x 4 in, Times-like serif, units in parentheses, title-case labels, low is blue and high is yellow (`viridis`; MATLAB's `parula` is not copied), a title that names every parameter that changes the result. Each PNG has a JSON sidecar: command, configuration, commit, seed. |
| D21 | **Naming: idiomatic, with the user's unit rules** (user). Python and C++ conventions (`config.num_planes`), plus: a unit suffix wherever a unit can be mistaken, `PFD`, `dBm`, `MHz`, `Gbps` keep their capitals inside names, `config` is never shortened, every file has a docstring, no numbered or decorative comments. |
| D22 | **Readability is a requirement, not a hope** (user: "human readable and changeable"; Kraken-CRPA is "not too human readable"). The rules are under "Readable code" and a task is not done until a fresh reader passes its files. |
| D23 | **The workflow is Kraken-CRPA's, the code style is not.** `AGENTS.md`, `STATUS.md`, this file, GitHub issues with "done when", `/resume` and `/autonomous` prompts, `make`, `make lint`, `make check`, uv, CMake presets. `tools/tasks.py` talks to GitHub through `gh api`, because cloud sessions refuse gh's other commands. |
| D24 | **The port runs in the cloud on one branch with one pull request into `dev`.** The repository is the memory, so a session on the Yoga or the NUC can take any issue at any time. Rejected for now: everything local (the machines are in use; the server is down). |
| D25 | **MATLAB is removed in the last task**, after everything else passes: every `.m` and `.mat`, including the 73 MB of ITU map files. The README names the last commit that has them. *Later changed by D30.* |
| D26 | **Kernel against twin: 1e-12 relative, plus the rounding of large angles.** The Earth's rotation angle counts every turn of the Earth since J2000 (about 1e5 rad), and a double holds it to 2e-16 of its size, so two correct implementations differ by up to about 1e-10 in direction (0.5 mm at 1000 km) depending on where they round. Seen on CI: 8e-12 on another CPU, 0 locally. The test allows `1e-12 + 4 eps angle`. Rejected: keeping a flat 1e-12, which only passed by chance on one machine. |
| D27 | **SGP4 for a circular Walker design agrees with the toolbox to 30 m, not 10 m.** SGP4 raises a zero eccentricity to 1e-6, so a circular orbit still has a perigee, and where it lies moves the satellite by up to 4e-6 orbit radii along its track. The toolbox puts it at the satellite for 265 of 412 exported satellites and a quarter or half an orbit away for the rest, changing between epochs: the rounding of a zero eccentricity vector. No fixed rule can follow that. The port puts the perigee at the satellite. With the best of the four positions per satellite everything agrees to 0.29 m, and two-line elements agree to 11 mm. Tests assert both, and keep the 10 m as a strict expected failure. *For the user to accept or not; it does not affect coverage statistics.* |
| D28 | **The full simulator agrees with MATLAB to 1.2e-3 dB, not 1e-3, in two cells.** Of the eight exported link runs, six are within the planned 1e-3 dB and 1e-4 relative throughput in every cell (the two example runs: 5.5e-4 dB and 8.3e-5). In the two Ka-band `default_*` runs one cell of 4140 each is just over (1.12e-3 dB; throughput 1.06e-4). MATLAB computed positions and link inputs in single precision; with that rounding imitated all eight runs agree to 2.7e-4 dB and 4e-5. In the three Star `default_*` runs one user has two satellites at exactly the same distance and MATLAB picked the other, again a rounding matter. The port stays in double (D8). The two cells are strict expected failures in the tests. *For the user to accept or not.* |
| D29 | **Extensions after the port** (user, 2026-12-30: "autonomously improve things and add features"). Asked for: separate elevation limits for users and ground stations; optical inter-satellite links with a minimum altitude of the line of sight, default 80 km; logs that say why a constellation did not pass; a stricter run that backs the paper's optimality claim for the review; a swarm of attempts at making the simulation faster, as in Kraken-CRPA; a GPU backend tried on the ThinkPad's integrated GPU. They are milestone M7, tasks 26 to 31. |
| D30 | **The reference data outlives MATLAB.** At cut-over the `.m` files and MATLAB's own `.mat` data go, but the exported reference results stay as test fixtures in a neutral format (`tests/reference/data/`), because every later change (the speed-up attempts, the GPU backend) is checked against them. This narrows D25. |
| D31 | **Cut-over is the last task**, after the extensions, so the MATLAB sources remain at hand as the specification while the kernels are still being changed. |
| D32 | **Defaults for the new features, chosen by the orchestrator**: ground stations default to 10 degrees minimum elevation; inter-satellite links default to the grid topology (two neighbours in the plane, one in each adjacent plane, none across a Walker Star seam), 80 km minimum grazing altitude, no range limit; the service requirement defaults to `users_only`, so existing results do not change. Each is one line in the configuration. *Later changed by D43.* |
| D33 | **The design shown for an altitude** is, among the passing designs of the smallest size, the one with the fewest planes **that tolerates an error in inclination**: it lies in a band of at least three neighbouring inclinations that all pass (0.09 degrees either side in the paper's grid). Of equally few planes the widest band counts, and in it the middle design. Only where no band is that wide do the fewest planes decide alone. Fewer planes mean fewer launches, but no satellite flies at exactly the designed inclination, and a design at the edge of what covers the region may have a gap that the samples missed. At 940 km this shows 8 x 8, which passes over 3.6 degrees, instead of 4 x 16, which passes at a single inclination. Rejected: the widest band regardless of planes, which picks 25 planes of 2 satellites where 10 planes of 5 also pass; the fewest planes regardless of the band, which was the rule until task 26. *Later changed by D42.* |
| D34 | **Polish is part of the work** (user, 2026-12-30: "improve things, review and update as you like ... elegant implementations, uv usage, readme, github ... so its superb"). Beyond the listed tasks the orchestrator may add tasks for documentation, examples, packaging, CI, the reviewers' experiments listed under "After the port", and clean-ups a review finds, each as an issue with a "done when". The rule that no result changes without a logged decision stays. |
| D35 | **Right by default; MATLAB's behaviour only as explicit inputs in the reference tests** (user, 2026-12-30: "if you see something stupid, dont port stupidity, i need you to be intelligent and reflective"). Until the port was proven equal to MATLAB, wrong behaviour was reproduced and logged. That proof exists. From now on a kernel implements the physics on explicit inputs, the package's default is the correct thing, and a reference test reproduces MATLAB by handing the kernel MATLAB's inputs. No option in the package is named after MATLAB or after a bug. Every change is a row in `docs/deviations.md` with its measured effect. This replaces "kept so results match" in D15 and in earlier deviation rows. Rejected: flags like `matlab_compatible` inside the kernels, which would keep the wrong behaviour one switch away and clutter the physics. |
| D36 | **A candidate is rejected at its first witnessed gap, and accepted only without any, from several start times.** Continuous coverage is the requirement, so one uncovered sample is a proof of failure. MATLAB's stage thresholds (99, 99.9, above 99.999 %) let candidates continue that had already been seen to fail, could accept a candidate with a known gap, and rested acceptance on one random start time (the paper's 50 satellites at 1060 km pass the last stage from 44 of 100 start times, `data/certificate/false_acceptance.csv`). The stages remain as the schedule of samples, coarse first. The paper's thresholds stay available as explicit stage settings for the reference test and for regenerating the paper's table. This sharpens D10. |
| D37 | **The Earth-frame models are named for what they are**: `iau_2006` (was `toolbox`) and `equator_of_date` (D39; the earlier `gmst`, then `sidereal_rotation`, was MATLAB's variant of it and left the package). MATLAB's names mean nothing once MATLAB is gone. |
| D38 | **The ThinkPad is the machine for heavy runs** (user: "If you can run things on the thinkpad please just do"). The cloud container has 4 cores shared by all workers; the ThinkPad has 12 threads and the WorldPop raster. Its clone follows the port branch by fast-forward to a named commit; results come back through git. Background commands there end after 30 minutes, so long runs must be resumable. |
| D39 | **Orbital elements refer to the Earth's own equator; the default Earth frame is a plain rotation about the Earth's axis.** MATLAB's toolbox reads a constellation's elements in the celestial frame of the year 2000 and applies precession and nutation, so a "polar" orbit misses today's pole by 0.142 degrees and every result depends on the calendar year. A constellation is designed and launched relative to the Earth as it is. Default model `equator_of_date`: the inertial axes are the Earth's equator and rotation axis at the epoch, and the Earth turns by the Earth rotation angle at its true rate. `iau_2006` stays for elements that really are given in the celestial frame, and is what the reference tests against the toolbox use. MATLAB's fast code is the same kind of rotation with its own two constants, handed in by its reference test, so `sidereal_rotation` leaves the package (D35). Side effect: a time step costs a rotation instead of the precession-nutation series, which was 80 % of a detailed run. This replaces the default in D7. Found by the worker on task 33 (designs proven to cover about the Earth's axis had holes of 0.003 to 0.019 degrees in the tilted frame). |
| D40 | **Coverage is decided exactly where the model allows it; sampling is for the rest.** The sampled test places users on a few parallels (22 in the last stage, 1.4 degrees apart). A Walker design's gaps return at fixed latitudes in bands of at most 1.3 degrees (mostly 0.3 to 1 degree) high, so a gap between two rows is never seen, however long the simulation: 38 of the paper's 71 Deltas have such gaps, and the paper's 99 % confidence does not apply to them (`docs/certificate.md`). For circular two-body orbits about the Earth's own axis and a band of latitudes, all time is one angle (the phase of the constellation) and every longitude always holds a user, so the lowest margin over latitude, longitude and phase can be bounded by branch and bound with a proven rate of change. That check takes 0.02 to 1 s per design. It becomes the acceptance test of `synthesize numerical` (task 34): the sampled first stage only rejects, which is certain, and whatever survives is proven or refuted exactly. Where the exact check does not apply (SGP4, ground-station and link requirements, regions that are not bands), the configuration must ask for the sampled test by name; nothing falls back silently. Rejected: more users or more time steps (the gap is found only if a row happens to lie in it); keeping the exact check as an audit beside a search that is known to accept gaps. Found by the workers on tasks 29 and 33. *Later changed by D47 and D57 (how the search asks) and D60 (the search without a grid; `synthesize numerical` in this row is today's `synthesize grid`).* |
| D41 | **Sampled users each stand on their own latitude.** Rings of users on common parallels are the worst sample of a system whose gaps follow parallels. The sampled stages use an equal-area spiral with both edges of the band included (measured in task 34 on the 520 km design 17 x 9, which has a gap: rings accept it from 17 of 20 start times, the spiral from 0 of 20). The ring grid stays for the figures and the link simulation that show it. Task 34. |
| D42 | **The design shown for an altitude is the one with the largest proven margin** among the covering designs of the smallest size, where margins exist (replaces the inclination-band proxy of D33, which stays for sampled results). The margin is what real orbits use up: a satellite 7 km lower loses 0.07 to 0.10 degrees of footprint radius, more than the margin of many minimal designs. Planes and phasing of every covering design are listed with their margins, so a reader who values fewer planes can choose. Task 34. *Later changed by D60 (of several smallest designs: the fewest planes first).* |
| D43 | **Backhaul: what is configured is what is required.** A satellite can serve a user only while it reaches the ground network. One optional table `[backhaul]` says how: none (every satellite serves, as before), ground stations only (a bent pipe: a station must see the satellite, at or above the station's own minimum elevation, default 10 degrees), or ground stations and inter-satellite links (links must connect it to a satellite that a station sees). An optical link exists while its line of sight stays 80 km above the WGS84 ellipsoid (default) and within an optional range; topologies are lists of satellite pairs (`grid`, `grid_and_seam`, `all_in_view`). The kernels are handed only the satellites that can serve, so nothing changes or slows without a backhaul. Rejected: a separate requirement switch, which could contradict the stations and links; a mask inside the kernels, which made plain counting a third slower. This replaces the requirement names of D32 as settings; they remain as labels in results. |
| D44 | **A grid link goes to the satellite of the next plane that is nearest on average over an orbit**, in closed form, so inclination and phasing are respected and a Walker Delta's ring of planes closes correctly. Rejected: nearest at the epoch, or the same slot number. No links cross the seam of a Walker Star unless `grid_and_seam` asks for them. |
| D45 | **With a backhaul, coverage is sampled, and no orbit height rules out designs at another.** Ground stations stand at fixed longitudes, so the exact check (D40) and the shortcut "a gap at one height is a gap below" do not hold. Such results say that a pass is evidence, not proof. |
| D46 | **The GPU counts visible satellites and nothing else, in single precision with a proven error bound and a recount in double.** Measured when it was built: counting is the time (31 s for 21 460 users by 21 460 steps by 60 satellites), positions are 0.1 to 1 % of it, so a GPU propagator would save nothing; this narrows D6. Since the processor kernel leaves out satellites nobody can see, the same case takes 4.1 s on four processor threads, of which about 1.7 s (positions, reading back, adding up) stays on the processor with a GPU too: a GPU can now gain at most about 2.4 times until the adding up moves to the device. The owner's integrated Intel GPU has no double precision. The device computes how far each satellite stands above the elevation limit in metres; the error of that length is bounded by 20 x 2^-24 x (satellite + user distance from the Earth's centre), 16 m at 1000 km; every cell with a satellite closer to the limit than that (1.1e-4 of the cells) is counted again by the double-precision kernel. Every count equals the processor's, so D8 holds for results. OpenCL, as a separate optional module `walkersim._gpu` built by `make gpu`; `_core` is the same with and without it. The device is an argument (`--device gpu`), like the number of threads, because it does not change a result. Rejected: emulated double precision (slow, not conformant); accepting small differences; SYCL (no Ubuntu package); a GPU link budget for now (its results are decibels and need a tolerance decision first). Not verified on a real GPU: see `docs/gpu.md` for the two lines to run on the ThinkPad. |
| D47 | **The exact search asks one question per candidate.** Every candidate goes to the exact check, whose first 64 points (a third on each edge of the band) are the quick look that rejects 92 to 99 % of them; each rejection is confirmed by the simulation kernel at the place and time found, so it does not rest on the branch and bound. Measured per height against "sampled first stage, then exact": 2 to 3.6 times slower (500 km: 84 to 107 s against 33 to 42 s), about a minute on a whole sweep, which takes 1.5 to 2 minutes for the Deltas and half a minute for the Stars on three processes. Accepted for having one kind of test to explain. Processes, not threads: with three threads the check was slower than with one. This narrows D40. *Later changed by D57.* |
| D48 | **A design the exact check cannot decide does not cover.** Undecided means a lowest margin of 0 to within 1e-7 degrees (a centimetre), or no answer after 2 million points (an ordinary design takes about 10 000). It is counted and reported separately and tried again at the next lower height. None occurs in the stored sweeps or the certificate. Found by the referee of the proof: the check had no limit, and degenerate designs ran for minutes. |
| D49 | **The configuration of a search must name its verification**, `exact` or `sampled`; there is no default, so an old or incomplete file is refused and not guessed. `exact` is refused, with every reason and the way out, for SGP4, `iau_2006`, a longitude box, a backhaul, and coverage thresholds. `user_layout = "rings"` exists only as the record of the paper's rule; `spiral` is the default of the sampled test (D41). |
| D50 | **The referee's verdict is part of the evidence** (`docs/certificate.md`, "Independent check"). An agent that had not written the code attacked the exact check with code of its own: all 71 verdicts on the paper's designs reproduced, 284 tightest exact designs without a gap, 64 828 smaller designs none covering, 268 awkward random cases none refuted, the bound derived again. Four faults outside the paper's range were found and fixed (minimum elevation 0, non-integer phasing, the rate of the axis allowance, no limit). Work that a published claim rests on gets such a referee before it is called done. A second referee (31 December) attacked what was added after the first: the bound below the horizon held (18.2 million moves and 60 000 boxes without a violation; 928 designs end to end, no "covered" refuted), and so did the stored sweeps at ten heights and all eight verdicts on Table 5. It found three faults: the "smallest Star" of `docs/baseline.md` was not the smallest at 570 and 720 km (133 and 95 satellites cover, not 138 and 96; one plane spacing was tried per layout) and smaller Stars exist with a free stagger between planes (56 instead of 60 at 1050 and 1060 km); input that is not a number was certified as covered (fixed, task 38); and the corrected 700 km composite is proven for its start date only. A third referee examined the search without steps (D54) and the numbers of task 37: the argument held (27 million random moves without a violation of the rate; 580 random layouts, about 55 000 layouts below the reported minima and 816 covering designs without a disagreement; 136 stored rows recomputed without a difference). It found that the generated Table 5 rounded inclinations to whole degrees, so that seven printed designs had gaps of up to 0.26 degrees: the paper's own fault, made again (task 43). A fourth referee attacked the faster search (D57): 25 800 rejected candidates recomputed with its own code, none with a satellite at or above the limit; nine searches equal to a check of every candidate, with one and two processes and after a stop and resume; the C++ kernel within 4e-13 of an independent formula; the branch and bound unchanged by the diff. One error: an undecided middle candidate passed "undecided" on to neighbours that have a clear gap, so the count of undecided designs could be too high (task 49); nothing was called covering wrongly. A fifth referee attacked the search over three open angles behind the smallest Star with the Delta's freedoms: the bound on moves in 384 000 changes without a violation, and its own branch and bound over all 1106 cases of layout and height without a disagreement; no wrong count, design or comparison number; sentences that said too much are corrected. A sixth referee attacked "at least k satellites" (D58): the rates hold for every satellite at every elevation (9.1 million moves, largest ratio 0.99900, the built-in allowance), the kernel agrees with a plain sort to 4.7e-13 with ties and with k above the number of satellites, 465 designs end to end (240 Deltas, 225 Stars, k = 1 to 4, polar caps, the equator, the globe) without a refuted verdict, 13 964 shared gaps recomputed. The check and the grid search held. What is built around them did not: `certify every-layout` ignored k after two tasks were merged a few hours apart (56 where 98 is right), and `nearest-miss` and the website's sentences spoke of one satellite (tasks 52 and 58). A seventh referee attacked the main search without a grid (D60) with a search and a check of its own: 190 requests compared row by row without a wrong smallest size, 1 635 printed or stored designs covering as written, the four weakest steps (the quick look, the size bound, the image of a band in the north, the monotony in height) derived again. Three faults at the edges: with both kinds a row of the table can be unproven (one was wrong), undecided layouts can go unmentioned, and an undecided control check crashed one request (task 60). An eighth referee attacked the best-elevation search (D58, D62) and the fixes of task 60 with its own orbits and search: 197 requests, 376 658 layouts asked at the "none reaches" side without one that covers, 1431 stated designs without a gap, 285 stops with resume; about 105 requests with both kinds for the main search without a beaten or missing line. No wrong elevation and no wrong smallest size; one sentence that is false in ordinary use ("exactly N satellites cannot be arranged" where a limit of planes is the reason), one crash and two faults that need forcing (task 63). |
| D51 | **Layers point one way, and the document that says so is tested.** `docs/conventions.md` holds the table of who may import whom; `tests/test_layers.py` reads it. Geometry that both the propagation and the synthesis need (plane spacing, the view from a satellite, frequency reuse) is a package of its own. User distributions are a registry like the propagators, so a new one is a module and one line. Lookup tables and speed tricks of the beam gain live in `machinery/`; `physics/beam_gain` is the formula of one beam. No frequency-band preset: one file says everything about a run, and `configs/` has examples at 2.2, 12 and 20 GHz. |
| D52 | **One time grid, without an option.** A simulation of duration T with step dt looks at 0, dt, 2 dt, ... up to T, and at T itself only if it falls on the grid. MATLAB's toolbox added T as an extra, shorter step when it did not, and the package had a public setting `include_stop_time` for that; it is gone (D35), and the reference tests hand in MATLAB's steps themselves. Effect: the sampled stages 1 and 2 have 17 and 273 steps instead of 18 and 274; the exact sweeps are identical at all 142 heights; the paper's rule gives the same designs at 1000 and 1200 km (500 and 700 km not repeated). |
| D53 | **Everything a user needs is on the command line.** `walkersim atmosphere CONFIG --output FILE` makes the P.618 table for a simulation's frequency and region (the error about a missing table names it); `walkersim certify CHECK` runs the checks behind `docs/certificate.md`, and `walkersim certify baseline` the Star baseline. |
| D54 | **A minimum is stated with its family, and the grid is not part of the proof where it need not be.** `walkersim certify every-layout` settles every value of a layout's open angle from a few checks: a gap of depth m at one inclination (or plane spacing of a Star) is a gap for every angle nearer than m divided by the proven rate, so the smallest Walker Delta of any number of planes and any inclination is found without steps, faster than the grid. Alternatives: finer grids (never finished, and silent about more than 25 planes), or stating the minimum "of the grid" only. Every document names the family of each count (grid Delta, any Delta, half-stagger Star); "the smallest Walker Star" and "like-for-like" are not written. The argument was refereed (D50, the third and fifth referees). Where a document writes "the smallest Walker Star", it names the family's limits beside it: equal spacing, one shift, inclination 80 to 100 degrees. |
| D55 | **A design is printed so that it covers as printed.** A table gets a design from one function (`plotting/stated_design.py`), which rounds the inclination only as far as the exact check still proves coverage (at least two decimals) and always gives the phasing; a test reads every generated table back and decides each design. Text (a title, a message, a log) states the stored value in full (`angle_text.py`): six decimals can already lose a design at the edge of coverage (22 x 8 at 500.03 km covers at 80.82448057 degrees and has a gap at 80.824481). Found by the third referee: the generated Table 5 rounded to whole degrees, and seven printed designs had gaps of up to 0.26 degrees, the paper's own fault made again. Table 5 uses one limit of inclination, 82 degrees, at every height (the paper's 80 cannot be global from 500 km); only 1000 km changes, from 176 to 175 satellites. |
| D56 | **The website is the command line with a queue in front** (user, 31 December: a site where one puts in a configuration and gets the figures, mainly for orbital synthesis, with a queue for several users, to be hosted on the tower with its GPU, testable before the tower is up). A job is one `walkersim` command run in its own process; a result page shows an ordinary result folder. The service adds no physics, search or plotting of its own, so what the tests prove of the commands holds for the site, and everything but the tower's GPU runs on any machine with `walkersim serve`. The queue is SQLite in the data folder and survives a restart; the next job is the oldest of the visitor who has waited longest. A configuration is text from a stranger: it goes through the package's loader, may name no file on the server, and is refused above a cost limit. The site is for the public internet under its own domain and for people who are not engineers (user, 31 December: "Everybody also non technical users should be able to use it"; "This is not for paper, this is for usefulness"): the first page asks in plain words where coverage is needed, how high a satellite must stand and how high it flies, and answers in words before numbers; the configuration as text is the advanced view of the same thing. When the processor limits the service, more moves to the GPU, the exact search first (user: "maybe even all"; another algorithm that fits a GPU better is welcome), as long as the answer stays proven (task 46). Alternatives: a notebook server (no queue, arbitrary code from strangers), a separate web application that calls the library in its own process (a second code path, and one crash takes all jobs with it), a task broker such as Celery with Redis (two more services for a queue of minutes-long jobs on one machine). |
| D57 | **The candidates of a layout are decided together** (narrows D47). Under 1 % of a search was proof; the rest was rejecting about 100 000 far too small candidates one by one. Now the middle inclination of a layout (equal planes, satellites per plane and phasing) gets the exact check; if it has a gap, the simulation looks at that place and time for every other inclination of the layout, and one that has no satellite there by more than 1e-6 degrees, beyond the rounding of the computed sine (2e-13 degrees at 20 degrees of elevation, up to 5e-6 at the zenith), is rejected on that direct evidence. A candidate is called covering only after an exact check of its own, and every gap on record was seen by the simulation, at the time on record, which is stored unrounded since task 49; nothing is concluded from one candidate about another. The points of the check are evaluated by a C++ kernel with its NumPy twin; the branch and bound is unchanged. Measured on one process on a busy machine: one height 34 to 43 s before, 1.0 to 1.9 s now; eight heights 173 to 271 s, now 6.5 to 12.8 s; both stored sweeps regenerate to the same designs with margins equal to 1e-13 degrees. Alternatives tried and dropped, with numbers in `docs/performance.md`: the deepest gap to share (slower), gaps of other layouts (records would depend on the number of processes), skipping sizes by area (needs its own proof), crossing points of footprint edges (the ellipsoid leaves margins below about 0.2 degrees open). **A GPU adds nothing noticeable to such a request** (the arithmetic it could take is 0.06 s of 1.0 s); the kernel for it exists and gives identical verdicts on a processor's OpenCL, and should pay from about a thousand satellites, unmeasured. Next: every inclination of a layout settled without a grid as the main search (D54), which costs about the same and finds 175 satellites where a grid of whole degrees finds 182 (0 to 30 degrees N, 500 km). |
| D58 | **Three more questions the search answers** (user, 31 December: "I want a multiple choice option for regions where you can include several countries at once and it will take the lowest and highest latitudes. I want multiple overlay option where at least x satellites are beyond y elevation at all times. I want another version where we find the constellation with highest minimum elevation given a specific number of satellites and region"). Several places give one band, from the smallest to the largest distance from the equator, because the same satellites serve a band north and south alike (website; task 53). At least k satellites: the exact check looks at the k-th highest satellite instead of the highest, because the k-th highest of functions that each change by at most a rate changes by at most that rate, so the proof carries over and k is one number in the requirement (task 54; refereed before it is trusted). The best elevation for N satellites: the largest e at which some design of at most N covers, with both sides proven, built on the main search (task 55, after tasks 52 and 54). |
| D59 | **The website uses the words of the field and explains them in one place** (user, 31 December: "for the non technical part, I want the correct words. so shells instead of rings, inclination instead of tilt, but i want a tab thats called orbital mechanics 101 that explains these. default it should be closed"). The first version taught a vocabulary of its own (rings, tilt, criss-cross rings, strip) so that nobody met a term; a person who learns "inclination" here can read anything else about satellites afterwards. The pages say orbital plane, inclination, orbit height, minimum elevation, footprint, Walker Delta and Walker Star, shell; a section "Orbital mechanics 101", closed by default, explains each, and a term in the text links to its entry. One correction to the example: a ring is an orbital plane; a shell is all satellites of one orbit height and inclination, here the whole constellation. Each term is defined once in the code, so that it can be changed in one line (task 56); the user confirmed "orbital plane". Later the same day he asked that the kind of constellation be a question of the first page, that the places show a few common choices and at most the five closest matches while a chosen place stays chosen, and that the 101 show three things with moving pictures (task 57): the Earth turns under a low orbit, so coverage is a band of latitudes and one region needs orbits synchronised with the Earth's rotation (the geostationary orbit, too low in the sky at high latitudes; highly elliptical and geosynchronous orbits; families with repeating ground tracks such as the Flower Constellations); the Earth's flattening (J2) turns every orbital plane at a rate set by height and inclination, so only planes that share both stay in step, which is why a Walker shell is the building block of Starlink, Kuiper and OneWeb; and an elliptical orbit keeps its apogee over one latitude only at the critical inclination of 63.4 degrees. |
| D60 | **The main search has no grid, and its answer is a choice** (task 52; narrows D42). `walkersim synthesize numerical` takes sizes from a proven lower bound upwards, in every number of planes and phasing, and settles every inclination of a layout (for a Star: every plane distance) with proof. It returns the designs that none beats in both satellites and planes, up to twice the smallest size, with angles of few decimals, proven as printed (D55): fewer satellites against fewer planes, and so fewer launches. Of several smallest designs it takes the one with the fewest planes, then the largest margin found. Limits of planes and inclination exist only if a person sets them, and the result names them. The first number comes after about a second (Greenland at 1000 km: 45 satellites in 9 planes, down to 68 in 2; the grid of the website gave 46 in 23 planes). The paper's grid search is `walkersim synthesize grid`; a file names its search by its `task`, and each command refuses the other's file. Stars are half-stagger polar ones; the near-polar family costs about a hundred times more and stays in `certify every-layout`. The number of satellites in view travels in the zone (D58). Alternatives: one command that picks the search from the file (the answer would not say which search was run); the largest margin among all smallest designs (hides that fewer planes do); near-polar Stars by default (smaller at 5 of 71 heights). Refereed by the seventh referee before the website asked it; its three findings at the edges are fixed (task 60). |
| D61 | **The website never starts a search that cannot finish without saying so, and a stopped search is a result** (task 59). The site asks the search without a grid (D60) and shows its choice of planes against satellites. The default is as many planes as it takes; only where the estimate says that search would not finish within the time limit does the site set a limit of 25 planes, and it says so before the search and beside the result. Of the 405 combinations the first page offers, 287 finish without a limit, 70 with the site's limit, and 48 are expected to run out of time, which the page says before the click. A search that is stopped shows what is proven until then (a number that is enough, whether fewer may be, up to which size nothing covers), written to disk by the search as it goes. The first number is called "enough", and "fewer are not enough" only when no kind could still be smaller. Alternatives: refusing the 48 (a visitor then learns nothing where a partial answer is true and useful); a silent limit of planes (three readers were misled by one). *Later changed by D62 (the best elevation: refused, not stopped).* |
| D62 | **For the best elevation, a number of satellites that cannot be finished is refused, not stopped** (task 61; the exception to D61). The website's second question, "How good can N satellites be?", shares its form with the first; from a result of either the other is one click. A stopped search for the smallest number still states something true and useful (N are enough). A stopped search for the best elevation states a number far below the truth: after 8.5 minutes, 500 satellites over the whole Earth from 550 km had 13 degrees, where a finished search gives 19.5 for 250. So the site refuses a number it could not finish even from one height with 25 planes and names the largest it can do (Greenland about 390, the whole Earth 240, the tropics 200). Alternative: showing the stopped value with a warning (a number on a page is quoted without its warning). |
| D63 | **What "proven" means is defined once, and every statement of it says what it holds for** (tasks 64 and 65, after two cold reads and a visitors' read on 1 January). The command line's report and the website's sentences had each decided for themselves what a result proves, and had drifted apart: a page could say "with 1 to 6 planes none is enough" where 5 planes were never shown to fail. Now each such decision is a property of the result classes (`synthesis/smallest/search_result.py`, `synthesis/best_elevation/search_result.py`) with its own test, and both writers ask it; a stored result that lacks a field a proof reads is refused instead of being read with a default. Every "This is proven" says beside it what it holds for: circular orbits of equal height, every satellite working. It also says what satellites 7 km lower would cost (the swing of a well-kept orbit from the Earth's J3 term; an orbit left alone swings about twice as far; `smallest/lower_orbits.py`), marks each design whose margin is smaller than that loss, and names the minimum elevation to ask for instead. What a design has to spare is printed rounded down and what it would lose rounded up; the comparison uses the unrounded values. Not chosen: a required margin as a new input (asking for a higher elevation is the same thing and needs no new concept); leaving the caveat in the engineers' part (the sentence people quote is the one in the open). The 7 km shows the size of the effect and is not a bound: drag, station keeping and failed satellites are not modelled. |
| D64 | **SGP4 is a choice of the synthesis; it runs the grid search around the proven answer, and its result is evidence shown beside the proof** (user, 2027-01-01: "an option to synthesize using sgp4 propagator for the gridsearch. It cannot be too expensive"; task 66). Nothing is proven with SGP4: the proof is a calculation for circles (D40), and for SGP4's orbits there is only the sampled test. (Not because they never repeat: without drag, and begun on their frozen orbit as here, a satellite's height depends only on where it is on its orbit, and all planes drift alike. A proof for such orbits is an idea, not a plan.) A sampled grid search costs the same with either propagator (measured on the paper's grid at 1000 km: 12.5 s with circles, 12.8 s with SGP4, one thread; propagation is about 2 % of it), so what must be kept small is the grid. The site therefore first runs the search for perfect circles, which takes a second or two, and lays the SGP4 grid around its designs; the page shows the SGP4 answer, the proven answer for circles, and what the exact check says of the SGP4 design on circles. As built (task 66): `walkersim synthesize numerical --test-with-sgp4`; the grid reaches from 10 % below the smallest proven number of satellites to 25 % above, over up to 25 planes and 5 degrees of inclination to either side in steps of 1/8 degree, and stops at the first size that passes; the design shown is then looked at from 2146 places over 16 days from each of 20 start times, because three start times let a design with a gap of 0.03 degrees pass every second time. With SGP4 north and south are not alike (J3), so a southern band is tested in the south and a band on both sides in the north, the harder one. Measured on one processor: Greenland 3.5 s for the proof and 7.8 s for the test (45 satellites both ways), the paper's region 2.7 and 6.8 s (56 both ways), the whole Earth at 550 km 183 and 27 s (252 both ways), Greenland at 550 km 18 and 32 s (118 on circles, 126 with SGP4). Not chosen: a grid from fixed ranges as in the paper (too large for an arbitrary region, and silent about what it leaves out); SGP4 only as a one-day simulation of the proven design (a check, not a synthesis; the owner asked for the search); a GPU SGP4 (would gain nothing here; open implementations exist, some under licences that do not fit this repository's). |

## Architecture

```
src/core/                     C++20, namespace walkersim
  physics/                    plain functions on plain data, one file per subject
    walker_elements           Walker Delta and Walker Star orbital elements (seam ratio, stagger)
    visibility, visible_region  elevation, visible count, serving satellite; where a satellite can be seen from
    link_budget, beam_gain    path loss, steering loss, noise, SINR; array and element pattern
    receive_antenna, throughput, atmosphere
    inter_satellite_links, backhaul   which links exist; which satellites reach a gateway
    geodesy, satellite_frame  the ellipsoid; the axes a satellite's beams are fixed to
  propagation/
    propagator.hpp            the interface: positions_ecef(times) -> block of positions
    kepler_cpu, sgp4_cpu      today's two backends (sgp4_mean_elements, sgp4_records, teme serve the second)
    earth_frame               inertial to Earth-fixed, models equator_of_date and iau_2006
  machinery/                  how a kernel is made fast, nothing physical: thread pool, time blocks,
                              nearby and usable satellites, beam and channel tables
  gpu/                        the optional OpenCL module walkersim._gpu (D46)
  simulate, first_gap, beam_signals, simulate_link   put physics and machinery together, read top to bottom
  bindings*.cpp               pybind11 module walkersim._core, one file per subject
src/walkersim/                Python package; its layers and what may import what: docs/conventions.md, "Layers"
  constants, geodesy, geometry/, users/   numbers, closed formulas, places on the ground
  config/                     typed configuration with units and plausible ranges; presets/ holds the defaults
  coverage, propagation, backhaul, link/  who sees which satellite; the downlink
  reference/                  NumPy twins of every kernel
  results, simulate           one simulation and its run folder
  exact_coverage/             the proof that a constellation covers a band of latitudes at all times (D40)
  synthesis/                  analytical designs; smallest/ (the search without a grid, D60); best_elevation/
                              (D58); the paper's grid search and its sweeps; `explain`
  certification/              the experiments behind docs/certificate.md and docs/baseline.md
  plotting/                   style, one module per figure, the 3D viewer
  web/                        the website: a queue in front of the commands (D56); the top layer, beside cli
  cli                         walkersim simulate | synthesize | figure | view | atmosphere | certify | serve
configs/                      example configurations (TOML)
data/                         results the package made: sweeps, gridsearch, certificate, baseline, benchmarks;
                              converted P.618 tables
tests/                        mirrors src/walkersim; tests/reference/ compares with the MATLAB export
third_party/                  Vallado's SGP4 and ERFA, unchanged
tools/                        tasks.py (the issues), benchmark.py, gpu_benchmark.py
docs/                         conventions, api, findings, deviations, certificate, baseline, performance, gpu
```

The simulator's main loop is the model for how everything should read:

```
for each block of time steps:
    positions = propagator.positions_ecef(block)        # backend chosen by configuration
    visibility.accumulate(positions, users, result)     # threads live inside, not here
```

### Readable code

Binding for every file in `src/`.

- A reader who knows the physics but not the language's tricks can follow a kernel from top to bottom.
- A file does one thing and stays under about 300 lines; a function under about 50.
- Names say what they hold, with units. No abbreviations beyond the listed ones (`ue`, `sat`, `PFD`, `SINR`, `ecef`).
- Each public function's docstring states the formula or the source it implements (paper equation, SMAD,
  ITU-R recommendation, 3GPP report).
- C++ stays plain: functions and structs, `std::span` and `std::vector`. No template metaprogramming, no
  macros, no inheritance except the propagator interface.
- Threads, memory layout, batching and backends never appear in a physics file (D12).
- Path handling, argument parsing and file discovery live in helpers, so the technical code is what you see.
- Comments explain what a block is for. No numbering, no banners, no notes about past fixes.
- **Cold read.** Before a task closes, an agent that has not seen the code reads each new file and must
  explain it back; anything it gets wrong or cannot follow is rewritten.

## How the port is checked

| What | Compared with | Tolerance |
|---|---|---|
| Analytical Walker Star counts | export `analytical_star` | exact integers |
| UE grids | export `ue_grids` | 1e-12 degrees, exact count |
| Tx gain, PFD power | export `link_scalars` | 1e-9 dB |
| Beam grids | export `beam_grids` | centres 1e-12, EIRP 1e-9 dB, neighbour lists exact |
| Kepler, MATLAB's rotation handed in as two numbers | export `propagation` fast-math positions | 0.05 m |
| Kepler and SGP4, inertial | export `propagation` toolbox inertial | 1 m (Kepler: 2.5e-7 m; SGP4 from two-line elements: 1.9 mm; SGP4 for a circular design: 30 m, D27) |
| Kepler and SGP4, Earth-fixed | export `propagation` toolbox ECEF | 10 m target (Kepler: 9.8 mm; SGP4 from two-line elements: 11 mm; SGP4 for a circular design: 30 m, D27) |
| Visible-satellite matrix | export `simulator_geometry` | equal, except cells with a satellite within 0.001 degrees of the limit; at most 1e-5 of cells |
| Link budget kernels | export `link_kernels` | 1e-6 dB, serving beam exact |
| Full simulator with link | export `simulator_link` | 1e-3 dB, throughput 1e-4 relative (measured: 5.5e-4 dB and 8.3e-5 on the example runs; two cells of the Ka default runs at 1.12e-3 dB and 1.06e-4, D28) |
| P.618 lookup | export `link_kernels` P.618 case | 1e-5 dB |
| P.618 generation (ITU-Rpy) | export `p618` | reported; a difference above 0.5 dB is a finding for the user |
| Gridsearch stages | export `gridsearch_ladder` | same pass or fail per candidate and stage, except coverage within one sample of a threshold |
| Gridsearch search logic | brute force over a small grid | identical result, for 1, 2 and 4 threads |
| C++ kernel | its NumPy twin, random inputs | 1e-12 relative; Earth-fixed positions add the rounding of the Earth's rotation angle (D26) |

A test without its reference file is reported as *skipped, no reference*. It is never counted as passed.

## What becomes what

| MATLAB | Becomes | Note |
|---|---|---|
| `Constellation_simulator.m` | `simulate.py` + `src/core/simulate`, `physics/visibility` | toolbox and fast-math backends become one Kepler propagator |
| `fast_walker_ecef.m`, `generate_walker_star_scenario.m` | `physics/walker_elements`, `propagation/kepler_cpu`, `earth_frame` | the seam-ratio code exists three times in MATLAB, once here |
| `generate_walker_states.m` | dropped | dead code (D5) |
| `calculate_walker_star.m`, `analytical_walker_star_synthesis.m` | `synthesis/analytical.py`, `walkersim synthesize analytical` | |
| `gridsearch.m`, `run_altitude_sweep.m`, `synthesis_preset.m`, `numerical_walker_synthesis.m`, `run_single_gridsearch.m`, `CancelToken.m` | `synthesis/gridsearch.py`, `sweep.py`, `presets/*.toml`, `walkersim synthesize grid` (the main search, `synthesize numerical`, has no grid since D60) | D10, D11 |
| `default_config.m`, `run_constellation_simulation_example.m` | `config/`, `presets/default_*.toml`, `configs/*.toml` | |
| `link_calc_matrix.m`, `beam_gain_and_interference.m`, `calculate_throughput_matrix.m`, `PFD_calc.m`, `get_adjusted_tx_gain.m`, `gain_from_nadir_beam_size.m` | `physics/link_budget`, `beam_gain`, `throughput`; `link/pfd.py`, `tx_gain.py` | |
| `calculate_hexagonal_beams.m`, `calculate_oneweb_beams.m` | `link/beams.py` | set-up code, Python |
| `generate_p618_lookup_table.m`, the two lookup `.mat` | `link/p618.py`, `data/p618/*.h5` | D17 |
| `generate_equal_area_ues.m`, `generate_population_ues.m`, `generate_random_ues.m` | `users/` | D18 |
| `plot_simulation.m` | `plotting/figures/run_figures.py` and its `run_*` modules, `walkersim figure run` | the standard figures of a run |
| `show_constellation.m` | `plotting/viewer.py`, `walkersim view` | D19 |
| `useful_formulas.m` | `geometry/satellite_view.py`, `link/pfd.py`, `link/tx_gain.py`, with tests | |
| `validators/validate_*.m`, `smoke_test.m` | the test suite | |
| `validators/benchmark_*.m`, `updateLiveScriptProgress.m`, `path_setup.m` | dropped | they measure or serve MATLAB |
| `validators/diagnose_coverage_gap.m`, `analyse_low_snr.m` | `walkersim` diagnostics, tier 2 | |
| `functions/data/maps.mat`, `p836.mat`, `p837.mat`, `p840.mat` | removed | ITU-Rpy brings its own maps |

Every figure and table, with its exact file names, inputs and command name, is in `docs/figures.md`. The three
sections below are the summary.

### Tier 1: the paper's figures and tables

| In the paper | MATLAB source | Needs |
|---|---|---|
| `WGS84.png`, altitude against latitude | `plot_circular_orbit_altitude.m` | Kepler, geodetic conversion |
| `roi.png` | `plot_roi.m` | Cartopy |
| `Optimal-Walker-Star.png` | `old/find_valid_walker_star.m` (removed in `8617e38`); same data as `analytical_walker_star_synthesis.m` | analytical synthesis |
| `num_plane_sats_per_plane.png`, `inclination.png`, `phasing.png` | `plot_gridsearch.m` | a gridsearch of its own at 1000 km with a target of 500 candidates, not a step of the sweep |
| `Comparison_Delta_Star.png`, comparison table, multi-stage table | `plot_sweep_delta.m` | the Walker Delta sweep: designs in git history (below), stage counts and times missing |
| `WalkerStarValidation.png` | `plot_sweep_star.m` | a Walker Star sweep, missing |
| `Coverage_vs_Population_1000km.png`, global constellation table | `compare_constellation_population_coverage.m` | visibility curves, population profile and designs already stored in the repository |
| Search-space table, filter-stage table | typed by hand from the `regional_delta` preset | the preset |
| Four tikz drawings; `flowdiagram.png` ("Block diagram of the MATLAB toolkit") | drawn by hand | the user redraws the block diagram; not code |

The paper's 71 Walker Delta designs are in `optimal_constellations.mat` at commit `5ac575c`. They match the paper's
comparison table and its reduced-grid count exactly, so the comparison figure and table can be checked against them.
Other figures that need a sweep are proven on a reduced sweep in the port. The full 71-altitude sweeps are the
user's run afterwards, or a later session's.

### Tier 2: the report's figures

| In the report | MATLAB source | Needs |
|---|---|---|
| Four Delta sweep plots (inclination, architecture, planes, phasing); two rows of the comparison table | `plot_sweep_delta.m` | the same designs from git history |
| 3D views of Star and Delta at 700 and 1000 km | `plot_constellation_comparison.m`, `show_constellation.m` | the same designs, viewer |
| Mean satellites in view, Star and Delta | `plot_star_vs_delta_comparison.m`, `plot_simulation.m` | one simulation each |
| Seam tracks and seam gap; inclined Walker Star | `plot_seam_geometry.m`; `plot_sweep_star_inclined.m` | closed form |
| Steering loss; Tx gain against altitude; coverage area (two); payload power | `plot_steering_loss.m`, `plot_tx_gain_vs_altitude.m`, `plot_coverage_area_vs_altitude.m`, `plot_payload_power_model.m` | link helpers, hexagonal beam grid |
| Elevation histogram | `plot_simulation.m`, not `plot_elevation_histogram.m` | one simulation |
| P.618 map and Aalborg study | `plot_p618_lookup_map.m`, `plot_p618_aalborg_study.m` | P.618 tables |
| Beams on Earth, full and zoomed | `plot_beams_on_earth.m` | hexagonal beam grid at 550 km and 37 dBi, not the script's present values |
| Population density | `plot_population_density.m` | WorldPop raster |
| UE distributions and throughput statistics, population and uniform | `compare_ue_distribution.m`, `plot_simulation.m` | WorldPop raster, simulator with link |
| Satellite utilisation; beam load, full and zoomed | `plot_beam_utilization.m` | WorldPop raster, simulator |
| Worst-case interference for reuse 1 and 3; array pattern | `plot_interference.m` | simulator with link |
| Altitude over time and over latitude; propagator table | `plot_altitude_vs_latitude.m`, `plot_delta_altitude_spread.m` | Kepler, SGP4, geodetic conversion |
| Three coverage-gap views | not found: screenshots of the MATLAB viewer | viewer; an example gap, since the settings are unknown |

The altitude figures and the propagator table also use MATLAB's numerical propagator. They are regenerated with
Kepler and SGP4 only, and the report keeps its existing image and numbers for the third.

Not code: the report's block diagram, one tikz drawing, and two frequency-reuse images copied from 3GPP TR 38.821.
Not reproducible: the two timing tables (`aer()` speed-up, worker scaling) from `benchmark_simulator_speed.m`,
which D2 drops; whether to keep the old numbers or time the new code is the user's choice.

Not ported unless the user asks, because neither paper nor report uses them: `compare_iris2_europe.m`,
`plot_beamgrid.m`, `plot_oneweb_beamgrid_example.m`, `plot_elevation_histogram.m`, `plot_frozen_eccentricity.m`,
`plot_orbit_asymmetry.m`, `plot_star_altitude_spread.m`, the plots of `plot_delta_altitude_spread.m`,
`plot_oneweb_tle_altitude.m` and its Python twin, `summarize_sweep.m` (a duplicate of the tables in
`plot_sweep_delta.m`).

## Known deviations

Every place where the port does something else than MATLAB is logged in `docs/deviations.md`, with its effect
on results. What the port found that matters for the paper is in `docs/findings.md`.

## Milestones

| | Milestone | Passes when |
|---|---|---|
| M0 | Bootstrap | `make`, `make lint`, `make check` are green on an empty core; the reference loader lists every exported file; the issues exist and `STATUS.md` indexes them |
| M1 | Geometry | elements, Kepler, frames, SGP4, UE grids, analytical synthesis and the visibility kernel meet the tolerance table |
| M2 | Simulator | coverage and the full link budget meet the tolerance table; a run writes its folder |
| M3 | Synthesis | the ladder matches; the search equals brute force on a small grid for 1, 2 and 4 threads; a sweep resumes after being killed; a real 1000 km regional search runs here, its time and result recorded |
| M4 | Paper figures | every tier-1 figure and table comes from one command each |
| M5 | Report figures and viewer | tier 2, the standard figures of a run, the 3D view on screen and off screen |
| M7 | Extensions (D29) | ground stations and inter-satellite links as requirements; rejection reasons in the logs; the stricter check for the review written up; the speed-up attempts recorded; a GPU backend that gives the CPU's counts |
| M6 | Cut-over | a fresh clone builds and passes; the README's quick start runs as written; no `.m` or `.mat` is left; `docs/deviations.md` is complete; the final report is written |
| M8 | Website (D56) | `walkersim serve` on a fresh clone lets a person queue a search from a browser and see its figures; two visitors are served in fair order; a restart loses nothing; then the same on the tower with its GPU |

Rough pace: M0 and M1 on 31 December, M2 and M3 on 1 January, M4 and M5 on 2 January, M6 and slack on
3 January. If time runs short, tier 2 is what slips, never the tolerance table.

## Tasks

One GitHub issue each, with this "done when". Tasks in the same milestone that do not depend on each other
run in parallel.

| # | Task | M | After | Done when |
|---|---|---|---|---|
| 1 | Workflow files: `AGENTS.md` (from this plan's rules), `STATUS.md`, `README.md` skeleton, `/resume` and `/autonomous` prompts, `tools/tasks.py` on `gh api`, `docs/conventions.md` | M0 | | a new session can start from `/resume` alone |
| 2 | Build: uv project, CMake presets, pybind11, `make`, `make lint` (ruff, clang-format, the physics-include check), `make check`, CI workflow if the push is allowed; a new `.gitignore` (today's ignores every `.json` and `.png`) | M0 | | an empty `_core` imports; all three commands are green |
| 3 | Reference loader and inventory; convert the P.618 tables and `optimal_constellations` | M0 | | `tests/reference/` loads every export file or reports it missing by name |
| 4 | Confirm the figure inventory against both paper repositories | M0 | | tier 1 and tier 2 tables in this file are corrected |
| 5 | Constants, typed configuration, presets as TOML | M1 | 2 | every MATLAB preset loads and round-trips |
| 6 | Walker elements, Delta and Star; WGS84 geodetic conversion | M1 | 2 | twin and kernel agree with the export's initial positions |
| 7 | Kepler propagator, the propagator interface, the simple Earth rotation | M1 | 6 | 0.05 m against fast-math positions |
| 8 | The `iau_2006` frame: find and reproduce what `states()` returns | M1 | 7 | 10 m against toolbox positions at both epochs, or a decision row |
| 9 | SGP4 from two-line and from mean elements | M1 | 7 | tolerance table rows for SGP4 |
| 10 | UE grids: equal-area, random; population reader on a synthetic GeoTIFF | M1 | 2 | export `ue_grids`; population statistics when the export has them |
| 11 | Analytical Walker Star synthesis | M1 | 5 | exact counts over the altitude sweep |
| 12 | Visibility kernel, coverage-only and full, with the thread pool | M1 | 7 | export `simulator_geometry`; counts-only run of 21 460 x 21 460 stays under 2 GB |
| 13 | Tx gain, PFD, link geometry helpers; hexagonal and OneWeb beam grids | M2 | 5 | export `link_scalars`, `beam_grids` |
| 14 | Beam gain and interference, link budget, throughput | M2 | 13 | export `link_kernels` |
| 15 | P.618 lookup, and generation with ITU-Rpy | M2 | 3 | lookup within 1e-5 dB; the comparison report exists |
| 16 | The simulator end to end and run folders | M2 | 12, 14 | export `simulator_link`; a run can be reread from disk |
| 17 | Gridsearch in tiers with seeded start times | M3 | 12 | ladder, brute force, thread-count tests |
| 18 | Altitude sweep with checkpoint and resume; `optimal_constellations.csv` | M3 | 17 | killed and resumed sweep equals an uninterrupted one |
| 19 | Plot style, the save function, sidecars | M4 | 2 | a test fails on a `savefig` anywhere else |
| 20 | Tier-1 figures and tables | M4 | 3, 11, 18, 19 | one command per figure; tables as `.tex` |
| 21 | Standard figures of a run (`plot_simulation`) | M5 | 16, 19 | maps and statistics from a run folder |
| 22 | 3D viewer | M5 | 7, 19 | interactive locally, PNG off screen |
| 23 | Tier-2 figures | M5 | 16, 19 | each listed figure, or a line saying why not |
| 25 | One pass over public names, and one propagator factory (from the cold read; issue 26) | M6 | 18, 20, 23 | no old name left; a new propagator backend touches its own files and three registration points |
| 26 | Reject at the first witnessed gap, and say where and when; accept only without any gap from several start times (D36) | M7 | 25 | a rejected candidate can be explained from the stored result alone; the paper's rule still reproducible |
| 27 | Ground stations with their own elevation limit; service requirement `ground_station_in_view` | M7 | 26 | `users_only` results unchanged; bent-pipe run equals its twin |
| 28 | Optical inter-satellite links: minimum grazing altitude (80 km), topologies, service requirement `ground_station_through_links` | M7 | 27 | kernel equals twin; a known broken link behaves as expected |
| 29 | A stricter check of the selected designs for the review: f_A = f_T = 1e-4, the exact worst point per time step, planted gaps; `docs/certificate.md` | M7 | 25 | every selected design of both sweeps has a recorded verdict |
| 30 | Benchmark, then a swarm of speed-up attempts in generations; `docs/performance.md` | M7 | 28 | at least eight ideas tried and recorded; faster with identical results |
| 31 | A GPU backend for Kepler and visibility; benchmark on the ThinkPad's integrated GPU | M7 | 30 | the CPU's counts on the GPU; the default build unchanged |
| 32 | The link budget as it should be: beams fixed to the satellite, band divided by the reuse factor, interference from every visible satellite, proper reuse patterns, one Earth (D35; issue 33) | M7 | 25 | eight points done with measured effect; reference tests green through explicit inputs |
| 33 | Geometry and synthesis right by default: full analytical search, consistent seam, region masks as data, and which baseline formula is right (D35; issue 34) | M7 | 25, 29 | eight points done; baseline comparison written up |
| 34 | The search decides coverage exactly (D40 to D42): the exact check as the acceptance test of the grid search (then `synthesize numerical`, today `synthesize grid`), sampled users on their own latitudes, the shown design by margin; both sweeps made again (issue 35) | M7 | 29 | the stored sweeps equal the exact counts at all 71 heights; no stored design has a gap |
| 35 | First use without stumbling: plausible ranges with hints, a README quick start, errors that name the way out, one spelling per option, a readable search log, `rx_antenna` (issue 36) | M7 | 33 | each stumble of the fresh-eyes review run again and gone |
| 36 | Structure pass after the second cold read: beam-gain tables out of `physics/`, SGP4 file split, MATLAB-only settings out of the public configuration, layers one way, registries for user distributions (issue 37) | M7 | 28, 34, 35 | a fresh reader explains each touched file back; results bit-identical |
| 37 | The reviewers' experiments with the exact search: minimum elevations of 10 and 30 degrees, Table 5 searched again, the grid's part in the minimum (issue 38) | M7 | 34 | results stored with their commands; figures and the corrected table from `walkersim figure` |
| 38 | The exact check refuses input it cannot decide (second referee; issue 39) | M7 | 34 | every such input raises; no stored result changes |
| 39 | What the cold read of the C++ core found: indices checked at the bindings, one meaning of "no interference", true comments (issue 40) | M7 | 36 | each point done or with a reason; results unchanged |
| 40 | What the cold read of the Python package found: `explain` returns the search's users, guides that hold when followed, messages (issue 41) | M7 | 36 | each point done or with a reason; results unchanged |
| 41 | The smallest Walker Star with the Delta's freedoms: shift between planes and near-polar inclination open, with proof where it can be had (issue 42) | M7 | 37 | stored for the 71 heights with what is proven; documents name the family |
| 42 | A result folder is never overwritten by another command; the exact check refuses parts that disagree (issue 43) | M7 | 38, 40 | each fault reproduced as a test; no stored result changes |
| 43 | A table prints a design so that it covers as printed; sentences trimmed to what the third referee could confirm (issue 44) | M7 | 37 | every generated table is read back and decided by the exact check |
| 44 | What the cold read of 31 December's files found (issue 45) | M7 | 39, 42, 43 | each point done or with a reason; results unchanged |
| 45 | A website for orbital synthesis: configurations in, figures out, with a queue (D56; issue 46) | M8 | 40, 42 | a search queued from a browser shows its result; fair order; a restart loses nothing; refusals tested |
| 46 | What a search costs and how to make it fast: a better algorithm, then C++, then a GPU, with identical verdicts (issue 47) | M8 | 34, 41 | each idea with its numbers; a processor kernel in and faster, a GPU kernel right under PoCL |
| 47 | The website withstands what the security review did to it: no range built before its size is known, results not pushed out by jobs that never ran, the request size, the disk, public settings with a limit per address (issue 48) | M8 | 45 | each attack of the review is a test that fails before and passes after |
| 48 | The website as a first visitor met it: both arrangements searched by default, a near miss under "Why not fewer?", an honest wait, plain words, guides for adding a question and a kind of job (issue 49) | M8 | 47 | each finding of the first-use read fixed or answered; a fresh reader tries it again |
| 49 | What the fourth referee found in the faster search: undecided not copied onto clear gaps, a stored gap that is a gap at its stored time, the shortcut's own limit near the zenith (issue 50) | M8 | 46 | the referee's constructed cases as tests; stored sweeps regenerate equal |
| 50 | Ready for the tower: a load test with its numbers, a service unit, a health page, one page to put the site online under a domain (issue 51) | M8 | 47 | the load test has run here; the page can be followed without knowing the code; what was run and what was not is stated |
| 51 | The website as its second visitors met it: the limit of rings is never a silent reason for an answer, the examples load, results that do not contradict themselves (issue 52) | M8 | 48 | each finding fixed or answered; the journalist's search gets a number |
| 52 | The main search without a grid: smallest size first, every layout and every inclination, a design stored at an inclination of few decimals that is proven after rounding; the website asks it (D54, D57; issue 53, waits for task 41); for each number of planes the fewest satellites, so that a person can trade launches against satellites | M8 | 41, 46 | no answer depends on a limit of planes or a step of inclination unless a person set one |
| 53 | Several places at once on the website: one strip from the lowest to the highest latitude (D58; issue 54) | M8 | 51 | Denmark, Norway and Iceland chosen in one go give one answer |
| 54 | At least k satellites at once, proven: the exact check for the k-th highest satellite, through the requirement into every search (D58; issue 55) | M8 | 46, 49 | k = 1 unchanged to the last bit; k = 2 to 4 confirmed by brute force; refereed |
| 55 | The best a given number of satellites can do: the highest guaranteed elevation, with both sides proven, on the command line and the website (D58; issue 56) | M8 | 52, 54 | the paper's region with 56 satellites at 1000 km answered with both sides |
| 56 | The words of the field on the website, and "Orbital mechanics 101" (D59; issue 57) | M8 | 53 | every term on a visitor's page opens its explanation; the section is closed until asked for |
| 57 | Three moving pictures for "Orbital mechanics 101": the Earth turning under an orbit, planes drifting apart under J2, the apogee that stays at 63.4 degrees; made by commands from tested formulas (D59; issue 58) | M8 | 56 | each number in a loop has its test; the loops are in the 101 |
| 58 | At least k satellites on the website and in everything that states a result: the question on the first page, sentences and pictures that carry the number, the nearest miss for k (issue 59) | M8 | 54, 56 | a search for two is about two in every sentence and picture; the referee's false statements are tests |
| 59 | The website asks the search without a grid and shows the choice of planes against satellites; honest progress; a result at the time limit; the cost estimate for this search (issue 60) | M8 | 52, 58 | Greenland reads "45 satellites in 9 orbital planes" with the choice down to 2; no page speaks of a limit nobody set |
| 60 | What the seventh referee found in the main search: rows proven against both kinds, undecided layouts never passed over, no crash on an undecided control check (issue 61) | M8 | 52 | the referee's three cases are tests that failed before |
| 61 | The website's second question: how good can N satellites be? The highest guaranteed elevation in words, pictures and numbers; from either question's result the other is one click (issue 62) | M8 | 55, 59 | 56 satellites for the paper's region read 20.39 degrees with the proof's other side |
| 62 | The documents agree with the data, each other and the code: what an audit found that recomputed their numbers from the stored files (issue 63) | M6 | all of M7 and M8 | each item corrected or answered; the cut-over plan rehearsed again |
| 63 | What the eighth referee found in the best-elevation search: no "cannot" where the truth is "not among those searched" or "not decided"; a raised limit is printed; no crash on a Star with plane distance 0 (issue 64) | M8 | 55, 61 | the referee's cases are tests that failed before |
| 64 | What the last cold read found: each decision of a result once, asked by the command's report and by the website's words; no sentence beyond its proof (issue 65) | M8 | 61, 63 | each finding fixed or answered; the false sentences are tests that failed before |
| 65 | What the read of the result classes found: the report for several orbit heights asks the search-wide answer; a stored file without a field fails instead of reading as "nothing undecided"; every property that says "proven" has its own test (issue 66) | M8 | 64 | each finding fixed or answered |
| 66 | SGP4 as a choice of the synthesis, on the website and the command line (D64; issue 67) | M8 | 65 | a visitor chooses SGP4 and gets, within a minute, an answer that says what was tested, beside the proven one |
| 67 | Orbital mechanics 101 shows why north and south are not alike: the flattening (J2), then the slow build-up from J3, with a moving picture (issue 68) | M8 | 57, 65 | every number of the entry computed in a test; the direction verified against SGP4 |
| 24 | README, `docs/deviations.md`, remove MATLAB (reference data kept as fixtures, D30), final report | M6 | all, last (D31) | M6's pass line |

## Working unattended

- **The repository is the memory.** `STATUS.md` says where things stand, the issues hold the tasks, this file
  the reasons. Nothing that matters lives only in a chat.
- **One branch, one pull request into `dev`.** Push after every finished task. Never force-push, never amend
  a pushed commit, never push to `dev`.
- **Never ask.** Decide, write the assumption into the issue and the commit, and go on. A decision that is
  the user's (a result that changes, a tolerance that cannot be met, anything in "After the port") goes into
  `STATUS.md` under "Needs the user" with the question and the options, and that line of work stops while
  the others continue.
- **One orchestrator, up to four workers.** The session itself plans, hands out issues, reviews and merges;
  it writes no kernel or figure code. Each task is done by a worker subagent, one per issue, in its own
  worktree, on the worker model named in the message that starts the session. A worker gets the issue, the
  files it may touch and the rules of this file, and returns a branch with `make check` green.
- **If GitHub refuses pull requests or issues** (it refused the pull request for this plan with "Resource not
  accessible by integration"), do not stop: keep pushing the branch, keep each task as a file in
  `port/tasks/` with the same content an issue would have, and say so at the top of `STATUS.md`.
- **Never make a test pass by weakening it.** Not by loosening a tolerance, skipping, or editing reference
  data. A tolerance that cannot be met is a finding: measure it, write the decision row, mark it for the user.
- **Never invent reference numbers.** If `port/matlab_reference/` is missing, write twins and kernels from
  the MATLAB source, test them against each other and against the data already in the repository, and report
  the reference tests as skipped.
- **Do not touch the paper repositories.** They are read to learn which figures are needed.
- **MATLAB files stay until task 24.**
- **Report**: `STATUS.md` "Now" is rewritten at every milestone; the pull request description carries the
  same summary. The final report lists what landed, what was measured against the reference with the numbers,
  every deviation, what is skipped and why, and what the user must run.

## Reference data (done on 2026-12-30)

`port/export_matlab_reference.m` was run on MATLAB R2026b Update 4 (Linux) with the Satellite Communications,
Aerospace, Mapping, Parallel Computing and Statistics toolboxes. `port/matlab_reference/export_log.txt` lists
every section; `environment.mat` records the versions.

- The engine needs the **Aerospace Toolbox** as well (`lla2ecef`, `walkerDelta`); the README does not list it.
- **P.618** was evaluated with MathWorks' P.618-14 digital maps, which R2026a and later require and which
  are not in the repository (see D17).
- **Skipped:** `sweep_results`. The folder `simulation_output/` with the sweeps' run folders was not on the
  machine, so stage counts and timings of the paper's filtering table cannot be checked.
- **The paper's Walker Delta sweep is in git history** (`5ac575c:optimal_constellations.mat`): the selected
  Delta and Star design for all 71 altitudes. It is extracted to `data/paper_delta_sweep.csv`, which the
  paper's comparison figure and table are drawn from and checked against.
- To repeat one section: `EXPORT_SECTIONS=<name> matlab -batch "run('port/export_matlab_reference.m')"`.

The files under `port/` named in this plan are in the history: `git show 6195ee4:port/<file>`.

## After the port (not part of done; each is the user's decision)

The reviewers ask for runs the new code is built to make possible. Those marked done were made on 30 and
31 December; what each means for the text of the paper stays the user's decision (`STATUS.md`, "Needs the user").

- **Exact baseline** (done: `docs/baseline.md`). Recompute the street-of-coverage count with the exact spherical plane spacing
  (reviewer 1: at 1200 km it admits 48 satellites against the table's 52).
- **Stricter verification** (done: `docs/certificate.md`, and replaced by the exact check) of the selected designs: f_A = f_T = 1e-4, which is 21 460 UEs by 21 460 time
  steps, or the largest uncovered cap per time step (reviewers 1 and 3).
- **Confidence check** (done: `data/certificate/`, planted gaps). Repeated simulations with planted coverage gaps, to test the claimed 99 %
  (reviewer 3).
- **Other elevation limits**, 10 and 30 degrees (reviewer 3) (done: `data/reviewer_experiments/elevation_limits/`).
- **Finer independent validation** of the Delta designs: more UEs, shorter time step (reviewer 3) (done, by the
  exact check for all places and times, and by seven referees with code of their own).
- **Use the link modules in a result**, ranking candidates by them, or trim the abstract (reviewer 1).
- **Name the propagator** and replace "MATLAB toolkit" and the block diagram in the text (reviewer 1).
- Re-run the full sweeps and regenerate every tier-1 figure and table from the new code (done: `data/sweeps/`,
  `walkersim figure`).
