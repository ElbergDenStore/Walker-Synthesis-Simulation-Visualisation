# Walker Deltas that cover the region from 1000 km

The result of one grid search by this program. It is not MATLAB's result: the file behind the paper's
Fig. 8 is lost, and this search repeats it. The figures `gridsearch-planes`, `gridsearch-inclination` and
`gridsearch-phasing` are drawn from it.

The search uses the preset `regional_delta` (54.6° to 83.7° N, minimum elevation 20°), which decides every design exactly,
for every place and all time. Two settings differ:

- It goes on until 500 designs are found, not one. With up to 69 satellites it found 513.
- It starts at 54 satellites, as the paper's figures do. The altitude sweep tried the smaller ones: all of them have a gap
  (`data/sweeps/README.md`).

| File | Content |
|---|---|
| `config.toml` | all settings; those for a sampled search, such as the seed, were not used |
| `passing_designs.csv` | the 513 designs, each with its proven margin (degrees) and the time taken |
| `tiers.csv` | per satellite count: candidates decided, and how many cover |
| `sizes.json` | per satellite count: after how many samples (places and times looked at) and at which latitudes the rejected candidates had a gap |
| `summary.json` | counts, times, commit, versions, machine |

`evaluation_time_exact_s` and the times in `summary.json` were measured while other programs used the same processors.
The candidates that failed are not stored; `gridsearch_files.py` lists them again from `config.toml` and `tiers.csv`.

Every design is proven to cover on circular two-body orbits; `margin_deg` says how far its footprints could shrink. An
earlier version of this search sampled users and times and accepted 567 designs up to the same size. 54 of them have a gap, at
latitudes where none of its users stood. With 56 satellites 12 designs cover, at 76.18 to 77.18 degrees. Inclinations count
from the Earth's own equator (`earth_frame = "equator_of_date"`).

To repeat the search (10 s with 3 processes on a shared four-core Intel Xeon at 2.10 GHz), run this in the root of the repository:

```python
from dataclasses import replace

from walkersim.config import load_preset
from walkersim.plotting.figures.gridsearch_files import write_gridsearch
from walkersim.synthesis.gridsearch import gridsearch

config = replace(
    load_preset("regional_delta"),
    target_num_candidates=500,
    min_num_sats=54,
)
result = gridsearch(config, orbit_height_m=1000e3, num_threads=3)
write_gridsearch(result, "data/gridsearch/regional_delta_1000km_target500", num_threads=3)
```
