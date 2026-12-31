# Verdicts behind docs/certificate.md

Do the selected designs really cover the paper's region (54.6° to 83.7° N, minimum elevation 20°) at all times?
`docs/certificate.md` says what the numbers mean; `src/walkersim/certification/` holds the code.

Made on 2026-12-30 and 31 with 3 threads of a shared four-core Intel Xeon at 2.10 GHz. Commands, from the root of the
repository, after

    export OPENBLAS_NUM_THREADS=1      # each process then uses one processor
    alias certify="uv run python -m walkersim.certification.command"

| File | Command | Seed | Wall time |
|---|---|---|---|
| `exact_delta_earth_axis.csv` | `certify search regional_delta --output FILE` | none | 11 min |
| `exact_delta_year_2000_axes.csv` | the same with `--frame iau_2006` | none | 16 min |
| `exact_star_*.csv` | `certify search star`, with and without `--frame iau_2006` | none | 1 min each |
| `designs.csv` | `certify designs --output FILE` | 0 (gap shares only) | 3 min |
| `corrected_counts.csv` | `certify counts --output FILE` | none | 1 s |
| `false_acceptance.csv` | `certify false-acceptance --output FILE` | 0 | 4 min |
| `planted_gaps.csv` | `certify planted-gaps --output FILE` | 0 | 1 min |
| `masks.csv` | `certify masks --output FILE` | 0 | 15 s |
| `rejected.csv` | `certify rejected --output FILE` | 0 | 6 min |
| `brute_force.csv` | `certify brute-force --output FILE` | 0 | 2 min |
| `strict.csv` | `certify strict --output FILE` (continues when started again) | 29 | about 1 h |

`designs` and `counts` read the results of `search`, so `search` comes first. The seeds are in the code. The commits: the
one that last changed the code in `src/walkersim/certification/` before the file, except
`exact_delta_year_2000_axes*.csv` and `brute_force.csv`, which are older (the check itself has not changed since).

## The two choices of axes

`equator_of_date`, "Earth axis": the orbits are given about the Earth's axis, as everywhere in this program. `iau_2006`,
"year 2000 axes": the orbits are given in the axes of the year 2000, as in the published paper. The Earth's axis is
tilted by 0.14° against them. In `designs.csv` and `strict.csv` the column `earth_frame` says which one a row uses: the
second for the paper's designs, the first for all others.

## Columns

- `lowest_margin_deg`: the smallest margin over the whole region and all time, in degrees of central angle. Negative: the
  radius of the largest uncovered cap. The proven lower bound is at most 0.001° below it.
- `verdict`: `covers`, `covers at start date only` (proven for 2025-06-01, but the margin is smaller than what the motion
  of the Earth's axis within a year can take away; `iau_2006` only), or `gap`.
- `gap_confirmed_by_simulation`: the kernel of the grid search also finds the worst place uncovered at that time.
- `gap_area_time_share`: f_A f_T, from 200 000 random points around the gaps, good to a few percent; `gap_time_share` is
  f_T and `gap_area_share` their quotient, the mean area while there is a gap.
- `exact_*.csv`: `num_smaller` candidates have fewer satellites, and each has a gap; those not checked at this height have
  one at a greater height. `*_designs.csv` lists every covering design of the smallest size.
- `false_acceptance.csv`: the paper's designs that have a gap, through stage 3 from 100 start times. `num_user_rows_in_gap`
  counts the latitudes of the stage's user grid that lie between the southern and northern end of the gaps.
- `strict.csv`: `num_uncovered_samples` of `num_ues` x `num_steps`; `paper_step` is 660 s, `short_step` 10 s.
- `rejected.csv`: `num_of_those_accepted` counts the resampled candidates that pass all stages from at least one of
  `num_starts` other start times.
