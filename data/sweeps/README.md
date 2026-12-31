# Altitude sweeps

The smallest constellation that covers the paper's region (54.6° to 83.7° N, minimum elevation 20°) at each orbit
height from 500 to 1200 km in steps of 10 km. **These are results of this program, not MATLAB's.** The MATLAB sweep
behind the paper is `data/paper_delta_sweep.csv`.

| Folder | What was searched | Wall time |
|---|---|---|
| `star` | polar Walker Stars, preset `star` | 16 s |
| `regional_delta` | Walker Deltas, preset `regional_delta` | 198 s |

A design is accepted if no sampled user is ever without a satellite, in three stages of ever more users and time steps, from
three random start times. It is rejected at the first gap that is found. Inclinations count from the Earth's own equator
(`earth_frame = "equator_of_date"`).

Each folder holds:

| File | Content |
|---|---|
| `config.toml` | all settings, with the seed (0) |
| `optimal_constellations.csv` | one row per orbit height and kind of design, see below |
| `summary.json` | totals over all orbit heights, commit, versions, number of threads |
| `altitudes/*.json` | per orbit height: all passing designs of the smallest size, stage counts, times; and in `sizes`, per number of satellites, how many designs were rejected, after how many samples, at which latitudes, and which one came closest |

The program also writes a table of every simulated candidate per orbit height, with the place and time of its first gap
(`altitudes/*.h5`, 6 MB for `regional_delta`). Those are not stored here; the command below makes them again. To ask
about one design, no table is needed. This says where and when it has a gap, and draws it:

    walkersim synthesize explain data/sweeps/regional_delta --orbit-height-km 1060 --planes 10 --sats-per-plane 5 \
        --phasing 6 --inclination-deg 73.55 --draw gap.png

## optimal_constellations.csv

The first seven columns are those of `data/optimal_constellations.csv` and `data/paper_delta_sweep.csv`.
`constellation_type` is one of:

- `walker_star_analytical`: the polar Star from the street-of-coverage formula, for comparison;
- `walker_delta`: the result of the search for Deltas;
- `walker_star_numerical`: the result of the search for Stars.

A search usually finds several designs of the smallest size. The row shows one of them: the design with the fewest
planes that also passes one step of inclination (0.09°) higher and lower, in the middle of its band. Only if no design
has that tolerance do the fewest planes decide alone. `num_passing`, `min_passing_inclination_deg` and
`max_passing_inclination_deg` describe all passing designs together, also where they differ in planes or phasing.

The table follows from the files in `altitudes/`. To write it again without a search:

    walkersim synthesize table data/sweeps/regional_delta

## How they were made

On 2026-12-30 with 3 threads on a shared four-core Intel Xeon at 2.10 GHz, from the commit in `summary.json`:

    walkersim synthesize numerical star --threads 3 --output runs/star
    walkersim synthesize numerical regional_delta --threads 3 --output runs/regional_delta

A sweep that was stopped continues when the same command is given again. Other programs used the same processors,
so the times are upper limits. In the axes of the year 2000 the same two searches took 38 and 500 s. The paper's filtering table for a sweep folder comes from
`walkersim figure table-filter-performance --sweep DIR`.

## Where the result is too small

A gap that was found is real. That none was found is evidence, not proof, and for the Walker Deltas it is weak evidence.
The exact check (`docs/certificate.md`) looks at every place and time. It finds a gap in the design shown at 29 of the 71
heights. At 22 of them every design that passed has one, so the smallest Delta that covers has more satellites than the
table says:

| Height (km) | 520 | 560 | 570 | 580 | 640 | 650 | 660 | 680 | 690 | 700 | 740 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Found here | 153 | 144 | 140 | 132 | 110 | 110 | 110 | 100 | 100 | 96 | 90 |
| Smallest that covers | 161 | 147 | 144 | 138 | 119 | 119 | 119 | 110 | 108 | 100 | 92 |

| Height (km) | 750 | 780 | 840 | 850 | 890 | 980 | 1050 | 1060 | 1120 | 1150 | 1160 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Found here | 90 | 80 | 75 | 75 | 68 | 56 | 52 | 50 | 48 | 42 | 42 |
| Smallest that covers | 92 | 90 | 76 | 76 | 72 | 60 | 54 | 54 | 50 | 48 | 46 |

In these gaps the best satellite stands up to 0.8° below the limit. More start times hardly help: 24 of the 29 designs
pass from each of 20. The users of the last stage stand on 22 parallels, 1.4° apart, and the gaps of a constellation lie
at fixed latitudes, in narrow bands (0.2° wide at 520 km). If no parallel runs through a band, no user ever sees the gap.

For the Walker Stars the formula is the better guide. At 520 km (154 satellites) and 720 km (100) the search accepts a design
whose best satellite is 0.0006° and 0.002° too low at the southern edge of the region. The formula's 160 and 102 cover.

## Against the paper's sweep

The Star sweep equals the exact formula at the other 69 heights. The Delta sweep has the paper's size at 64 heights and a
smaller one at 7:

| Height | Paper | Here | Why |
|---|---|---|---|
| 920 km | 68 (4 x 17) | 64 (8 x 8) | It covers, with 0.005° of elevation to spare at the southern edge. In the axes of the year 2000, which the paper used, its best satellite is 0.15° too low there. |
| 520 km | 161 (23 x 7) | 153 (17 x 9) | It has a gap of 0.23° (degrees of elevation missing) that the samples miss. |
| 740 km | 92 (23 x 4) | 90 (18 x 5) | The same, 0.53°. |
| 780 km | 90 (15 x 6) | 80 (10 x 8) | The same, 0.30°. |
| 840 km | 76 (19 x 4) | 75 (25 x 3) | The same, 0.37°. |
| 1050 km | 54 (9 x 6) | 52 (4 x 13) | The same, 0.41°. |
| 1120 km | 50 (10 x 5) | 48 (16 x 3) | The same, 0.35°. |

## The rule of the paper

The paper accepted a design by coverage thresholds (99, 99.9 and 99.999 % of the time for the worst-covered user) and
from one start time. That search, and the paper's filtering table in its original layout:

    walkersim synthesize numerical configs/delta_sweep_coverage_threshold.toml --output runs/threshold
    walkersim figure table-filter-performance --sweep runs/threshold

That file also gives the orbits in the axes of the year 2000, as the paper did. The paper's first stage did not; that can
be set from Python, see `stages_of` in `src/walkersim/synthesis/stages.py`.
