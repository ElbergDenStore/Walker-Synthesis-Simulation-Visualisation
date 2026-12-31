# Speed: how it is measured, where the time goes, what was tried

## Run the benchmark

| Command | What it does |
|---|---|
| `make benchmark` | builds, then checks and times every case; prints a table and writes a JSON file to `runs/benchmarks/` |
| `uv run --no-sync python -m tools.benchmark run search-1040km coverage` | only these cases |
| `uv run --no-sync python -m tools.benchmark run --against ../other` | this checkout and another one, measured in turns, and how much faster this one is. Run `make` in both first |
| `uv run --no-sync python -m tools.benchmark compare before.json after.json` | compares two files |
| `uv run --no-sync python -m tools.benchmark list` | names the cases |

All cases take 3 to 5 minutes, twice that with `--against`. To judge a change, use `--against` with a checkout
of the commit it started from. Two files made at different times also differ by how fast the machine was then.

**The check comes first.** Each result is compared with the numbers in `tools/benchmarking/expected/`. What is
counted or chosen must be identical: the time step and user of a gap, the passing designs, the stage that rejects
each candidate. What is measured may differ by the tolerance written, with its reason, in
`tools/benchmarking/cases.py`: 0.01 mm for positions, 1e-9 degrees for elevations, 1e-6 dB for the link. A case
with a wrong result shows no time, and the command returns 1. The top of `tools/benchmark.py` says when the
expected numbers may be written again; making something faster is never a reason.

**The times.** A repeat calls the case until 0.2 s have passed. There are ten.

| Column | Meaning |
|---|---|
| best | the fastest repeat; this is the score, because other programs can only slow a run down |
| median | the middle one |
| spread | how much slower the median is than the best |
| quiet | repeats during which other programs used at most a quarter of a processor. If at least three were quiet, only they count |
| verdict | `ok`; `unsteady`: the spread is above 10 %; `machine busy`: fewer than three quiet repeats; `WRONG RESULT` |

A comparison calls a change faster or slower only if it is larger than both spreads and than 5 %, and never if
the machine was busy.

**Add a case** in `tools/benchmarking/cases.py`; nothing else needs to be read.

## Several workers on one machine

Only one benchmark runs at a time: they share the lock `/tmp/walkersim-benchmark.lock`. The lock does not stop
other programs, and they matter. Measured on the machine below with 1 to 4 of its 4 processors used by others,
with equal code (a coverage simulation of 0.24 s):

| | 1 thread | 4 threads |
|---|---|---|
| Median above the best | 32 to 35 % | 25 to 41 % |
| Slowest above the best | up to 2.8 times | up to 1.7 times |
| Processor time above the best (median) | 31 % | 33 to 50 % |
| Best of 5 in a row, from one minute to the next | up to 45 % apart | up to 45 % apart |
| Equal code compared in turns, best of 10 each | 3 % off typically, 6 % at most | 4 % typically, 10 % at most |

So even a single thread on a free processor runs a third slower beside others, and counting processor time
instead of wall time does not help. A higher priority (`nice`) did not help either. What helps:

- The benchmark waits for quiet moments, two minutes in total (`--patience-s`), and says how many it got.
- Start other long commands as `flock --shared /tmp/walkersim-benchmark.lock make check`. They then wait for a
  running benchmark, and the benchmark waits for them. Without this habit, expect
  `machine busy`. (Not tried yet with several workers.)

## Baseline

**Provisional: the machine was busy all the time.** Other work took one to four of the four processors, and not
one repeat was quiet. From what was seen in better moments, the times for one thread are 10 to 30 % too long.
The times for four threads say nothing yet: for the quick cases they are mostly waiting for a free processor.

To take it again on a quiet machine, run this and replace the table:

    uv run --no-sync python -m tools.benchmark run --output data/benchmarks/baseline.json

Commit `1d847f3`, 31 December 2026. Intel Xeon at 2.1 GHz (family 6, model 207), 4 virtual processors in a cloud
machine, Linux 6.18, GCC 13.3, `-O3`. The JSON file has the rest.

| Case | What | 1 thread, best | median | 4 threads, best | median |
|---|---|---|---|---|---|
| `positions-kepler` | 56 satellites at 2147 times, two-body motion, equator_of_date | 1.87 ms | 1.99 ms | - | - |
| `positions-iau-2006` | the same with precession and nutation, iau_2006 | 77.2 ms | 80 ms | - | - |
| `positions-sgp4` | the same with SGP4 | 32.2 ms | 33 ms | - | - |
| `stage-1-pass` | search stage 1: 200 users, 18 times, no gap | 0.0863 ms | 0.09 ms | 3.62 ms | 3.99 ms |
| `stage-1-fail` | search stage 1, gap at the first time step | 0.0366 ms | 0.0398 ms | 0.0732 ms | 1.67 ms |
| `stage-2-pass` | search stage 2: 800 users, 274 times, no gap | 2.34 ms | 2.46 ms | 4.35 ms | 4.86 ms |
| `stage-2-fail` | search stage 2, gap at the second time step | 0.0766 ms | 0.0839 ms | 0.236 ms | 0.378 ms |
| `stage-3-pass` | search stage 3: 2146 users, 2147 times, no gap | 31.9 ms | 34.6 ms | 43.5 ms | 47.3 ms |
| `stage-3-fail` | search stage 3, gap at the fourth time step | 0.184 ms | 0.195 ms | 0.368 ms | 4 ms |
| `search-1040km` | the Delta sweep at one orbit height | 4700 ms | 5059 ms | 4280 ms | 4684 ms |
| `coverage` | 21 460 users, 2146 times, counting all visible satellites | 2788 ms | 3145 ms | 2807 ms | 2903 ms |
| `link` | coverage and downlink of the preset default_walker_star | 3.29 ms | 3.82 ms | 5.46 ms | 9.48 ms |

## Where the time goes

Sampled with `perf` (a thousand times a second, one thread) on the baseline code. Shares of a busy machine; they
repeat to a few percent.

| Case | Elevation test | Positions | Placing the users | Python and the rest |
|---|---|---|---|---|
| stage 1, passes | 44 % | 15 % | 11 % | 30 % |
| stage 1, fails | 10 % | 2 % | 26 % | 62 % |
| stage 2, passes | 88 % | 7 % | 2 % | 3 % |
| stage 2, fails | 15 % | 3 % | 48 % | 34 % |
| stage 3, passes | 92 % | 6 % | 0 % | 2 % |
| stage 3, fails | 34 % | 3 % | 49 % | 14 % |
| search of one height | 76 % | 5 % | 2 % | 17 % |
| coverage | 97 %, of which 11 points are one sine | 0 % | 0 % | 3 % |

- **Elevation test**: `find_deepest_gap` in a search, `count_visible` in a coverage simulation.
- **Placing the users**: `ground_users` turns the same latitudes and longitudes into positions and axes for every
  candidate and start time again.
- **The one sine**: `count_visible` computes the sine of the elevation limit again for every user and time step.

The search, by stage (one thread, 5.3 s for 9435 candidates): stage 1 takes 0.59 s (63 µs each), stage 2
0.49 s (111 enter), stage 3 3.7 s (56 enter, 33 pass). The remaining 0.5 s is Python around the candidates, of
which 0.07 s builds the grid. Over the whole Delta sweep (`data/sweeps/regional_delta/summary.json`, four
threads) the stages took 128, 25 and 194 s of thread time.

**Threads do little for the search**: 4.1 s with four threads against 4.4 to 5.3 s with one. Two reasons:

- Candidates are handed out in batches of 32 (`CANDIDATES_PER_BATCH`). The designs that pass are neighbours in
  the grid and each takes 0.1 s, so one thread gets nearly all of them while the others are done. Computed from
  the measured time of each candidate: at best 4.4 s with batches of 32, 2.1 s with 8, 1.9 s with 1.
- Stage 1 is mostly Python, which runs one thread at a time. With four threads a candidate takes 0.29 to 0.37 ms
  of a thread's time instead of 0.06 ms, so stage 1 gains nothing from them. (Measured on the busy machine; the
  stored sweep has the same 0.37 ms.)

**Elevation test, in detail.** For a design that passes, the search does 6.4 tests per user and time step in
stage 1, 3.8 in stage 2 and 2.7 in stage 3. The satellite that covered the previous user covers this one in 77,
88 and 93 % of the cases. In stage 3 a test takes about 2 ns. In the coverage simulation every satellite is
tested, 56 per user and time step, at about 1 ns. At any moment only 16 of the 56 are visible from anywhere in
the region.

**Positions.** Two thirds of a Kepler position is one sine and cosine (17 ns per position in all). With
`iau_2006`, 98 % is the precession and nutation series, 40 µs per time step. SGP4 takes 0.3 µs per position.

**Link.** 56 % is the signal of all beams (`beam_signal`), 7 % the set-up of the beam pattern, 23 % Python and
NumPy. The command `walkersim simulate default_walker_star` takes 0.30 s, of which 0.26 s is starting Python and
importing packages, and 0.01 s the simulation.

**The build.** `-O3`, without `-march`, so the compiler may only use SSE2: two doubles per instruction. This
processor could do eight. `count_visible` is vectorised, two satellites at a time. `find_deepest_gap` and
`find_serving_satellite` are not: a loop that ends at the first hit, or that remembers where the smallest value
was, stays scalar. The link kernels are scalar as well.

**The thread pool.** Every simulation starts and ends its own threads. The smallest possible one takes 5 µs with
one thread and 30 to 40 µs with four. A search starts no threads inside a simulation, so this costs it nothing.

**A user named by rounding.** A symmetric design leaves several users of a parallel equally deep in a gap, and
rounding decides which of them `find_first_gap` names. A build with `-march=native` names another one for 172 of
the 9402 rejected candidates of the search; everything else is equal. The benchmark therefore does not compare
the longitude of those gaps. The three cases of a single failing design have one deepest user, which is compared.

## Attempts

One line per idea that was tried, also if it did not help. Speed-ups are "best before / best after" from a run
with `--against`; the JSON file goes to `data/benchmarks/<idea>.json`.

| Idea | Commit | search-1040km, 1 thread | search-1040km, all threads | coverage, 1 thread | Other cases | Check | Merged? Why |
|---|---|---|---|---|---|---|---|

## Ideas worth trying

None was tried. The gains are estimates from the profile.

| Idea | Why | Expected gain | Likely to pay? |
|---|---|---|---|
| Smaller batches of candidates in the search | one thread gets nearly all expensive candidates | search with four threads: about 2 times | yes, and it is one number |
| Leave out satellites that no user can see: from the region and the height follows the lowest latitude at which a satellite is of any use. One comparison per satellite and time step, before the users | at any moment 40 of 56 satellites are out of sight of the whole region | coverage: about 3 times. Search: less, perhaps 1.2 times, because it mostly tries the right satellite first | yes; exact if the limit is a little generous |
| Test a whole parallel at once: a satellite covers one interval of longitudes on each parallel. If the intervals close the circle, no user on it has a gap. Only the others are tested user by user | stage 3 has 2146 users but only 22 parallels | stages 2 and 3 when a design passes: 3 to 10 times | yes, the largest gain, and the most work. Users near the end of an interval must be tested the old way, so that rounding changes nothing |
| Run stage 1 for a batch of candidates in C++ | 62 % of a rejected candidate is Python, and Python threads wait for each other | stage 1: 2 to 3 times with one thread, up to 10 with four; the sweep: up to a third less time | yes, but it moves the start times or the order of evaluation into C++ |
| Place the users of a stage once and keep them | half of the time of a candidate that fails in stage 2 or 3, a quarter in stage 1 | those cases: 1.3 to 2 times. Search: 2 % | small, but simple; it matters more once the rest is faster |
| Compute the sine of the elevation limit once per simulation | 11 % of the coverage simulation | coverage: 1.1 times | yes, trivial |
| Allow AVX2 or AVX-512 where the processor has it (one build that chooses at run time, `target_clones`) | SSE2 handles 2 doubles at a time | coverage: 1.5 to 3 times. Search: nothing, as its loop is scalar | for coverage. `-march=native` for everything would make a wheel that only runs on the same kind of processor |
| Test several users, or several satellites, per instruction in `find_deepest_gap` | it is scalar | uncertain: it needs only 2.7 tests per user now, and a wide test does more of them | only together with leaving out satellites |
| Single precision with a second look near the limit | twice as many numbers per instruction | at most 2 times in coverage, on top of AVX | doubtful: the second look complicates the one rule that must stay readable |
| Advance the angle of a satellite by addition formulas instead of sine and cosine | two thirds of a Kepler position | positions: 2 times. Search: 3 % | no, unless positions become the largest part |
| Interpolate precession and nutation | 98 % of a position with `iau_2006` | that frame: 10 times or more | only for runs that use `iau_2006`, which is no longer the default |
| Use the symmetry of a Walker constellation | after a fraction of an orbit the pattern repeats, turned about the axis | none here | not in the sampled search: it would replace samples by others and so change which gap is found. It belongs in the exact check |
| Try other time steps or users first | gaps would be found sooner | small: most failing designs fail at the first step already | no: it changes which gap is reported as the first |
| Keep the threads of the pool between simulations | 30 µs per simulation with several threads | nothing in the search | no |
