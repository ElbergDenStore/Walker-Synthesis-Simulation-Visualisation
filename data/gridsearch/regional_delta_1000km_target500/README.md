# Walker Deltas that cover the region from 1000 km

The result of one grid search by this program. It is not MATLAB's result: the file behind the paper's
Fig. 8 is lost, and this search repeats it. The figures `gridsearch-planes`, `gridsearch-inclination` and
`gridsearch-phasing` are drawn from it.

The search uses the preset `regional_delta` (54.6° to 83.7° N, minimum elevation 20°) and its three stages. Two
settings differ:

- It goes on until 500 designs are found, not one. It finished the size it was at, 69 satellites, and has 502.
- It starts at 54 satellites, as the paper's figures do. An earlier search without this minimum found no
  design with fewer than 56 (`docs/findings.md`, 10d).

| File | Content |
|---|---|
| `config.toml` | all settings, with the seed |
| `passing_designs.csv` | the 502 designs, with their start time and the coverage of the worst-covered user in each stage |
| `tiers.csv` | per satellite count: candidates simulated, and how many passed each stage |
| `summary.json` | stage counts, times, commit, versions, machine |

`evaluation_time_*_s` and the times in `summary.json` were measured while other programs used the same processors.
The candidates that failed are not stored; `gridsearch_files.py` lists them again from `config.toml` and `tiers.csv`.

At the ends of an inclination band, whether a design passes depends on its random start time. With another seed
the bands can therefore end one step (0.09°) earlier or later.

To repeat the search (about 4 minutes with 3 threads), run this in the root of the repository:

```python
from dataclasses import replace

from walkersim.config import load_preset
from walkersim.plotting.figures.gridsearch_files import write_gridsearch
from walkersim.synthesis.gridsearch import gridsearch

config = replace(
    load_preset("regional_delta"),
    run_name="regional_delta_1000km_target500",
    target_num_candidates=500,
    min_total_sats=54,
)
result = gridsearch(config, orbit_height_m=1000e3, num_threads=3)
write_gridsearch(result, "data/gridsearch/regional_delta_1000km_target500", num_threads=3)
```
