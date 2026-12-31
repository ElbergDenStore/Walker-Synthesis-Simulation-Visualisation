# Walker Deltas that cover the region from 1000 km

The result of one grid search by this program. It is not MATLAB's result: the file behind the paper's
Fig. 8 is lost, and this search repeats it. The figures `gridsearch-planes`, `gridsearch-inclination` and
`gridsearch-phasing` are drawn from it.

The search uses the preset `regional_delta` (54.6° to 83.7° N, minimum elevation 20°) and its three stages. Two
settings differ:

- It goes on until 500 designs are found, not one. With up to 69 satellites it found 567.
- It starts at 54 satellites, as the paper's figures do. The exact check finds
  a gap in every design with fewer than 56 (`data/certificate/exact_delta_earth_axis.csv`).

| File | Content |
|---|---|
| `config.toml` | all settings, with the seed |
| `passing_designs.csv` | the 567 designs, with the coverage of the worst-covered user (100 %) and the time taken per stage |
| `tiers.csv` | per satellite count: candidates simulated, and how many passed each stage |
| `sizes.json` | per satellite count: after how many samples and at which latitudes the rejected candidates had a gap |
| `summary.json` | stage counts, times, commit, versions, machine |

`evaluation_time_*_s` and the times in `summary.json` were measured while other programs used the same processors.
The candidates that failed are not stored; `gridsearch_files.py` lists them again from `config.toml` and `tiers.csv`.

Every design passed without a gap from three start times. That is evidence, not proof: the
exact check (`docs/certificate.md`) finds a gap in 54 of the 567, at latitudes where none of the search's users stands. With 56
satellites it leaves 12 of the 14, at 76.18 to 77.18 degrees. Inclinations count from
the Earth's own equator (`earth_frame = "equator_of_date"`).

To repeat the search (43 s with 3 threads on a shared four-core Intel Xeon at 2.10 GHz), run this in the root of the repository:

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
