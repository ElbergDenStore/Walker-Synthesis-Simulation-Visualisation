# Status

Last updated: 2027-01-01. Branch: `claude/inspiring-bell-p4sltp`, pull request 1 into `dev`.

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
- 2027-01-01: "For the synthesis i would like an option to synthesize using sgp4 propagator for the gridsearch. It
  cannot be too expensive. Also a gpu sgp4 propagator exists i think." (D64, task 66.)
- 2027-01-01, later: "does 101 show the assymmetry of the real world due to j3 where North hemisphere has satellites
  10 km higher or some shit. J3 builds up slowly. J2 is easy to see and understand" (task 67. On a frozen orbit the
  satellites are lower in the north, not higher: about 7.5 km times the sine of the inclination.)
- 2027-01-01, on SGP4: "I expect sgp4 to include all the perturbations" (it has J2, J3 and J4, and drag is off here;
  the site now says so). Then: "For modelling i don't need any more precision. However, i do want to investigate how
  impossible synchronized orbits are. I saw a plot of solar activity which is impossible to predict but for the same
  satellites in the same walker constellation they will not drift out of phasing while others would. Is it possible
  to evaluate something from historic tles or something or what can we do to show evidence of zonal regions making
  more sense?" (D65, task 68.) The cloud environment was given CelesTrak and Figshare for it.
- 2027-01-01, on the evidence from real constellations: "yes do the search for regional designs too" (D67, task 71).
- 2027-01-01, evening: "please spend way more effort into regional designs, but i dont want it in the website or in
  the paper i think. But i would like to see whats possible. And all real constellations that are regional instead of
  zonal. or syncronised between orbital altitudes and inclinations and so on" (D68, tasks 72 to 76, milestone M10).
- 2026-12-30, later: "if you see something stupid, dont port stupidity, i need you to be intelligent and
  reflective not just doing tasks fast. This is what the subagents are for, you need to think." Hence D35 and
  D36 in `PLAN.md`: right by default, MATLAB's behaviour only as explicit inputs of the reference tests.
- So: work on unattended until at least 18:00 on 31 December; never ask; the ThinkPad (clone at
  `~/Walker-Synthesis-Simulation-Visualisation`, MATLAB R2026b in `~/MATLAB/R2026b`, the WorldPop raster in
  the clone's `functions/data/`, a folder that git no longer tracks) may be used without asking. Decisions that are the user's still go under
  "Needs the user" and do not block the rest.

## Now

**Budget (user, 2 January, about 12:15 UTC): "Please stop working when reaching 95% weekly usage".** The session cannot read the percentage; the user
said it stood at 80 to 89 %. Rule used: the session's own spending estimate was 1905 when that was said; assuming 89 % and that all of the week's usage was
this session, 95 % is reached at about 2030. Stop there: stop the running workers by id, push what is sound, and write what is left here and in the issues.
The week resets on Monday 4 January, 07:00 UTC. No new worker, referee or reader is started unless the spending leaves room for it.

**The regional study is complete (milestone M10, decisions D67 to D72; not in the website or the paper).** Start with
`docs/regional.md`: one page with every kind of design for a region and its price, one overview figure, and links into
the four studies (`docs/regional_designs.md`, `docs/regional_beyond_walker.md`, `docs/regional_ellipses.md`,
`docs/real_regional_constellations.md`). Its numbers are checked against the stored tables by a test, and a referee
compared its first version with the four studies; the corrected version was not read again. In short: in low orbits
the Nordic region gains nothing from a design of its own; a narrow country or a single place saves about a tenth, at
the cost of a plane per satellite, and a little more height does the same; two satellites on ellipses serve the whole
Nordic region for 22.7 to 30.6 dB more loss. **Left undone for want of budget:** the irregular table of
`data/beyond_walker/` was not made again from the committed program (about ten hours); the best pair of shells with
planes in step was not searched; the last round of each study and the corrected page were not read by a fresh reader;
the old trial search (`irregular.py`, `train_cover.py`) is still in the repository; `docs/regional.md` has 163 lines
where about 110 were asked for.

**The port** is done: engine, both propagators, link budget, searches and every figure and table of the paper and
the report, checked against MATLAB (table below). **MATLAB is out of the repository** since 1 January (task 24): no `.m` or
`.mat` file is left, `tests/reference/data/` keeps MATLAB's results for the tests, and the toolkit is in the history
(`git show 235445d:<path>`; release `v1.0.0` is the version the paper cites).

**Right where MATLAB was not** (D35): the link budget, the geometry of the Walker Star, the analytical baseline, and
the axes in which orbits are given (D39). `docs/deviations.md` has each difference with its effect.

**Coverage is proven, not sampled** (D40, D47, D57). The exact check decides for all places and all time whether a
Walker constellation of circular orbits covers a band of latitudes, with at least k satellites in view (D58). Eight
independent referees attacked it and the searches built on it with code of their own; their verdicts and the faults
they found are in `docs/certificate.md`. An eighth compared the best-elevation search with its own on 197
requests: no wrong elevation and no wrong other side; the one sentence that was false where a limit of planes was
the reason is corrected, and every such sentence now names what was searched (task 63).

**Three searches on the command line**, each proven as printed (D55):
- `walkersim synthesize numerical greenland`: the smallest constellation without a grid (D60), then the choice of
  satellites against orbital planes (45 in 9 planes down to 68 in 2). The first number after about a second.
- `walkersim synthesize best-elevation greenland --num-sats 60`: the highest elevation that a given number of
  satellites guarantees (24.99 degrees), with the proven other side (none reaches 25.00).
- `walkersim synthesize grid`: the paper's grid search, kept so that `data/sweeps/` regenerates as stored.

**The website** (D56, D59, D61 to D63; `docs/server.md`): `uv run walkersim serve`, then a browser. "Optimal Walker
Constellation Synthesis" asks "How many satellites does it take to service YOUR region?" and "How good can N
satellites be?" on one form: one or several places (combined by their distance from the equator, with the mirror band
shown), the minimum elevation or the number of satellites, the orbit height, Walker Delta, Walker Star or both, and
how many satellites must always be in view. It answers in a sentence, pictures, the choice of planes against
satellites, and for engineers the numbers and commands. It speaks the field's language and explains each term in
"Orbital mechanics 101", closed by default, with three moving pictures. The queue is fair and survives a restart.
- On 1 January three visitors with a real browser (a teacher, a journalist, an engineer who ran every offered
  command) found no wrong number and no false claim of coverage; what they found around the numbers is fixed (task
  65). Since then every "This is proven" says what it holds for (perfectly circular orbits of equal height, every
  satellite working), what flying 7 km lower would cost, and, where the smallest design has no room for that, offers
  the search for a slightly higher elevation as one tap; every other line of the choice that has no room is marked. A town finds its country if it is a capital. A search is
  stopped after 25 minutes (8 on the public settings), and that number is the same on every page.
  **Yours to set before it is public:** `repository_address` and `paper_address` in the site's settings
  (`docs/server.md`); the first defaults to this repository on GitHub.
- A security review found no way to read files, run commands, inject script or touch another visitor's job; what it
  found against availability is fixed, each attack as a test. `walkersim serve --public` behind nginx and the service
  file under systemd were run here.
- **Before it faces the internet**: the page "On your own machine under your own domain" in `docs/server.md` (ten
  steps), on the real machine with the real domain; a load test there. Measured here behind nginx on a busy
  4-processor machine with the present search: 20 visitors within a minute all served, median 20 s to the first
  number, longest 70 s (an earlier run with 60 and 150 visitors used the older search and was not repeated).
- A GPU adds nothing noticeable to a search (D57); the kernel for it exists and awaits a real GPU.

**For the paper**: "Needs the user" below, and `docs/findings.md`, `docs/baseline.md`, `docs/certificate.md`,
`data/reviewer_experiments/`.

The documents were audited against the stored files on 1 January and corrected (task 62).

**Asked for on 1 January and built:**
- **SGP4 as a choice of the synthesis** (D64, tasks 66 and 69): on the first page of "How many satellites does it
  take?", and as `walkersim synthesize numerical greenland --test-with-sgp4`. The site first proves the answer for
  perfect circles, then searches a grid around it with SGP4 and shows both: Greenland from 1000 km takes 45 satellites
  both ways (12 s from the click); from 550 km it takes 118 on circles and 126 with SGP4. The SGP4 answer is evidence,
  not proof, and the page says what was tested and what SGP4 includes (J2, J3 and J4; no air drag here, no Sun or
  Moon). Not offered for "How good can N satellites be?" or with two or more satellites in view, with the reason on
  the page. **A fresh read found that the test as first built accepted designs with real gaps** (110 satellites for 40
  to 60 degrees south from 800 km, 0.56 degrees too low at the worst moment): 20 start times turn the Earth under the
  same pattern of satellites and see no more of it than one. The design that is shown now first passes a closer look at
  one whole repeat of its pattern (`synthesis/closer_look.py`); 15 answers were then checked by a program of its own
  and none had a gap. No number given before changed. A cold read of the closer look then found two errors in it (a
  sliver of the pattern left out for a Delta with phasing above 0; not enough for a region that is not all
  longitudes); both are fixed.
- **Every sampled search now sees the whole pattern** (D66, task 69): a stage looks at a random moment in every 660 s
  and not every 660 s, and every design that passes goes through the closer look. Of 121 designs with a known gap, 41
  passed before and 1 now. The SGP4 test needs 3 start times in place of 20 and takes about 6 s in place of 10. The
  paper's reference tests and every stored number are unchanged; `moment_layout = "even"` with `closer_look = false`
  is the old search. A sampled search stays evidence: against the exact check the closer look was more than 0.01
  degrees too high for 27 of 1925 designs, at worst 0.043.
- **"Orbital mechanics 101" shows why north and south are not alike on real orbits** (task 67): the flattening first,
  then the slow shift from J3, with a fourth moving picture; and an entry on what SGP4 has and leaves out.
- **What real constellations show** (D65, tasks 68 and 70; `docs/real_constellations.md`,
  `walkersim real-constellations`): eleven months of public element sets for Starlink, OneWeb, Iridium and Flock, with
  the storm of May 2024, and today's orbits of six constellations. Every headline number was recomputed by an
  independent referee with its own code and held; what it found overstated is corrected. In short: one shell and a
  band of latitudes are supported, the reason "synchronising is impossible" is not, and the reason that holds is
  arithmetic (no two circular shells of different inclination keep both their planes and their satellites together).
  The 101 entry on why all planes share one height and inclination now says what the data showed.
- **The search for regional designs** (D67, task 71; `docs/regional_designs.md`, `walkersim synthesize regional`):
  would a constellation built for one region, on a ground track that repeats, need fewer satellites than the Walker
  constellation for its band? Corrected after its referee and cold read (issue 72), and now safe to quote as worded
  in the document: a **box** that spans the distance between neighbouring tracks (24 to 30 degrees of longitude) at
  every one of its latitudes saves nothing, for any constellation of one circular shell, by proof. Narrower boxes
  mostly save nothing (32 of 36 cases; New Zealand 226 for 237 at best, at most 8 % possible), a single place up to
  13 % (81 for 93). 24 of the 31 saving designs hold when flown with SGP4. The saving can also be had with 6 to 147
  km more height, and a design on one daily track has every satellite in a plane of its own. **By outline** (next entry), and several shells and
  irregular designs (entry below).

- **A region by the outline of its land, and the smallest design of each track** (D67, D71, task 72; in
  `docs/regional_designs.md`, `data/regional_designs/`), checked by a referee with code of its own and two cold reads;
  the last round of corrections was not read again. Mostly a band is enough. Of 96 cases (eight regions, six tracks,
  two elevations), 20 save satellites at equal height; 13 are left if the design must also show no gap when flown with
  SGP4 and must still save against the band 5 km higher: twelve for New Zealand and one for Denmark (81 for 84). The
  Nordic region and the paper's region save nothing in 48 cases (proven for Walker Deltas on these tracks in all but
  two). Greenland's 105 for 111 is one satellite 5 km higher and has gaps with SGP4. New Zealand's main islands save
  46 for 52 at best, a design that covers all longitudes from 44.7 to 34.4 south, where the band needs 46 too; the
  "sixth" for the whole country (198 for 237) needs the small islands far in its south (a band for the main islands
  alone takes 192). Seven of the thirteen New Zealand designs would have a gap if the country lay in the north. Seven
  tables were made with uncommitted changes and take hours to make again; the README says which.

- **Beyond one Walker shell: irregular designs and two shells** (D68, D72, task 75; `docs/regional_beyond_walker.md`,
  `data/beyond_walker/`, `walkersim synthesize beyond-walker`), checked by a referee with code of its own and one cold
  read; the corrections were not read again. One place can save satellites with freely placed ones, also when flown
  with SGP4: at 35 north with 20 degrees, 21 do from 1625 km where the band needs 24, and 72 from 485 km where it needs
  78 (77 five km higher). Denmark's 72 for 77 and Chile's 104 for 110 hold on perfect circles only: both have gaps
  when flown. Every irregular design has one satellite per plane. Two Walker shells that slip in planes and in
  satellites cost at least 6 to 89 % more than one (proven, 15 cases; the cheapest pairs met cost 10 to 91 % more). With planes that turn alike, two shells can cover a band
  that neither covers alone, at about a third more than one shell; the best such pair was not searched. **Weak
  points:** the irregular table was made while the search was still changing and no seed is stored per row (about ten
  hours to make again); "the savings are due to the place" was tested only at 18 to 29 satellites above 1230 km; the
  old trial search (`irregular.py`, `train_cover.py`, the `irregular_...` columns of `cases.csv`) is still there.

- **The real constellations that are regional or held in step** (D68, task 73; `docs/real_regional_constellations.md`,
  `data/real_regional/`, `walkersim real-constellations DIR --only regional`), measured from a year of orbits of 12 732
  payloads and today's 17 019 active satellites, checked by a referee with code of its own and three cold reads:
  two ASBM satellites on 16-hour ellipses serve 65 north to the pole where a Walker constellation at 1000 km needs 36,
  for 27 to 29 dB more loss; OneWeb keeps twelve planes at twelve heights in step by matched inclinations (the planes,
  not the satellites); one low group flies one daily track in five planes (Yaogan-50, 955 km, 142 degrees; held or
  not, and what for, is not known); 57 of 8401 flown low satellites held a repeating track in the year to March 2025,
  none of a large constellation. Web sources were read through search summaries only, and the limits of the rules
  were chosen after a first look at the data; the document says both.

- **A region from ellipses and geosynchronous orbits** (D68 to D70, task 74; `docs/regional_ellipses.md`,
  `data/regional_ellipses/`, `walkersim synthesize ellipses`), checked by a referee with code of its own and two cold
  reads: two satellites on 24-hour ellipses, 12 hours apart, always keep one at 52.5 degrees or higher over the whole
  Nordic region to the Pole, where the smallest Walker constellation at 1000 km has 56 for 20 degrees and 200 for 40.
  The price is up to 71 500 km of distance, 31 dB more loss and half a second there and back; a rounder ellipse does
  20 degrees for 27 dB. One geostationary satellite is enough for Denmark and New Zealand at 20 degrees; on the
  equator ellipses bring nothing. Every design is proven to serve, and unmarked numbers are proven smallest among
  regular patterns; both proofs held against the referee. Left alone for a year (integrated with the gravity field to
  degree 4, the Sun and the Moon; one starting date; days rough by weeks): in 76 of 414 cases a satellite comes below
  120 km, all of them with a perigee below 1000 km at the start; 9 of 28 cases on 12-hour circles have a gap; the
  headline design has none. The search finds the two Arctic satellites and Michibiki's three again, and does with two
  what Sirius did with three over the same box. Not searched: mixed systems, two satellites in view, outlines,
  capacity, radiation.

A last read of the newest code by fresh eyes found sentences on the website
that said more than was proven (a range of plane numbers that included one never shown to fail; "the best" where a
question stayed open). They are corrected, and each decision about a result is now written once and asked by both the
command line and the website (task 64). What is left is yours: "Needs the user" below, first of all merging the pull
request. Until it is merged the default branch `dev` holds the MATLAB toolkit, so a clone needs
`git switch claude/inspiring-bell-p4sltp` before `make`.

## What works

Commands: `walkersim simulate`, `walkersim synthesize analytical | numerical | best-elevation | grid | table |
explain | designs | nearest-miss`, `walkersim figure`, `walkersim view`, `walkersim atmosphere`,
`walkersim certify`, `walkersim serve`. `make check` runs lint, the build and about 3650 tests in forty to fifty minutes on this machine while other work runs (51 skip:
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
- **The reference:** MATLAB's results are test fixtures in HDF5 (`tests/reference/data/`, equal to the `.mat`
  originals bit for bit; `docs/reference_data.md`). The files under `port/` that the plan names are in the history:
  `git show 6195ee4:port/<file>`.
- **Why a design fails:** `walkersim synthesize explain` gives the place and time of its first gap and draws it.
- **What the port found** is in `docs/findings.md`; where it differs from MATLAB, in `docs/deviations.md`.

## Next tasks


New work starts as a GitHub issue; `python3 tools/tasks.py` lists the open ones.

## Needs the user

Nothing here blocks the work. The first three change what the paper can say.

- **The paper's optimality claim does not hold as written, and can be replaced by a stronger one**
  (`docs/certificate.md`, written for the answer to the reviewers). The sampled test puts its 2146 users on 22
  parallels, 1.4 degrees apart. A Walker design's gaps return at fixed latitudes in bands of at most 1.3 degrees (mostly 0.3 to 1 degree)
  high, so a gap between two rows is never seen, however many time steps. Coverage of a latitude band by
  circular orbits can instead be decided exactly: all time is one angle, the phase of the constellation, and a
  branch and bound over latitude, longitude and phase gives the lowest margin with a proven bound. It finds:
  - Every smaller design than the reported one has a gap, at all 71 heights. That half of the claim is proven.
  - 38 of the paper's 71 Walker Deltas have gaps in the paper's own axes. The count changes at 17 heights about
    the Earth's own axis (19 in the axes of the year 2000), by up to 10 satellites; of the heights in the
    paper's table only 700 km changes, from 96 to 100.
  - A strict sampled run as reviewer 1 asked for (f_A = f_T = 1e-4, 460 million samples per design) still
    misses 6 of the 38 gaps (at most 0.027 degrees deep), and the gap of 0.078 degrees of the 700 km design about
    the Earth's own axis. Planted gaps that the 99 % formula says are found
    98.9 % of the time were found 0 times in 100 in one design.
  **Yours to decide:** whether the paper takes the exact counts and the paragraph offered in the document
  (recommended; the package's searches produce them, D40 and D60), and deletes the sentence on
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
  row is fair to the Star; the paper's grid holds the Delta to 25 planes and to 70 to 80 degrees in steps.
  Without the steps, within 70 to 80 degrees, it saves -10.2 to 12.5 %, 2.6 % on average; with any inclination
  and up to 25 planes -8.3 to 12.5 %, 2.7 %; with any number of planes 0 to 16.1 %, 6.1 % (the column beside it).
  At other limits (reviewer 3), any Delta against the half-stagger Star (the free Star was searched at 20
  degrees only, so these stay upper limits): 15.5 % fewer at 10 degrees, 6.5 % at 20, 0.4 % at 30 (nothing at
  39 heights). With up to 25 planes: 12.8, 3.0 and -6.3 %. What decides is the size of the footprint, so "the
  advantage grows above 900 km" is a statement about 20 degrees only. Reviewer 1's 48 satellites at 1200 km are
  a real design: 4 x 12 with the formula's plane distance (48.57 degrees) has 0.017 degrees to spare about the
  Earth's own axis and a gap in the axes of the year 2000; with its planes 45.5 degrees apart it has 0.589
  degrees and covers in both. The report's Star of 65 satellites at 1000 km "down to 85 degrees" holds only with
  another shift between planes; with the half-stagger it covers down to 85.6 (`docs/findings.md`, finding 14).
  **Yours to decide:** which baseline the paper compares with, and how the conclusion is worded.
- **"Smallest Walker Delta" needs its limits named.** The grid's limit of 25 planes costs up to 11 satellites
  at 53 of 71 heights; the smaller designs mostly have one satellite per plane (700 km: 99 instead of 100). The
  step of inclination costs 2 satellites at 890 and 1040 km and nothing at the paper's four heights; the range
  70 to 80 degrees costs satellites at 660, 840 and 850 km. **Yours to decide:** which limits the paper states
  and why (one satellite per plane may mean one launch per plane).
- **The proof was attacked by eight independent referees and held for everything the paper uses** (D50). The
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
  The paper should say which axes it uses; `iau_2006` reproduces the published numbers. **The recommended Star
  baseline was searched about the Earth's own axis only.** In the axes of the year 2000 the best stored near-polar
  Star has a gap at 15 of the 71 heights and the best half-stagger Star at 11 (exact check; not stored). If the
  paper keeps the year-2000 axes, the Star search must be made again in them; say so and it is one run.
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
  The clone was therefore last seen at commit `f1d191c` (the owner pulled it by hand on 31 December). Until someone approves prompts on that machine, or its permission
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
- **Three decisions about the website were taken while you were away; say if you want any of them otherwise.**
  D61: the site never starts a search it expects not to finish without saying so, and a stopped search shows what it
  proved. D62: for "How good can N satellites be?" a number that cannot be finished is refused instead, because a
  half-finished maximum would be quoted as the answer. D63: every "This is proven" says that it holds for perfectly
  circular orbits of equal height with every satellite working, shows what 7 km lower would cost, marks the designs
  without room for that, and offers the search for a slightly higher elevation. The public limits (8 minutes for a
  search, 10 for a job with its pictures) are in `web/data/public.toml`.
- **The reason for one shell, if the paper or the site gives one, should be Kepler's and not the Sun's** (D65,
  `docs/real_constellations.md`, recomputed by a referee). Your words on 1 January: "for the same satellites in the
  same walker constellation they will not drift out of phasing while others would". The public orbits of a year say:
  - Satellites of one shell kept their places to 0.02 to 0.05 degrees for eleven months and to half a degree through
    the storm of May 2024, but because they are pushed every few days. 31 alike satellites without an engine were
    19 degrees out of place after 30 days. So it is not a property of the orbit, and unpredictable drag is not what
    sets shells apart.
  - Planes of different inclination need not drift. Two Starlink shells (540.0 km at 53.22 degrees and 547.4 km at
    53.05) have the pair of heights at which both turn alike, and moved by 0.01 degrees in 332 days. OneWeb flies
    each of its twelve planes at a height of its own.
  - What cannot be had is satellites of different heights that stay beside each other: those two shells slip by
    8.75 degrees a day. Two shells are two patterns sliding through each other. **Corrected on 2 January:** an
    earlier version said here that each must then cover by itself. That holds only if the planes slip too. A
    referee built a pair whose planes turn alike and whose satellites slip, which covers Denmark's band together
    at any offset although neither shell covers alone (34 satellites at 900 km with 26 at 1200 km). It still has
    more satellites than one shell needs (cost 1.34, D72), and no pair with fewer was found; that is a few short
    tries, not a search or a proof (`docs/regional_beyond_walker.md`).
  - A sentence the numbers carry is in the document. One they do not carry: "shells of different height or
    inclination always drift apart".
  - **The reason that does hold** (section 7, calculated): two circular shells of different inclination can be given
    heights at which their planes turn alike (0.16 degrees cost 7.5 km, 10 degrees about 400 km), but then their
    satellites run past each other. Between 300 and 2000 km the only circular orbits that keep step with a shell in
    planes and in satellites are its own. Not ruled out: shells that meet again after whole turns, small allowed
    drifts, ellipses.
  - **A repeating ground track** (section 8, calculated): one place gains at most 8.4 % of time in view per satellite,
    and a region as wide as the distance between two tracks (24 to 30 degrees) none. In satellites, a design for one
    place or for Denmark can save at most 18 to 23 % against the band's proven minimum. For Greenland that limit is too
    weak to decide (23 to 56 %), which is what the search you asked for is to settle.
  - The 101 links to the document on GitHub; the link is a 404 until the pull request is merged, because it points at
    the default branch.
  You answered on 1 January: "yes do the search for regional designs too" (D67, task 71). Its answer, before the
  referee: the paper's region is 107 degrees wide, so among Walker constellations the band is enough for it even
  on a repeating track; only a single place or a narrow country can save satellites (13 % and 5 % at most), with one
  satellite per orbital plane. You then said that the regional designs stay out of the website and the paper (D68). Still yours: whether the paper should cite `docs/real_constellations.md` for its reason for one shell. The sentence on repeating tracks in the 101 (entry on why coverage is zonal) stays: "keep the sentence in the 101" (you, 1 January).
- **A regional saving is stated against the band 5 km higher; the 5 km are a choice (D71).** The band's smallest
  number falls in steps as the height grows, so a saving "at equal height" can be undone by a few hundred metres
  (Greenland: 6 satellites at 573.7 km, 1 less than a kilometre higher). The study therefore gives every saving at
  equal height, 1 km and 5 km higher, and its text uses 5 km, about as much as a satellite swings about its circle.
  Say if you want another distance; the 1 km column is in `data/regional_designs/savings.csv` either way.

- **The "7 km lower" of the website is the shift from J2 and J3 alone**, which is also all that SGP4 has of the
  Earth's field (with J4). An integration with the terms up to J9, whose values were typed from memory and not checked
  against a source, gives 6.4 to 6.7 km at 75 degrees, 9.0 to 9.5 km for polar orbits and a small or reversed shift
  near 66 degrees. The site says that its number shows the size of the effect and is not a limit. Say if the number
  should follow the inclination with the further terms; their values must then be taken from a source first.
- **When you merge the pull request, use a merge commit, not a squash.** The reference fixtures and several
  documents name commits that exist only on this branch (`6195ee4`, the MATLAB export) or in the history
  (`235445d`, the last commit of the MATLAB toolkit; `5ac575c`; tag `v1.0.0`). A squash would leave those names
  pointing at nothing. For the same reason a new repository without this history would need the old one online.
- **On the ThinkPad, move the WorldPop raster out of `functions/data/` when you next pull.** The file is
  untracked there, so the pull that removes MATLAB does not delete it, but a later `git clean` would. Point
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
