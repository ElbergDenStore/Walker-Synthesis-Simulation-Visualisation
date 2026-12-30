# Altitude sweeps

The smallest constellation that covers the paper's region (54.6° to 83.7° N, minimum elevation 20°) at each orbit
height from 500 to 1200 km in steps of 10 km. **These are results of this program, not MATLAB's.** The MATLAB sweep
behind the paper is `data/paper_delta_sweep.csv`.

| Folder | What was searched | Wall time |
|---|---|---|
| `star` | polar Walker Stars, preset `star` | 41 s |
| `regional_delta` | Walker Deltas, preset `regional_delta` | 548 s |

A design is accepted if no user is ever without a satellite, in three stages of ever more users and time steps, from
three random start times. It is rejected at the first gap that is found.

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
        --phasing 6 --inclination-deg 73.36 --draw gap.png

## optimal_constellations.csv

The first seven columns are those of `data/optimal_constellations.csv` and `data/paper_delta_sweep.csv`.
`constellation_type` is one of:

- `walker_star`: the polar Star from the street-of-coverage formula, for comparison;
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
so the times are upper limits. The paper's filtering table for a sweep folder comes from
`walkersim figure table-filter-performance --sweep DIR`.

## Where the result depends on chance

A gap that was found is real. That none was found is evidence, not proof: a design at the edge of what covers the region
has rare, short gaps, which three start times can miss. The heights at which only one or two designs pass are the
doubtful ones; `num_passing` shows them.

At four heights the paper's sweep has fewer satellites, because its design passed from its one start time:

| Height | Paper | Here | The paper's size passes from | Its gap |
|---|---|---|---|---|
| 570 km | 140 (20 x 7) | 144 | 14 of 20 start times | the best satellite stands 0.013° below the limit |
| 640 km | 110 (22 x 5) | 120 | 10 of 20 | 0.004° below |
| 1060 km | 50 (10 x 5) | 52 | 5 of 20 | 0.02° below |
| 1150 km | 42 (7 x 6) | 48 | 13 of 20 | 0.001° below |

## The rule of the paper

The paper accepted a design by coverage thresholds (99, 99.9 and 99.999 % of the time for the worst-covered user) and
from one start time. That search, and the paper's filtering table in its original layout:

    walkersim synthesize numerical configs/delta_sweep_coverage_threshold.toml --output runs/threshold
    walkersim figure table-filter-performance --sweep runs/threshold

The paper's first stage also used a simpler Earth frame. That can be set from Python, see `stages_of` in
`src/walkersim/synthesis/stages.py`.
