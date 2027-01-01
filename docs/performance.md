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

Commit `c697ecf`, 1 January 2027, with nothing else running on the machine. Intel Xeon at 2.1 GHz (family 6, model
207), 4 virtual processors in a cloud machine, Linux 6.18, GCC 13.3, `-O3`. The JSON file has the rest.

The machine is shared with other people's machines, so even alone the repeats of a case differ by 5 to 30 %, and
the benchmark calls most cases "unsteady". Take a difference below about 15 % between two runs for noise, and
compare with `--against`, which measures the two states in turns. For the three searches with four threads the
tool answered "machine busy" in every repeat although nothing else ran: they use all four processors themselves.

To take it again:

    uv run --no-sync python -m tools.benchmark run --output data/benchmarks/baseline.json

| Case | What | 1 thread, best | median | 4 threads, best | median |
|---|---|---|---|---|---|
| `positions-kepler` | 56 satellites at 2147 times, two-body motion, equator_of_date | 1.58 ms | 2.03 ms | - | - |
| `positions-iau-2006` | the same with precession and nutation, iau_2006 | 68 ms | 85.7 ms | - | - |
| `positions-sgp4` | the same with SGP4 | 29.2 ms | 39.7 ms | - | - |
| `stage-1-pass` | search stage 1: 200 users, 17 times, no gap | 0.098 ms | 0.118 ms | 0.398 ms | 0.516 ms |
| `stage-1-fail` | search stage 1, gap at the first time step | 0.044 ms | 0.0474 ms | 0.185 ms | 0.197 ms |
| `stage-2-pass` | search stage 2: 800 users, 273 times, no gap | 2.42 ms | 2.73 ms | 2.02 ms | 2.21 ms |
| `stage-2-fail` | search stage 2, gap at the second time step | 0.073 ms | 0.0919 ms | 0.286 ms | 0.312 ms |
| `stage-3-pass` | search stage 3: 2146 users, 2147 times, no gap | 28.1 ms | 34.5 ms | 12.7 ms | 13.3 ms |
| `stage-3-fail` | search stage 3, gap at the fourth time step | 0.198 ms | 0.244 ms | 0.508 ms | 0.593 ms |
| `search-1040km` | the sampled Delta sweep at one orbit height | 4523 ms | 4867 ms | 1444 ms | 1555 ms |
| `search-1040km-exact` | the same candidates, decided exactly | 340 ms | 427 ms | 310 ms | 385 ms |
| `search-global-exact` | every Delta of the preset global_delta up to 182 satellites, 500 km | 2772 ms | 3475 ms | 1602 ms | 1748 ms |
| `search-every-delta` | the main search: every Delta for Greenland from 1000 km | 1768 ms | 2163 ms | - | - |
| `exact-proof` | proof that one design covers, with its margin | 5.21 ms | 8.05 ms | - | - |
| `coverage` | 21 460 users, 2146 times, counting all visible satellites | 449 ms | 527 ms | 346 ms | 369 ms |
| `link` | coverage and downlink of the preset default_walker_star | 1408 ms | 1505 ms | 382 ms | 425 ms |

The table before any speed-up was tried (commit `1d847f3`, on a busy machine) is in
`git show 8d242b7:docs/performance.md`; "Attempts" below quotes its numbers where an attempt is compared with them.
`coverage` took 2788 ms there. Its 3.29 ms for `link` cannot be compared with anything: the first attempt
below already measured 1154 ms for that case.

## What a search costs

The grid search with `verification = "exact"`. (The website asks the main search, in the next section.) Three requests, on one
process of a busy machine, without the 0.3 s in which the program starts:

| Request | Orbit heights | Candidates decided | Smallest | Before | Now |
|---|---|---|---|---|---|
| `one` | 1000 km, preset `regional_delta` | 97 458 | 56 satellites | 34 to 43 s | 1.0 to 1.9 s |
| `eight` | 500 to 1200 km, every 100 km, preset `regional_delta` | 344 746 | 42 to 161 | 173 to 271 s | 6.5 to 12.8 s |
| `global` | 500 km, preset `global_delta` (0 to 30 degrees, 25 planes of up to 40) | 50 048 | 182 | 27 to 38 s | 2.9 to 4.4 s |

The ranges are from runs that took turns, before and after, while other work came and went; the quietest pairs give 26 to 35
times for `one` and `eight` and 9 times for `global`. The 71 heights of the paper take 20 s for the Deltas and 14 s for the Stars on
one process; they took 88 and 35 s on three.
Two processes instead of one save a visitor little (`eight`: 5 to 10 s, `one`: nothing), so a server does better to
answer several visitors side by side with one process each.

The answers are the same: both stored sweeps (`data/sweeps/`) and the stored grid search (`data/gridsearch/`) come out with the
same designs, 78, 1143 and 513, margins within 1e-13 degrees, and `optimal_constellations.csv` byte for byte. What differs is
which gap of a rejected candidate is on record, and so the `sizes` in `altitudes/*.json` and the table of candidates.
Who showed it: whoever made the change ran all 71 heights of both sweeps, and they were run again after the corrections that followed the
fourth referee; the referee ran 8 heights of each (500 to 1200 km, every 100 km), with the same outcome.

### How it is done now

1. The candidates of one size are cut into layouts: equal planes, satellites and phasing, a hundred inclinations
   (`synthesis/layout_evaluation.py`).
2. The middle inclination goes through the exact check (`exact_coverage/worst_point.py`), which has not changed. Its points are
   evaluated in C++ (`src/core/physics/highest_satellite.cpp`): 2 to 3 ns per point and satellite; NumPy took 10 to 16.
3. If it has a gap, the simulation looks at the same place and time under all other inclinations (`src/core/one_place.cpp`), in
   about 4 µs each. Whoever has no satellite there is rejected, for that reason. The others go back to step 2.

So `one` takes 1189 exact checks instead of 97 458, `eight` 5 694 instead of 344 746, `global` 4 537 instead of 50 048.

Where the time goes now (`cProfile`, shares of `eight`): looking at one place under many inclinations 21 %, evaluating points
7 %, and the rest is spread thinly over Python: no function has more than 5 %. For `one`, evaluating points takes 0.06 s of 1.0 s.

### The profile before anything was changed

Commit `cf579fc`, one process, every function wrapped with a timer, so the totals are a little too long and the shares are
what counts. The machine was busy.

| | `one` | `eight` | `global` |
|---|---|---|---|
| Total | 34.7 s | 173 s | 28.4 s |
| Evaluating points (`Pattern.highest_satellite`) | 28 % | 29 % | 28 % |
| Confirming the gap in the simulation | 20 % | 18 % | 19 % |
| Placing the satellites (`orbits`, `Pattern`) | 20 % | 25 % | 28 % |
| Python between the NumPy calls | 30 % | 26 % | 24 % |
| Files, summaries, the grid | 1 % | 1 % | 1 % |

The same by what became of the candidate:

| | `one` | `eight` | `global` |
|---|---|---|---|
| Rejected at the first look of 64 points | 95 678 candidates, 21.1 s | 331 362, 98 s | 49 083, 17.3 s |
| Rejected later, by the boxes | 1 768, 2.4 s | 13 291, 21.8 s | 963, 2.1 s |
| Proven to cover | 12, 0.15 s | 93, 1.2 s | 2, 0.08 s |

(The rest is the confirmation of each gap and the record of each candidate.)

- **The proofs cost nothing: less than 1 %.** Nearly all time goes into 0.35 ms for each of the hundred thousand candidates
  that are far too small, and only a quarter of that is arithmetic. The rest is Python and small NumPy calls.
- **So there are two ways to make it fast**: look at fewer candidates one by one, and leave Python out of each. The
  neighbours in the grid (111 inclinations of one layout) mostly fail for the same reason.
- Starting the program takes 0.3 s. Files and the start of the processes take less.

## The main search and the grid

`walkersim synthesize numerical` goes through every layout at every inclination (`src/walkersim/synthesis/smallest/`). Twelve
requests, one process, on a machine whose four processors had seven to eight programs to run, so all times are up to twice too
long. "Grid" is the grid search with up to 25 planes of up to 60 satellites and inclinations in whole degrees. The website asks the main search. "Every layout, before" is
`certify every-layout` as it was when only that experiment searched without a grid. Satellites are given as "45 in 9 planes";
of several designs of the smallest size, the new search takes the one with the fewest planes.

| Request | Kind | Grid | | Every layout, before | Main search: first number | Everything | Smallest | Fewer planes |
|---|---|---|---|---|---|---|---|---|
| Greenland (59.8 to 83.6°), 1000 km | Delta | 1.4 s | 46 in 23 | 11.5 s | 1.6 s | 4.0 s | 45 in 9 | 48 in 8, 49 in 7, 52 in 4, 57 in 3, 68 in 2 |
| | Star | 0.2 s | 56 in 4 | 3.3 s | 0.3 s | 0.8 s | 52 in 4 | 66 in 3 |
| Kenya (4.7° S to 5.5° N), 1000 km | Delta | 22.7 s | 13 in 1 | failed after 346 s | 0.3 s | 2.6 s | 13 in 1 | |
| | Star | 4.3 s | 112 in 8 | 324 s | 0.9 s | 6.8 s | 112 in 7 | 186 in 6 |
| Norway (58.0 to 71.2°), 500 to 1200 km, 8 heights | Delta | 9.3 s | 117 in 9 at 500 km | 156 s | 1.6 s | 39 s | 106 in 53 | 108 in 9, 120 in 8, 126 in 6, 135 in 5, 200 in 4 |
| | Star | 2.8 s | 154 in 7 at 500 km | 19.5 s | 0.3 s | 5.6 s | 154 in 7 | 156 in 6 |
| The paper's region, 500, 700, 1000, 1200 km | Delta | 12.7 s | 171 in 19 at 500 km | 468 s | 0.9 s | 53 s | 161 in 23 | 171 in 19, 180 in 18, 189 in 7, 228 in 6 |
| | Star | 2.4 s | 168 in 7 at 500 km | 24.4 s | 0.5 s | 5.7 s | 168 in 7 | 192 in 6 |
| Denmark (54.6 to 57.8°), 1000 km | Delta | 2.8 s | 39 in 13 | 12.0 s | 0.4 s | 1.3 s | 35 in 35 | 36 in 12, 39 in 3 |
| | Star | 0.4 s | 64 in 4 | 3.7 s | 0.4 s | 0.6 s | 60 in 4 | |
| The cap from 75° N, 1000 km | Delta | 2.2 s | 24 in 4 | 22.5 s | 0.3 s | 2.1 s | 24 in 4 | 26 in 2, 35 in 1 |
| | Star | 0.5 s | 24 in 4 | 95.6 s | 0.2 s | 1.4 s | 24 in 3 | 26 in 2, 35 in 1 |
| The whole Earth, 1200 km | Delta | 7.0 s | 105 in 7 | 119 s | 8.2 s | 10.9 s | 99 in 99 | 100 in 50, 102 in 34, 105 in 7 |
| | Star | 0.7 s | 84 in 7 | 53.9 s | 1.1 s | 5.8 s | 84 in 7 | 90 in 6 |
| The whole Earth, 1000 km, from 10° up | Delta | 4.6 s | 75 in 25 | 29.4 s | 4.0 s | 6.1 s | 68 in 68 | 72 in 36, 75 in 5 |
| | Star | 1.0 s | 60 in 6 | 158 s | 0.4 s | 1.5 s | 60 in 5 | |
| 0 to 30° N, 500 km | Delta | 11.7 s | 182 in 13 | 381 s | 54 s | 62 s | 172 in 172 | 174 in 58, 175 in 25, 176 in 11, 180 in 10, 207 in 9, 248 in 8 |
| | Star | 4.5 s | 299 in 13 | 337 s | 6.5 s | 60 s | 299 in 13 | 300 in 12, 330 in 11, 510 in 10 |
| Brazil (33.8° S to 5.3° N), 800 km | Delta | 4.7 s | 92 in 23 | 68 s | 8.2 s | 13.3 s | 92 in 23 | 95 in 19, 96 in 8, 112 in 7, 120 in 6 |
| | Star | 6.9 s | 150 in 10 | 92 s | 3.8 s | 15.6 s | 144 in 9 | 160 in 8, 259 in 7 |
| 50 to 50.5° N, 800 km, from 40° up | Delta | 6.9 s | 120 in 15 | 225 s | 13.5 s | 16.7 s | 117 in 117 | 120 in 4 |
| | Star | 1.1 s | 319 in 11 | 41.6 s | 4.6 s | 7.5 s | 319 in 11 | 320 in 10, 378 in 9 |
| The whole Earth, 550 km, from 30° up, up to 25 planes | Delta | 82.1 s | 646 in 19 | stopped after 900 s | 49 s | 126 s | 646 in 17 | 705 in 15 |
| | Star | 9.8 s | 510 in 17 | not reached | 13 s | 102 s | 510 in 17 | 512 in 16, 540 in 15, 616 in 14 |

The last request has a limit of 25 planes in the main search too; the others have none. One of its layouts stays undecided, a Star of 1014
satellites in 13 planes, and the result says so. For several heights, "first number" is that of the greatest one, and the designs are those of the lowest.

Without a limit of planes, the Delta of the last request was stopped after 25 minutes: some 300 000 layouts have up to 600
satellites. The search takes such a limit (`max_num_planes`), and says so in its answer.

At least two satellites in view (`min_satellites_in_view = 2`) for Greenland from 1000 km: 74 satellites in 37 planes, or 80 in 5, after
4.4 s for the Delta; 104 in 4 planes after 1.1 s for the Star.

**Both kinds in one request.** A table of both is proven only as far as both are searched. How far that should be was measured on the
twelve requests above, both kinds together, one process, on the same machine with other programs running. The choice came out the same all
three ways:

| Fewer planes are looked for up to | All twelve | The whole Earth, 550 km | The paper's region | The other ten |
|---|---|---|---|---|
| twice the smallest size of each kind (before; not proven) | 342 s | 151 s | 41 s | 150 s |
| twice the smaller of the two sizes, for both | 345 s | 160 s | 40 s | 146 s |
| twice the larger of the two sizes, for both | 374 s | 183 s | 44 s | 147 s |

No request becomes much slower either way; differences of some per cent are the machine's. The search does the second, because "up to twice the
fewest satellites" is then the same for one kind and for two.

Once a Star of N satellites is known, only Deltas with fewer satellites, or with fewer planes than a Star of their size, can change the choice. Leaving out
all others was tried: the Deltas of the whole Earth at 550 km take 26 s in place of 52 s, at 1000 km from 10° up 1.6 s in place of 4.8 s. It is not done, because
the smallest Delta itself (646 satellites) would stay unknown, which the answer compares with the Star and the figure over the heights shows. The answer does
not wait for it: it is final as soon as the Deltas are settled below N, there after 13 of the 52 s, and `answer.json` says so.

**The deepest gap.** When the exact check meets a gap shallower than 0.02°, the search looks for the deepest one, because a shallow gap
settles only a tiny range of angles. Asked about 60 random layouts at four limits each, 0.0003 to 0.01° above what their best angles reach, it
settles all 240 in 192 s; before, one stayed undecided and all took 227 s. Eleven ordinary requests go through the same number of boxes to
within half a per cent (paper's region, Greenland, the globe, Brazil, two in view, three of Stars), and take the same time.

**Where the time goes.** The number of layouts up to N satellites is about 0.8 N² without a limit of planes, because every number of
planes P has P phasings, and about N times the limit with one. Each takes 2 to 3 ms of processor time. So from about 150 satellites on, a limit of
25 planes makes a search several times faster; below that it hardly matters. For the Stars of a zone at the equator or at the poles, the proofs take the time:
their margin is the same along whole curves of places.

**What made it 5 to 10 times faster than the experiment:**

- The quick look (`quick_look.py`): one low place, looked at by the simulation under two dozen inclinations at once, settles most
  layouts in 1 to 2 ms of processor time. The search for the deepest gap took 4 to 14.
- The first design is enough. The best angles are looked for once per printed line, not for every layout that covers.
  At the equator 46 designs of one size cover.
- Sizes below the bound (`size_bound.py`) are never listed: about half of all layouts.
- A zone across the equator is searched as its northern half.
- Not used: gaps carried from one phasing to the next (they rarely last), a finer first cut of the inclinations (slower).

**The stored results come out again.** At all 71 heights the smallest size and the fewest planes at that size are those of
`data/reviewer_experiments/`, with nothing undecided and the lower bound below the answer everywhere:

| Stored search | Heights | Different | Processor time |
|---|---|---|---|
| `grid/every_inclination` (the paper's ranges) | 71 | 0 | 13 s |
| `delta_in_ranges_10deg`, `20deg`, `30deg` | 71 each | 0 | 11, 24, 100 s |
| `every_delta_10deg`, `20deg`, `30deg` | 71 each | 0 | 17, 71, 654 s |
| `smallest_star_10deg`, `20deg`, `30deg` | 71 each | 0 | 4, 8, 22 s |
| `global/star`, `every_high_latitude`, `every_low_latitude`, `every_delta` | 4 each | 0 | 10, 39, 220, 280 s |

The grid search is as it was: both sweeps in `data/sweeps/` regenerate with the same `config.toml` and
`optimal_constellations.csv`, byte for byte, and margins within 1e-13 degrees.

### The best elevation for a number of satellites

`walkersim synthesize best-elevation`, commit of issue 56, one process on a machine with five to seven programs on its four
processors. "Exactly N" is the extra time for the best design with all satellites, where the best has fewer.

| Request | Best | Delta | Star | Exactly N |
|---|---|---|---|---|
| The paper's region, 1000 km, 48 satellites | 18.24° with 47 (17.97° with 48) | 7.5 s | 1.4 s | 5.9 s |
| 56 | 20.39° | 5.4 s | 1.3 s | |
| 64 | 22.06° | 21.4 s | 1.3 s | |
| 100 | 28.52° with 99 (28.31° with 100) | 15.7 s | 3.7 s | 14.6 s |
| 100, at least two in view | 20.85° | 15.7 s | 1.9 s | |
| 200, Delta only | 39.26° with 194 (39.07° with 200) | 98 s with "exactly N" | | |
| 200, Delta only, up to 25 planes | 38.16° | 30 s | | |
| Greenland, 1000 km, 45 satellites | 20.43° | 1.8 s | 1.0 s | |
| The whole Earth, 1200 km, 100 satellites | 22.68° with 98 (20.37° with 100) | 21.4 s | 34.0 s | 35.7 s |

**Why it costs about as much as one search at one elevation.** A bisection over the elevation asks "is there a design with at most N
satellites?" about 12 times for steps of 0.01 degrees, and every no goes through all layouts. Here each layout is asked one hundredth above the best
design so far, so it gets one no in all, and a yes only while it is the best (4 to 20 times in these searches). Most layouts are far too
bad, and `quick_look.py` settles them in milliseconds as in the main search. Maximising the elevation of every layout would take
the slow part, the search near a layout's best angles, for thousands of layouts instead of a few.

## Where the time goes in a simulation and in a sampled search

Sampled with `perf` (a thousand times a second, one thread) on the baseline code. Shares of a busy machine; they
repeat to a few percent. The coverage and link simulations have changed since: see "After the first round".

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

The sampled search (`verification = "sampled"`), by stage (one thread, 5.3 s for 9435 candidates): stage 1
takes 0.59 s (63 µs each), stage 2 0.49 s (111 enter), stage 3 3.7 s (56 enter, 33 pass). The remaining 0.5 s is Python around the candidates, of
which 0.07 s builds the grid. Over the whole Delta sweep (`data/sweeps/regional_delta/summary.json`, four
threads) the stages took 128, 25 and 194 s of thread time.

(Since then the search uses processes instead of threads, and hands out small batches that take every n-th candidate.)

**Elevation test, in detail.** For a design that passes, the search does 6.4 tests per user and time step in
stage 1, 3.8 in stage 2 and 2.7 in stage 3. The satellite that covered the previous user covers this one in 77,
88 and 93 % of the cases. In stage 3 a test takes about 2 ns. In the coverage simulation every satellite is
tested, 56 per user and time step, at about 1 ns. At any moment only 16 of the 56 are visible from anywhere in
the region.

**Positions.** Two thirds of a Kepler position is one sine and cosine (17 ns per position in all). With
`iau_2006`, 98 % is the precession and nutation series, 40 µs per time step. SGP4 takes 0.3 µs per position.

**The build.** `-O3`, without `-march`, so the compiler may only use SSE2: two doubles per instruction. This
processor could do eight. `count_visible` is vectorised, two satellites at a time. `find_deepest_gap` and
`find_serving_satellites` are not: a loop that ends at the first hit, or that remembers where the smallest value
was, stays scalar. Of the link kernels, only the sum over the beams is vectorised.

**The thread pool.** Every simulation starts and ends its own threads. The smallest possible one takes 5 µs with
one thread and 30 to 40 µs with four. A search starts no threads inside a simulation, so this costs it nothing.

**A user named by rounding.** A symmetric design leaves several users of a parallel equally deep in a gap, and
rounding decides which of them `find_first_gap` names. A build with `-march=native` names another one for 172 of
the 9402 rejected candidates of the search; everything else is equal. The benchmark therefore does not compare
the longitude of those gaps. The three cases of a single failing design have one deepest user, which is compared.

### After the first round

In all, from `a3e90e8` to the end of the round, five or six repeats in turns on a busy machine:

| Case | 1 thread | 4 threads |
|---|---|---|
| `coverage` | 3987 → 643 ms, 6 times | 4424 → 959 ms (few free processors) |
| `link` | 1755 → 1667 ms, 5 %, which is within the noise | 1869 → 1749 ms |
| the visibility part of `link` | 43 → 23 ms | 54 → 31 ms |

**Coverage.** Each group of 32 users gets a short list of the satellites that it can see at all
(`physics/visible_region.hpp`, `machinery/nearby_satellites.hpp`). It has 3.8 of the 56 satellites on average in the
benchmark. Of the 0.5 s that are left, 50 % is the elevation test, 18 % making the lists and 10 % adding up. How much
this saves depends on the users (5000 users, 1000 time steps, 56 satellites, one thread; same counts before and
after):

| Users | before | after |
|---|---|---|
| equal-area, 54.6 to 83.7 degrees north | 307 ms | 72 ms |
| equal-area, whole globe | 316 ms | 113 ms |
| random, 54.6 to 83.7 degrees north | 295 ms | 122 ms |
| random, whole globe | 305 ms | 322 ms: neighbours in the list are far apart on the ground, so nothing is left out |

**Link** (`default_walker_star`: 500 users, 361 time steps, 1891 beams on three channels). 97 % is the interference. A
user has 8.3 satellites above the horizon on average, and for each of them the power of about 630 beams is added up:
0.75 µs per satellite.

| Part | Share |
|---|---|
| Sum over the table of beams of one channel | 40 to 44 % |
| Array factors, one for each of the 84 lines of beam centres | 17 % |
| Sines, cosines and powers: direction, element gain, receiving antenna | 20 % |
| Memory for the three lists that each sum needs | about 5 % |
| Which satellites are visible, and which serves | 1.5 % |

**Times of the link case shift by 5 to 20 % between builds whose sum over the beams compiles to the same
instructions.** A build with less work can therefore look slower. The reason was not found; where the lists lie in
memory is a guess.
Differences of the `link` case below about 15 % therefore say little: the same source with 16 to 48 bytes of padding takes
1.44 to 1.71 s on one thread.

## Attempts

One line per idea that was tried, also if it did not help. Times are the best of the repeats with one thread, before
and after, each against the state before that attempt. **The machine was busy all the time** (load 5 to 10 on four
processors), so `tools.benchmark` answered "cannot tell: machine busy" to every comparison. Rows marked H come from its
`--against` run, the others from 4 to 8 repeats taken in turns. Believe large differences and distrust those below
about 15 %. "Same" means that the check against the stored results passed; "-" that it was not run.

| Idea | Commit | Before and after | Check | Kept? Why |
|---|---|---|---|---|
| Fewer stages in the sampled grid search: the first, or the first two, made trivial (2 users, one time step), so that one stage does the work | - | the paper's region at 1000 km, the paper's grid, three runs each in turns: three stages 14.4, 15.1, 13.9 s; two 14.8, 16.0, 16.6 s; one 18.0, 15.1, 16.2 s | same 15 designs of 56 satellites in all three | no: nothing to gain. A candidate is rejected at its first gap in any stage, so a bad one is cheap everywhere; 11 of the 14 s are the full check of the 17 designs that reach the last stage. The coarse stages only order the samples well (264 samples reject 18 839 of 18 870 candidates; 6 samples reject 14 399). The stages were made for MATLAB, where every simulation ran to its end. The exact search has none and answers the same request in 1 to 2 s |
| Compute the sine of the elevation limit once per group of users, not per user and time step | `400a2f2` | H coverage 2887 → 2400 ms (four threads 2109 → 1830); link 1154 → 1236, which is noise | same | yes. The kernels take a group of users, as `find_deepest_gap` did already |
| One list of satellites for all users together: those that somebody in the region can see | - | coverage 2855 → 1081 ms | - | no: the next row is better and needs the same code |
| A list for each group of neighbouring users | `20a70da` | H coverage 2902 → 529 ms (four threads 1839 → 514); link 1563 → 1679, of which visibility 34 → 22; stage 1 and 3 of the search unchanged | same | yes. The bound is one physics function, the lists are in `machinery/`, the visibility rule is untouched |
| The same with a square root and the largest distance worked out for every group | - | coverage 2697 → 1223 ms | - | no: comparing with a plane does the same without either |
| Groups of 8, 16, 32 or 64 users | in `20a70da` | coverage 806, 523, 436, 518 ms | - | 32 |
| AVX2 for the whole module, before the lists existed (`-march=x86-64-v3`) | - | coverage 3116 → 1960 ms | - | no, see the next row |
| AVX2 or AVX-512 for the whole module, with the lists | - | coverage 528 → 479 (AVX2), 504 ms (AVX-512); link, with the split tables below, 1255 → 1219, 1383 ms | - | no: lists of four satellites and rows of 15 beams are too short for wide instructions. Choosing them at run time would need `target_clones` in physics files or a second module |
| Link: two tables without holes for the beams of a channel. A hexagonal grid is two rectangular grids, so half of the present table is empty | - | link 1415 → 1267, 1425 → 1255, 1391 → 1230, 1383 → 1260, 1432 → 1239, 1380 → 1334, 1188 → 1176, 1326 → 1137 ms | same | no: 1.0 to 1.2 times, for 35 more lines and one more concept in `beam_gain.cpp`. It is the only link idea that helped, and the first to take up again if the link must be faster |
| Link: the numbers of the beam lines in one array each, so that the array factors are vectorised | - | link 1443 → 1712 ms; on top of the split tables 1230 → 1239, 1260 → 1243 | - | no: that function took 15 % less time, the whole did not |
| Link: work out the receiving antenna's size and the direction it points in once | - | link 1366 → 1483, 1383 → 1453 ms | - | no measurable gain. It spares 2 % of the work |
| Link: turn the table, so that the inner loop runs over the 53 lines of v, not the 31 of u | - | link 1432 → 1441, 1380 → 1558 ms | - | no |
| Link: the dot product of each row with `std::transform_reduce`, without the list of partial sums | - | link 1188 → 1575, 1326 → 1577 ms | - | no: shorter to read, but slower |
| GPU loop: one list of satellites for all users at each time step, instead of all 60 | `1e5118c` | the large case of `tools/gpu_benchmark.py` on PoCL, which runs on the processor, four threads: 21.0 → 6.5 s. The processor kernel takes 4.1 s | same counts as the processor kernel | yes. No real GPU was measured |
| GPU loop: a list for each group of 64 neighbouring users | - | 2000 time steps on PoCL, against one list: the device's part 0.6 → 0.31 s, but 0.11 s more on one processor thread to make the lists. Groups of 32: 0.24 and 0.20 s; of 256 and more: little or no gain | same totals | not now: on a device ten times faster than this processor it would save 0.03 s, about what the lists cost even if four threads share them, and the kernel needs a second index. Decide after the run on a real GPU |
| Exact search: the place where the middle inclination of a layout has its gap, looked up for all other inclinations in the simulation | - | one process: `one` 34.4, 35.4 → 1.4, 1.4 s; `global` 26.5, 27.3 → 4.5, 4.2 s; `eight` 173 → 10.3 s | same designs and margins | **yes, this is the gain.** No proof is involved: each rejection is a user seen without a satellite |
| Exact search: evaluate the points in C++ instead of NumPy | - | alone: `one` 34.4, 35.4 → 26.2, 25.1 s; `global` 26.5, 27.3 → 20.1, 19.6 s. On top of the row above: `one` 1.4 → 1.0 s; `global` 4.4 → 3.0 s; `eight` 10.3 → 6.8 s. The kernel itself is 5 to 7 times faster | same; the kernel against its twin | yes |
| Let the compiler compute several satellites at once in that kernel, by keeping one maximum per place in a group | - | 1000 satellites: 2.4 → 1.65 ns each; 56: 3.5 → 3.05 ns | same | yes, it is no longer code |
| If the first gap met is shallower than 0.02 degrees, look for the deepest one, which more inclinations share | - | prototype: `one` 0.98 → 1.07 s, `global` 3.45 → 3.65, `eight` 7.5 → 8.5; as many checks as before (5694 and 5709) | same sizes | no: finding the deepest gap costs more than it saves |
| Try the last places where other layouts had their gaps first, on the next layout | - | with the last three places 65 to 80 % of the candidates need nothing else; `one` 1.3 → 1.5 s, `global` 3.05 → 2.3 s | same sizes | no: a quarter in one case, nothing in the other, and the gap on record would depend on the number of processes |
| Do not try sizes whose footprints together are too small for the band | - | an upper limit of the gain, starting at half of the smallest size: `one` 0.95 → 0.8 s, `global` 3.2 → 2.4 s | - | no: it needs a proof of its own for at most a quarter |
| What a gap says about another phasing or number of planes | - | reasoned: one step of phasing moves the satellites of the outer planes by several degrees, a gap is 0.01 to a few degrees deep. The proven rate (1 degree per degree) settles nothing | - | no. The row on the last places is what is left of it. A gap at one height is used for all lower ones already |
| No branch and bound: at one phase, a band is covered if finitely many points are, those where the edges of footprints cross each other or the edge of the band | - | reasoned, below | - | no |
| Turn longitude into intervals: on one parallel at one phase each satellite covers one interval, exactly, on the ellipsoid too. The boxes are then only latitude and phase | - | reasoned: some 500 boxes instead of 8000 points, each with 56 intervals to compute and sort, about 1 µs per interval end: 0.5 ms against 1.3 ms for a proof. All proofs together are 1 % of a request | - | no: too little to gain for a new proof |
| Keep the grid of candidates and the formula Stars of the overview for the next orbit height | - | 71 heights, one process, processor time: Delta 28.9, 27.4 → 19.5, 23.8 s; Star 15.4, 15.4 → 15.4, 15.2 s | same | yes, two lines: the grid of the Deltas has 863 136 rows |
| At least four batches per process | - | not measurable on the busy machine: `global` with two processes 3.0 → 2.4 to 3.0 s | same | yes: a size with 20 layouts went to one process before |
| The exact check on a device, a wave of many constellations at once (`docs/gpu.md`) | - | PoCL, 512 000 points under 56 satellites: 305 ms on the processor, 316 ms; 131 072 points under 1600: 324, 552 ms | same, to the last bit | as a tested part, not used by a search: evaluating points is 6 to 8 % of a request |

**Why crossing points do not replace the branch and bound.** At one phase the argument is right: an uncovered patch has a corner,
and the corners are crossings of footprint edges, with each other or with the edge of the band (a few hundred for 56 satellites),
or a footprint or a parallel has no crossing at all. But coverage is asked for every phase, and the crossings move.
The deepest gap over place and phase is where up to four satellites are equally far away. For a Walker
constellation one of them can be fixed; the other three come from the ten or fifteen in reach, so there are 100 to 500 systems of
three equations. On a sphere they are trigonometric; on the ellipsoid a footprint is no circle, so each needs an iteration, and a
proof that the iteration missed no solution. Solving them on a sphere and allowing for the difference leaves everything open whose
margin is below about 0.2 degrees, which is most of what the paper reports. Against that stands a branch and bound that proves a
design in 8000 points, 1.3 ms of arithmetic. There are 12 such proofs in a request of one second.

## Ideas worth trying

The gains are estimates from the profile. The first two are what is left for the exact search.

| Idea | Why | Expected gain | Likely to pay? |
|---|---|---|---|
| SGP4 on the GPU | open implementations exist (for example in CUDA, in JAX and in PyTorch; check each licence against this repository's before taking code) | none for a search: the sampled grid search of the paper's region at 1000 km takes 12.5 s with two-body orbits and 12.8 s with SGP4 on one thread (3.7 and 3.9 s on four), so propagation is about 2 % of it | no, until simulations of thousands of satellites are what is slow; then measure first |
| Place the satellites of a candidate once, not four times (check, simulation twice, neighbours), and write the overview from what is in memory instead of reading all files again | 10 to 15 % of a request | 1.1 times | yes, when somebody edits these files anyway |
| Sort the users by place before they are cut into groups, and give the results back in the old order | users in random order gain little or nothing from the short lists of satellites | random users: up to 4 times in coverage; no effect on users that come in rows | only if such runs become long; it belongs in `machinery/` |
| Add up the counts on the GPU | with a GPU, the processor still computes positions, reads back every cell and adds up: 1.7 s of the large case, against 4.1 s for the whole case without a GPU | a GPU can be at most 2.4 times faster than this processor until then | only if the run on a real GPU shows that this part is what is left. The cells that the processor recounts must then be sent back separately |
| Leave out interfering satellites whose signal cannot matter | the link simulation spends 0.75 µs on each of 8 satellites per user and time step | unknown: nobody has looked at how many are negligible | first the user must decide what may be neglected: it changes results |
| Link simulation on the GPU | the sum over the beams is long, regular and the same for every user | large, but needs double precision or a tolerance | see `docs/gpu.md` |
| Sampled search only. Test a whole parallel at once: a satellite covers one interval of longitudes on each parallel. If the intervals close the circle, no user on it has a gap. Only the others are tested user by user | stage 3 has 2146 users but only 22 parallels | stages 2 and 3 when a design passes: 3 to 10 times | yes, the largest gain, and the most work. Users near the end of an interval must be tested the old way, so that rounding changes nothing |
| Sampled search only. Run stage 1 for a batch of candidates in C++ | 62 % of a rejected candidate is Python, and Python threads wait for each other | stage 1: 2 to 3 times with one thread, up to 10 with four; the sweep: up to a third less time | yes, but it moves the start times or the order of evaluation into C++ |
| Place the users of a stage once and keep them | half of the time of a candidate that fails in stage 2 or 3, a quarter in stage 1 | those cases: 1.3 to 2 times. Search: 2 % | small, but simple; it matters more once the rest is faster |
| Test several users, or several satellites, per instruction in `find_deepest_gap` | it is scalar | uncertain: it needs only 2.7 tests per user now, and a wide test does more of them | only together with leaving out satellites |
| Single precision with a second look near the limit | twice as many numbers per instruction | little on the processor since the lists of satellites are short. The GPU does this | no: the second look complicates the one rule that must stay readable |
| Advance the angle of a satellite by addition formulas instead of sine and cosine | two thirds of a Kepler position | positions: 2 times. Search: 3 % | no, unless positions become the largest part |
| Interpolate precession and nutation | 98 % of a position with `iau_2006` | that frame: 10 times or more | only for runs that use `iau_2006`, which is no longer the default |
| Use the symmetry of a Walker constellation | after a fraction of an orbit the pattern repeats, turned about the axis | none here | not in the sampled search: it would replace samples by others and so change which gap is found. It belongs in the exact check |
| Try other time steps or users first | gaps would be found sooner | small: most failing designs fail at the first step already | no: it changes which gap is reported as the first |
| Keep the threads of the pool between simulations | 30 µs per simulation with several threads | nothing in the search | no |
