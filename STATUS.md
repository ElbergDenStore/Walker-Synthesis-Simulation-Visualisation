# Status

Last updated: 2026-12-31. Branch: `claude/inspiring-bell-p4sltp`, pull request 1 into `dev`.

## Standing instructions from the user

- 2026-12-30, evening: "please just improve things, review and update as you like. Dont stop before 18.00
  tomorrow, just autonomously continue, plan, think about elegant implementations, uv usage, readme, github
  whatever so its superb when i look at it tomorrow and especially 3 of january. If you can run things on the
  thinkpad please just do, dont ask me."
- 2026-12-31: "I have a dream of hosting a website where you can input configs and it will produce the relevant
  plots. It should also have a queue when more users are requesting results. In the end it should be hosted on
  the tower with a super strong gpu. But many things should be possible to test before tower is up again." And:
  "Website mainly for orbital synthesis." Then: "If we ever get bottlenecked by cpu we move more to gpu. Maybe
  even all. If another algoritm is more fit for gpu im interested. This is not for paper, this is for
  usefulness. Im thinking of buying a domain to host onto. Everybody also non technical users should be able
  to use it." Hence D56 and milestone M8.
- 2026-12-31, afternoon: "I want a multiple choice option for regions where you can include several countries
  at once and it will take the lowest and highest latitudes. I want multiple overlay option where at least x
  satellites are beyond y elevation at all times. I want another version where we find the constellation with
  highest minimum elevation given a specific number of satellites and region." Hence D58 and tasks 53 to 55.
- 2026-12-31, later: "Nordic countries from denmark to 90 degrees should be a region." "It should be mirrored
  around equator for the Denmark new zealand one." "I think the mirror area is cool in general as it shows
  theres really no land below -57 degrees for example." (all in task 53.) "for the non technical part, I want
  the correct words. so shells instead of rings, inclination instead of tilt, but i want a tab thats called
  orbital mechanics 101 that explains these. default it should be closed." (D59, task 56.)
- 2026-12-31, evening: the kind of constellation choosable on the first page; common places first and at most
  five matches while typing, a chosen place stays chosen; the 101 to show with moving pictures why coverage
  is zonal, why all planes share height and inclination (J2), and the 63.4 degrees of elliptical orbits; "it
  should be correct but also simple enough for people to understand" (D59, tasks 56 and 57).
- 2026-12-30, later: "if you see something stupid, dont port stupidity, i need you to be intelligent and
  reflective not just doing tasks fast. This is what the subagents are for, you need to think." Hence D35 and
  D36 in `PLAN.md`: right by default, MATLAB's behaviour only as explicit inputs of the reference tests.
- So: work on unattended until at least 18:00 on 31 December; never ask; the ThinkPad (clone at
  `~/Walker-Synthesis-Simulation-Visualisation`, MATLAB R2026b in `~/MATLAB/R2026b`, the WorldPop raster in
  the clone's `functions/data/`) may be used without asking. Decisions that are the user's still go under
  "Needs the user" and do not block the rest.

## Now

- The port's engine and every figure of the paper and the report are done and checked against MATLAB.
- Since then the package was made right where MATLAB was not (D35): the link budget, the geometry of the
  Walker Star, the analytical baseline, and the axes in which orbits are given (D39).
- **The search now proves its result.** Coverage of a latitude band by circular orbits is decided exactly
  (D40, D47); both stored sweeps and the 1000 km search were made again and no stored design has a gap. An
  independent referee attacked the proof and could not break it for anything the paper uses (D50).
- **What that means for the paper** is under "Needs the user", the first five points: 38 of the 71 published
  Walker Deltas have gaps, the saving of Delta over Star shrinks and depends on the minimum elevation, Table 5
  has corrected counts, and "smallest" needs its limits named. `docs/findings.md` is written for the
  resubmission; `docs/certificate.md` and `docs/baseline.md` for the answer to the reviewers.
- **The experiments the reviewers asked for are done** (task 37, `data/reviewer_experiments/`): minimum
  elevations of 10 and 30 degrees, a corrected Table 5, and a search that leaves nothing between the steps of
  the grid (`walkersim certify every-layout`).
- Two readers with fresh eyes went through the C++ core and the Python package on 31 December; what they found
  is fixed (tasks 39, 40 and 42), and so is what the third referee found (task 43).
- **The website exists** (D56, `docs/server.md`): `uv run walkersim serve`, then a browser. A visitor says in
  plain words where coverage is needed, how much of the sky is free and how high the satellites fly, waits in a
  fair queue that survives a restart, and reads the smallest constellation in words, pictures and, for
  engineers, numbers. A security review found no way to read files, run commands, inject script or touch
  another visitor's job; what it found against availability is fixed and tested, each attack as a test, and
  `walkersim serve --public` behind nginx was run here (`docs/server.md`). **Before it faces the internet it
  still needs** the steps on the real machine: `docs/server.md`, "On your own machine under your own domain",
  is the page to follow (ten steps; the service file was run under a real systemd on a fresh Ubuntu built here,
  nginx and HTTPS with a self-made certificate too; the router, a real certificate and a tunnel were not), and
  the load test repeated there. Measured here behind nginx with 3 jobs at once on a busy 4-processor machine:
  60 visitors within a minute all got a result, the median wait for the number 63 s; the queue fills between
  60 and 150 visitors a minute; the pictures, not the searches, are what limits it. What its first visitor found is fixed (task 48): tilted rings and
  rings over the poles are both searched and the smaller is shown, the page opens as soon as the number is known
  (Greenland after 1.7 s, the pictures within 12 s), pictures and sentences use plain words, and "Why not
  fewer?" shows the nearest miss. A second reader tried it as a teacher, a journalist and an engineer: the
  teacher got her answer; the journalist was told "None was enough" for the whole Earth at 550 km with a
  blocked view, where 510 satellites are enough, because the first page allowed 12 rings without saying so.
  Fixed (task 51): 25 rings, a marked box and one click for more whenever a limit of rings shaped the answer,
  the two arrangements named and drawn (criss-cross and side-by-side rings), the examples load, and the
  engineers' figures are drawn when asked for, which takes a third off an ordinary job. The limit itself goes
  with #53.
  Several places can be chosen at once (task 53): they are combined by their distance from the equator, because
  the same satellites serve a strip north and south alike (Denmark with New Zealand: 34.4 to 57.8 degrees, 63
  satellites); every map shows the mirror strip and says what it holds; "The Nordic countries up to the North
  Pole" is a place.
  The site is now "Optimal Walker Constellation Synthesis" and speaks the field's language (D59, task 56):
  orbital plane, inclination, orbit height, minimum elevation, footprint, Walker Delta and Walker Star, each
  linked to its entry in "Orbital mechanics 101", a closed section on every page with 16 entries; the kind of
  constellation is a question of the first page; places show eight common choices and at most five matches.
- **A search is 9 to 35 times faster with the same answers** (D57, `docs/performance.md`): one orbit height in
  1.0 to 1.9 s where it took 34 to 43 s, on one process of a busy machine. The gain is the algorithm (the
  candidates of a layout are decided together) and a C++ kernel for the points of the proof; the proof itself is
  unchanged. A fourth referee attacked the new part and found no wrong "covering", no lost design and no wrong
  gap in 25 800 recomputed rejections and nine brute-force comparisons; one error in the count of undecided
  designs is fixed (task 49), and a gap on record is now a gap at the time on record. A GPU adds nothing noticeable to such a request; its
  kernel exists and awaits a real GPU.
- **At least k satellites at once** is built (D58, task 54) and refereed: the exact check and the grid search
  (`synthesize grid`) held against a sixth referee; `certify every-layout`, `nearest-miss` and the
  website's sentences, which still thought of one satellite, are corrected (tasks 52 and 58). Results: the paper's region at
  1000 km and 20 degrees needs 56, 100, 150 and 189 satellites on the paper's grid for k = 1 to 4 (56, 98, 143
  and 185 with any number of planes). k = 1 is bit-identical to before for 2444 stored designs.
- **The main search has no grid** (D60, task 52): `walkersim synthesize numerical greenland` answers after about a
  second with the smallest constellation and then with the table of planes against satellites (45 in 9 planes
  down to 68 in 2), each row proven as printed. The paper's grid search is `walkersim synthesize grid`. The
  website still asks the grid search; it moves over when a seventh referee has reported (#53 stays open for
  that).
- The website asks how many satellites must always be in view, and every sentence and picture of the answer
  carries the number (task 58). "Orbital mechanics 101" has three moving pictures (task 57).
- A seventh referee compared the main search with its own on 190 requests: no wrong smallest size, and all 1 635
  designs cover as printed. With both kinds searched, a row of the table of planes against satellites can be
  unproven (one was wrong), and an undecided layout can go unmentioned; being fixed (#61).
- **The best a given number of satellites can do** (D58, task 55): `walkersim synthesize best-elevation greenland
  --num-sats 45`. The paper's region at 1000 km with 56 satellites: 20.39 degrees (4 x 14, 76.92 degrees), and
  nothing searched reaches 20.40; with 48 satellites 18.24, with 100 28.52. Not refereed yet; the website does
  not ask it yet.
- **The website asks the new search** (D61, task 59): Greenland reads "45 satellites, 9 orbital planes of 5", with
  the choice down to 68 satellites in 2 planes, each row one tap away; a number that is enough after 1 s, the
  proof that fewer are not after 2 s, the pictures after 10 s. Of the 405 combinations of the first page, 48 are
  expected to run out of time; the page says so beforehand and shows what was proven.
- The seventh referee's findings are fixed (task 60): with both kinds every row of the table is proven against
  both, an undecided layout is always named, and the files say whether a number is the smallest or only the
  smallest so far.
- The website has its second question, "How good can N satellites be?" (D62, task 61): Greenland with 60
  satellites reads 24.99 degrees, with 25.00 as the proven other side, and what fewer planes cost; from a result
  of either question the other is one tap.
- In progress: an eighth referee on the best-elevation search and on the fixes of task 60. Then: the benchmark
  baseline (#31), the cut-over (#25), and a last read of everything by fresh eyes.
- Then: the cut-over (D31; prepared and rehearsed, `port/CUTOVER.md`), and a last read of everything by fresh eyes.

## What works

Commands: `walkersim simulate`, `walkersim synthesize analytical | numerical | table | explain`,
`walkersim figure`, `walkersim view`, `walkersim atmosphere`, `walkersim certify`. `make check` runs lint, the build and about 2680 tests in ten to eighteen minutes, depending on what else runs (51 skip:
47 need the GPU build, 4 lack inputs; 6 are expected failures that document decisions D27 and D28). CI runs the
same on every push, and the GPU build as a second job.

| Part | Against MATLAB |
|---|---|
| Walker elements, Kepler, MATLAB's simple Earth rotation | 2e-9 m (Delta), 0.15 mm (Star) |
| `iau_2006` frame (what MATLAB's toolbox does) | 9.8 mm |
| SGP4 | 11 mm from two-line elements; 30 m for circular designs (D27) |
| Visible satellites per user and time | 1 of 649 000 cells differs |
| Link kernels, given MATLAB's inputs | 4e-13 dB; serving beam exact |
| Full simulator with link, given MATLAB's inputs | 5.5e-4 dB on the example runs; two cells at 1.12e-3 dB (D28) |
| Gridsearch | the reference ladder with zero difference |
| Paper tables 1, 2, 4, 5 from the paper's own sweep | no differing cell |
| UE grids, analytical Walker Star, beam grids, configuration | equal |

By default the package no longer does what MATLAB did where MATLAB was wrong; `docs/deviations.md` lists every
case with its effect, and the reference tests hand the kernels MATLAB's inputs to show that the port can still
reproduce it.

- **Results the package made itself** are in `data/sweeps/` (both 71-altitude sweeps, 1.5 minutes for the
  Deltas and half a minute for the Stars on three processes), `data/gridsearch/` (513 designs at 1000 km),
  `data/baseline/` and `data/certificate/`. Every design in the sweeps is proven to cover, with its margin;
  every smaller design of the grid has a gap that the simulation confirms (`data/sweeps/README.md`, "What is
  proven").
- **Figures:** `walkersim figure --list` names every figure and table of the paper and the report.
  `walkersim figure run RUN` draws the maps and statistics of a simulation folder.
- **Backhaul (D43):** a `[backhaul]` table with ground stations (own minimum elevation, default 10 degrees)
  and optional optical links between satellites (line of sight at least 80 km above the ellipsoid) decides
  which satellites can serve. `configs/arctic_ground_stations.toml` is an example; the viewer draws stations
  and links, the search honours them and says which requirement a rejected design failed.
- **Speed, first round (task 30):** the coverage simulation is about 6 times faster with identical counts
  (each group of 32 neighbouring users is tested only against the satellites that can be above their common
  horizon). The link simulation is not faster: 97 % of it is interference. Twelve attempts with their numbers
  are in `docs/performance.md`, the ones that did not pay included.
- **Benchmark:** `make benchmark` times twelve fixed cases and checks each result before it counts
  (`docs/performance.md`, with a profile and the list of attempts). The stored baseline was taken on a busy
  machine and is provisional.
- **First use:** the README has a quick start that was pasted into a fresh clone; a number in the wrong unit
  is refused with a hint (`orbit_height_m = 1000` asks whether 1000 km was meant).
- **GPU (D46):** `make gpu`, then `walkersim simulate ... --device gpu` counts visible satellites on an OpenCL
  device and gives the processor's counts exactly. Checked here on a processor implementation of OpenCL only;
  it has never run on a real GPU.
- **Ready for cut-over:** MATLAB's reference results are test fixtures in HDF5 (`tests/reference/data/`, equal to
  the `.mat` originals bit for bit), and no test needs a `.mat` file or the MATLAB tree any more. Removing MATLAB
  was rehearsed in a throwaway clone and left `make check` green with no new skip; `port/CUTOVER.md` has the
  commands. Nothing has been removed yet.
- **Why a design fails:** `walkersim synthesize explain` gives the place and time of its first gap and draws it.
- **What the port found** is in `docs/findings.md`; where it differs from MATLAB, in `docs/deviations.md`.

## Next tasks

`python3 tools/tasks.py` shows which are free and what each one waits for. Delete a line when its issue is closed.

M7, extensions asked for on 30 December (D29)
- #31 Benchmark, then a swarm of speed-up attempts (task 30): first round merged; a quiet-machine baseline and
  the stale parts of `docs/performance.md` are left

M8, the website (D56), asked for on 31 December
- #55 At least k satellites at once, proven (task 54)
- #53 The main search without a grid: smallest size first, and the trade of planes against satellites (task 52)

M6, cut-over, last (D31)
- #25 README, deviations, remove MATLAB, final report (task 24)

## Needs the user

Nothing here blocks the work. The first three change what the paper can say.

- **The paper's optimality claim does not hold as written, and can be replaced by a stronger one**
  (`docs/certificate.md`, written for the answer to the reviewers). The sampled test puts its 2146 users on 22
  parallels, 1.4 degrees apart. A Walker design's gaps return at fixed latitudes in bands 0.1 to 1 degree
  high, so a gap between two rows is never seen, however many time steps. Coverage of a latitude band by
  circular orbits can instead be decided exactly: all time is one angle, the phase of the constellation, and a
  branch and bound over latitude, longitude and phase gives the lowest margin with a proven bound. It finds:
  - Every smaller design than the reported one has a gap, at all 71 heights. That half of the claim is proven.
  - 38 of the paper's 71 Walker Deltas have gaps in the paper's own axes. The count changes at 17 heights about
    the Earth's own axis (19 in the axes of the year 2000), by up to 10 satellites; of the heights in the
    paper's table only 700 km changes, from 96 to 100.
  - A strict sampled run as reviewer 1 asked for (f_A = f_T = 1e-4, 460 million samples per design) still
    misses seven of the gaps, one of them 0.078 degrees deep. Planted gaps that the 99 % formula says are found
    98.9 % of the time were found 0 times in 100 in one design.
  **Yours to decide:** whether the paper takes the exact counts and the paragraph offered in the document
  (recommended; the package's search will produce them by default, D40, task 34), and deletes the sentence on
  4.6 million samples and 99 % confidence.
- **The paper's comparison of Delta with Star weakens, and depends on the minimum elevation** (`docs/baseline.md`,
  `data/reviewer_experiments/`). Every number needs the two families named. Mean over the 71 heights, at 20
  degrees:

  | Star | Delta of the paper's grid (up to 25 planes, 70 to 80 degrees) | Delta of any planes and inclination |
  |---|---|---|
  | published formula | 5 % more to 19 % fewer, mean 6.1 % fewer (paper: "3 % more to 19 % fewer") | mean 9.6 % fewer |
  | smallest half-stagger Star (polar, any plane spacing; proven) | 8.3 % more to 12.5 % fewer, mean 2.8 % fewer, nothing saved at 32 heights | 0 to 16.1 % fewer, mean 6.5 %, nothing at 7 |
  | **smallest Star with the Delta's freedoms** (any spacing, any shift between planes, inclination 80 to 100 degrees; proven at all 71 heights, task 41) | **10.2 % more to 12.5 % fewer, mean 2.5 % fewer, nothing saved at 33 heights** | **0 to 16.1 % fewer, mean 6.1 %, nothing at 8** |

  The last row is the fair one, and `docs/baseline.md` recommends it. The free Star is smaller than the
  half-stagger Star at only 5 heights (630, 660, 810, 1050 and 1060 km), so the comparison barely moved and no
  longer needs the words "upper limit" at 20 degrees. From 900 km up the paper's Delta saves 7.1 % on average;
  below 900 km it needs 1.1 % more. A Delta of any number of planes is never larger than the best Star. A fifth
  referee decided all 1106 cases of layout and height again with a program of its own: no disagreement. The
  row is fair to the Star; the paper's grid holds the Delta to steps of inclination, and without the steps
  (still up to 25 planes) the Delta saves -8.3 to 12.5 %, 2.7 % on average.
  At other limits (reviewer 3), any Delta against the half-stagger Star (the free Star was searched at 20
  degrees only, so these stay upper limits): 15.5 % fewer at 10 degrees, 6.5 % at 20, 0.4 % at 30 (nothing at
  39 heights). With up to 25 planes: 12.8, 3.0 and -6.3 %. What decides is the size of the footprint, so "the
  advantage grows above 900 km" is a statement about 20 degrees only. Reviewer 1's 48 satellites at 1200 km are
  a real design. **Yours to decide:** which baseline the paper compares with, and how the conclusion is worded.
- **"Smallest Walker Delta" needs its limits named.** The grid's limit of 25 planes costs up to 11 satellites
  at 53 of 71 heights; the smaller designs mostly have one satellite per plane (700 km: 99 instead of 100). The
  step of inclination costs 2 satellites at 890 and 1040 km and nothing at the paper's four heights; the range
  70 to 80 degrees costs satellites at 660, 840 and 850 km. **Yours to decide:** which limits the paper states
  and why (one satellite per plane may mean one launch per plane).
- **The proof was attacked by seven independent referees and held for everything the paper uses** (D50). The
  first reproduced, with its own code, all 71 verdicts on the paper's designs (38 gaps, 33 covering), found no
  gap in the tightest exact design at any height (284 designs) and no covering design among 64 828 smaller ones.
  It found four faults outside the paper's range; all are fixed. The second attacked what was added after the
  first (the bound below the horizon: 18.2 million moves and 60 000 boxes without a violation; 928 designs end
  to end, no "covered" refuted), the stored sweeps at ten heights and Table 5 (all eight verdicts confirmed).
  It found that the "smallest Star" was not the smallest at 570 and 720 km (corrected: 133 and 95), the free-shift
  Stars above, and that input that is not a number was certified as covered (fixed). The third examined the search without steps and the numbers of task 37 (580 random layouts, about 55 000
  layouts below the reported minima, 816 covering designs, 136 recomputed rows: no disagreement). It found no
  wrong count, but a wrong table: the generated Table 5 rounded inclinations to whole degrees, so that seven
  printed designs had gaps (#44 makes every table print a design that covers as printed, with its phasing).
  **For the paper: quote every design with its phasing and its inclination to two decimals.** Not checked by
  anyone else: the sampled, planted-gap and strict-run numbers. The sentence the paper may rely on is at the end of the "Independent
  check" section of `docs/certificate.md`.
- **Orbits are now given about the Earth's own axis (D39).** MATLAB's toolbox reads a constellation's
  inclination against the celestial equator of the year 2000, which is tilted 0.14 degrees against today's. A
  "polar" orbit then misses the pole and results depend on the calendar year. Some minimal designs cover in
  one set of axes and not in the other (920 km: 64 satellites cover about the Earth's axis, the paper has 68).
  The paper should say which axes it uses; `iau_2006` reproduces the published numbers.
- **The link results of the report change, because the link budget is now right by default (D35).** Beams are
  fixed to the satellite, each beam has its share of the band, interference comes from every satellite in view
  through the user's antenna pattern. Measured with MATLAB's inputs against the package's defaults: Ku example
  77.5 to 24.5 Mbit/s mean throughput and 8.60 to 6.85 dB mean SIR; Ka over 12 h 44.7 to 13.0 Mbit/s; 2.2 GHz
  SIR 8.25 to 0.87 dB. The report's uniform-user figure is reproduced number for number with MATLAB's set-up and
  falls from a mean of 59.3 to 8.8 Mbit/s. `docs/deviations.md` has each change with its effect and the code
  to repeat the comparison. The paper has no link results, so it is not affected.
- **Table 5 has corrected counts** (`docs/findings.md`, finding 5; `walkersim figure table-global-constellations`).
  All four global Walker Deltas of the paper have gaps, and three of the four composites; the second referee
  confirmed all eight verdicts with its own code. Searched again, each count proven minimal within its limits:

  | km | Star | Delta, up to 25 planes | Delta, any planes | Composite, up to 25 planes | Composite, any planes |
  |---|---|---|---|---|---|
  | 500 | 299 | 525 (paper 500) | 365 | 476 (507) | 464 |
  | 700 | 180 | 304 (285) | 216 | 268 (268) | 261 |
  | 1000 | 112 | 175 (169) | 131 | 158 (160) | 157 |
  | 1200 | 84 | 132 (132, other phasing) | 99 | 132 (128) | 125 |

  "Up to 25 planes" also means an inclination of at most 82 degrees at every height (the paper's 80 cannot be
  kept: from 500 km an orbit below 80.3 degrees never sees the pole). The generated table prints each design
  with its phasing and its inclination to two decimals, because the designs rounded to whole degrees have gaps
  (third referee). Several counts hang on margins near 0.001 degrees, 110 m on the ground
  (`data/reviewer_experiments/README.md`, "Narrow margins"): they are minima of the ideal model.
  The Star's lead for global coverage stands. Whether the composite beats the single Delta depends on the limit
  of planes. The paper's 700 km composite covers, but in the paper's axes its margin (0.0009 degrees) is below
  the yearly motion of the Earth's axis (0.0062), so it is proven for the start date only; about the Earth's
  own axis the date does not matter. Only the division at 54.6 degrees was searched. **Yours to decide:** which
  columns the table shows.
- **Which P.618 editions should the paper use?** Nothing is broken: the repository's tables follow the
  previous ITU editions, MATLAB R2026b the current ones, and ITU-Rpy reproduces both. The current editions
  give about 30 % less loss over the Arctic region (Aalborg, 12 GHz, 20 degrees: 0.825 against 1.160 dB).
  `docs/p618_comparison.md` has the numbers and recommends the current editions. The port can generate tables
  for either; none is generated until you choose.
- **The ThinkPad stops answering when nobody is at it.** Commands there that its own Claude Code does not
  approve automatically wait for a click, and time out after 30 minutes. That hit `rm` of a leftover file and
  the command that brings the clone up to date (the long `git diff` listing that must precede a fast-forward).
  The clone is therefore at commit `f1d191c` and has a leftover `port/matlab_reference/historic_sweep.mat`
  that makes one inventory test fail there. Until someone approves prompts on that machine, or its permission
  settings allow these commands, the ThinkPad cannot follow the branch, so four population figures with the
  new link budget and the GPU benchmark wait. Everything else runs in the cloud. (At `f1d191c`, `make check`
  on the ThinkPad passed 948 tests, including the population reader on the real WorldPop raster, and
  `population-density` and `users-population` were drawn there and look right.)
- **The GPU backend waits for two lines on the ThinkPad** (`docs/gpu.md`):
  `sudo apt install intel-opencl-icd ocl-icd-opencl-dev`, then
  `make gpu && uv run --no-sync python -m tools.gpu_benchmark`. The benchmark lists the devices, checks that
  the counts equal the processor's and prints the times. Expect little: the processor kernel became about 6
  times faster after the backend was written (the large case takes 4.1 s on four threads here), and 1.7 s of
  that stays on the processor with a GPU too, so the most a GPU can gain is about 2.4 times.
- **When you merge the pull request, use a merge commit, not a squash.** The reference fixtures and several
  documents name commits that exist only on this branch (`6195ee4`, the MATLAB export) or in the history
  (`235445d`, the last commit of the MATLAB toolkit; `5ac575c`; tag `v1.0.0`). A squash would leave those names
  pointing at nothing. For the same reason a new repository without this history would need the old one online.
- **On the ThinkPad, move the WorldPop raster out of `functions/data/` before you pull the cut-over.** The file
  is untracked there, so removing MATLAB does not delete it, but a later `git clean` would. Point
  `WALKERSIM_WORLDPOP_TIF` at its new place.
- **SGP4 for circular designs agrees with the toolbox to 30 m, not the planned 10 m** (decision D27). The
  toolbox's perigee position for a circular orbit is rounding noise and cannot be followed. Coverage results
  are not affected. Say if you want this looked at further.
- **Other findings that touch the paper** are in `docs/findings.md`: the analytical baseline (the published
  formula is conservative at 14 of 71 heights, reviewer 1's spherical one leaves gaps at 8), reviewer 1's 48
  satellites at 1200 km, and ready-made sentences naming the propagators and frames.
- **Stage counts and timings of the paper's filtering table cannot be checked.** They are only in the
  `plot_data.mat` files of `simulation_output/`, which is on neither machine nor in git. If you have the
  folder, run the export's `sweep_results` section on it (`PLAN.md`, "Reference data").
- **Two report tables time MATLAB itself** (`aer()` speed-up, worker scaling). The port drops those
  benchmarks (D2). Keep the old numbers in the report, or time the new code instead?
- **The report's coverage-gap screenshots** were made by hand in MATLAB's viewer and their settings are not
  recorded. `walkersim synthesize explain ... --draw` now draws the gap of any design; choose one.

## Known issues

- A running C++ simulation cannot be interrupted with Ctrl-C.
