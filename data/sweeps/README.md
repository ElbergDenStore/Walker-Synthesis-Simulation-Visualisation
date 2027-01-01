# Altitude sweeps

The smallest constellation that covers the paper's region (54.6° to 83.7° N, minimum elevation 20°) at each orbit
height from 500 to 1200 km in steps of 10 km. **These are results of this program, not MATLAB's.** The MATLAB sweep
behind the paper is `data/paper_delta_sweep.csv`.

| Folder | What was searched | Wall time |
|---|---|---|
| `star` | polar Walker Stars, preset `star` | 35 s |
| `regional_delta` | Walker Deltas, preset `regional_delta` | 1.5 min |

Every design is decided exactly, for every place in the region and all time (`verification = "exact"`). It is rejected at
the first gap met, and accepted with a proof and a margin. Inclinations count from the Earth's own equator (`earth_frame =
"equator_of_date"`).

## What is proven

- **Every design listed here covers the region at all times**, on circular two-body orbits. `margin_deg` is how far its
  footprints could shrink, as an angle at the Earth's centre: no place has a smaller margin at any time.
- **Every smaller design of the search grid has a gap**: a place and a time without a satellite. The simulation, which
  computes the satellites with other code, confirms each one, at this or a greater height: a Delta with a gap at one height
  has one at every lower height, so it is tried only once. A Star is tried at every height, because the distance between its
  planes changes. No design was left undecided (`docs/certificate.md` says when that can happen).
- The numbers of satellites, and all designs of the smallest size, equal those of the separate exact search in
  `data/certificate/` at all 71 heights. `tests/synthesis/test_stored_sweeps.py` compares them.
- An independent agent with code of its own found no gap in the design of each height with the smallest margin, and none that
  covers among 64 828 smaller ones drawn at random (`docs/certificate.md`, "Independent check").

Not proven: other motion than two-body (real orbits rise and fall by some kilometres, which uses up more than the margin of
many of these designs), and designs between the steps of the grid. `docs/certificate.md` explains the proof and its limits.

These sweeps used to be made by sampling users and times. Of the 71 Deltas shown then, 29 had a gap that no sample met, and
at 22 heights the number of satellites was too small. They are in the git history, last in commit a1999882, with the verdicts on
them in `data/certificate/`. Even 460 million samples of one design miss gaps that the proof finds.

## Files

Each folder holds:

| File | Content |
|---|---|
| `config.toml` | all settings; those for a sampled search, such as the seed, were not used |
| `optimal_constellations.csv` | one row per orbit height and kind of design, see below |
| `summary.json` | totals over all orbit heights, commit, versions, number of threads |
| `altitudes/*.json` | per orbit height: all designs of the smallest size with their margins, how many candidates were decided, times; and in `sizes`, per number of satellites, how many designs were rejected, after how many samples (places and times looked at), at which latitudes the first gaps were, and which design took the most samples to reject |

A search made today records other gaps, not other designs. The inclinations of one layout (equal planes, satellites per
plane and phasing) are decided together: one is checked, and the simulation looks at the place and time of its gap for all others.
Those without a satellite there are rejected at that shared place. The sweeps here were made before, with a check for every
candidate, so their `sizes` count each candidate's own first gap.

The time of a gap in the files here, `time_utc` of a `closest` design, is cut to the millisecond. Searches made today also
store `seconds_since_start`, the time in full, with which a simulation shows even the shallowest gap again. Folders
without it load as before, and `walkersim synthesize explain` works on them, because it judges the design again.

The program also writes a table of every candidate per orbit height, with the place and time of the gap that rejected it
(`altitudes/*.h5`, 6 MB for `regional_delta`). Those are not stored here; the commands below make them again. To ask
about one design, no table is needed. This says where and when its worst gap is, and draws it:

    walkersim synthesize explain data/sweeps/regional_delta --orbit-height-km 1060 --planes 10 --sats-per-plane 5 \
        --phasing 6 --inclination-deg 73.55 --draw gap.png

## optimal_constellations.csv

The first seven columns are those of `data/optimal_constellations.csv` and `data/paper_delta_sweep.csv`.
`constellation_type` is one of:

- `walker_star_analytical`: the polar Star from the street-of-coverage formula, for comparison;
- `walker_delta`: the result of the search for Deltas;
- `walker_star_numerical`: the result of the search for Stars.

A search usually finds several designs of the smallest size. The row shows the one with the largest margin, because the
margin is what the errors of a real orbit use up. `margin_deg` is that margin, rounded down; it is empty for the formula.
`num_passing`, `min_passing_inclination_deg` and `max_passing_inclination_deg` describe all passing designs together, also
where they differ in planes or phasing. `altitudes/*.json` lists each of them with its margin, for a reader who values fewer
planes more.

The table follows from the files in `altitudes/`. To write it again without a search:

    walkersim synthesize table data/sweeps/regional_delta

## How they were made

On 2026-12-31 with 3 processes on a shared four-core Intel Xeon at 2.10 GHz, from the commit in `summary.json`:

    walkersim synthesize grid star --threads 3 --output runs/star
    walkersim synthesize grid regional_delta --threads 3 --output runs/regional_delta

A sweep that was stopped continues when the same command is given again. Other programs used the same processors, so the
times are upper limits. The paper's table of candidates and times, for a sweep folder, comes from
`walkersim figure table-filter-performance --sweep DIR`.

## Against the paper's sweep

The Star sweep has the size of the street-of-coverage formula at all 71 heights (with the exact distance between planes,
`docs/baseline.md`). The Delta sweep has the paper's size at 54 heights and another one at 17:

| Height (km) | 560 | 570 | 580 | 640 | 650 | 660 | 680 | 690 | 700 |
|---|---|---|---|---|---|---|---|---|---|
| Paper | 144 | 140 | 132 | 110 | 110 | 110 | 100 | 100 | 96 |
| Here | 147 | 144 | 138 | 119 | 119 | 119 | 110 | 108 | 100 |

| Height (km) | 750 | 850 | 890 | 920 | 980 | 1060 | 1150 | 1160 |
|---|---|---|---|---|---|---|---|---|
| Paper | 90 | 75 | 68 | 68 | 56 | 50 | 42 | 42 |
| Here | 92 | 76 | 72 | 64 | 60 | 54 | 48 | 46 |

Where the paper has fewer satellites, every design of its size has a gap that its samples missed. At 920 km the 8 x 8 found
here covers with a margin of 0.0023°; in the axes of the year 2000, which the paper used, it has a gap at the southern edge.

## The rule of the paper

The paper accepted a design by coverage thresholds (99, 99.9 and 99.999 % of the time for the worst-covered user), with
users in rows on at most 22 latitudes and from one start time. That search, and the paper's filtering table in its original
layout:

    walkersim synthesize grid configs/delta_sweep_coverage_threshold.toml --output runs/threshold
    walkersim figure table-filter-performance --sweep runs/threshold

That file also gives the orbits in the axes of the year 2000, as the paper did. The paper's first stage did not; that can
be set from Python, see `stages_of` in `src/walkersim/synthesis/stages.py`.
