# Altitude sweeps

The smallest constellation that covers the paper's region (54.6° to 83.7° N, minimum elevation 20°) at each orbit
height from 500 to 1200 km in steps of 10 km. **These are results of this program, not MATLAB's.** The MATLAB sweep
behind the paper is `data/paper_delta_sweep.csv`.

| Folder | What was searched | Wall time |
|---|---|---|
| `star` | polar Walker Stars, preset `star` | 48 s |
| `regional_delta` | Walker Deltas, preset `regional_delta` | 1244 s |

Each folder holds:

| File | Content |
|---|---|
| `config.toml` | all settings, with the seed (0) |
| `optimal_constellations.csv` | one row per orbit height and kind of design, see below |
| `summary.json` | totals over all orbit heights, commit, versions, number of threads |
| `altitudes/*.json` | per orbit height: all passing designs of the smallest size, stage counts, times |

The program also writes a table of every simulated candidate per orbit height (`altitudes/*.csv`). Those are not
stored here because of their size; the command below makes them again.

## optimal_constellations.csv

The first seven columns are those of `data/optimal_constellations.csv` and `data/paper_delta_sweep.csv`.
`constellation_type` is one of:

- `walker_star`: the polar Star from the street-of-coverage formula, for comparison;
- `walker_delta`: the result of the search for Deltas;
- `walker_star_numerical`: the result of the search for Stars.

A search usually finds several designs of the smallest size. The row shows one of them: of the architecture (planes,
satellites per plane, phasing) with the fewest planes, the design nearest the middle of its band of passing
inclinations. Of architectures with equally few planes, the one with the widest band counts. `num_passing`,
`min_passing_inclination_deg` and `max_passing_inclination_deg` describe all passing designs together, also where they
differ in planes or phasing.

The table follows from the files in `altitudes/`. To write it again without a search:

    walkersim synthesize table data/sweeps/regional_delta

## How they were made

On 2026-12-30 with 3 threads on a shared four-core Intel Xeon at 2.10 GHz, from the commit in `summary.json`. That
version had no command line yet and was started through `walkersim.synthesis.sweep.main`; the same as:

    walkersim synthesize numerical star --threads 3 --output runs/star
    walkersim synthesize numerical regional_delta --threads 3 --output runs/regional_delta

A sweep that was stopped continues when the same command is given again. Other programs used the same processors,
so the times are upper limits. The paper's filtering table for a sweep folder comes from
`walkersim figure table-filter-performance --sweep DIR`.

## Where the result depends on chance

Each candidate is simulated from a random start time, drawn from the seed. A design at the edge of what covers the
region has rare, short gaps, which the check meets from some start times and misses from others. At 1060 km the
paper's 50 satellites (10 x 5, phasing 6, 73.36°) pass from about one start time in four. With this seed they fail,
and the result is 52. At the other 70 heights the number of satellites equals the paper's.
