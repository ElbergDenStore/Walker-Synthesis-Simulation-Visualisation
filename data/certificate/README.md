# Verdicts behind docs/certificate.md

Do the selected designs really cover the paper's region (54.6° to 83.7° N, minimum elevation 20°) at all times?
`docs/certificate.md` says what the numbers mean. `src/walkersim/exact_coverage/` holds the check, and
`src/walkersim/certification/` the experiments with it.

Made on 2026-12-30 and 31 with 3 threads of a shared four-core Intel Xeon at 2.10 GHz. Commands, from the root of the
repository, after

    export OPENBLAS_NUM_THREADS=1      # each process then uses one processor
    alias certify="uv run walkersim certify"

| File | Command | Seed | Wall time |
|---|---|---|---|
| `exact_delta_earth_axis.csv` | `certify search regional_delta --output FILE` | none | 11 min |
| `exact_delta_year_2000_axes.csv` | the same with `--frame iau_2006` | none | 9 min |
| `exact_star_*.csv` | `certify search star`, with and without `--frame iau_2006` | none | 1 min each |
| `designs.csv` | `certify designs --output FILE` | 0 (gap shares only) | 2 min |
| `corrected_counts.csv` | `certify counts --data ../sampled/data --output FILE`, see below | none | 1 s |
| `false_acceptance.csv` | `certify false-acceptance --output FILE` | 0 | 4 min |
| `planted_gaps.csv` | `certify planted-gaps --output FILE` | 0 | 1 min |
| `masks.csv` | `certify masks --output FILE` | 0 | 15 s |
| `rejected.csv` | `certify rejected --output FILE` | 0 | 6 min |
| `brute_force.csv` | `certify brute-force --output FILE` | 0 | 2 min |
| `strict.csv` | `certify strict --output FILE` (continues when started again) | 29 | 1.1 h |

`designs` and `counts` read the results of `search`, so `search` comes first. The seeds are in the code. The commits: the
one that last changed the code of the check or the experiment before the file, except `brute_force.csv`, which is older.

`designs.csv` and `exact_*_year_2000_axes*.csv` were made again on 31 December, after the correction of what the motion of the
Earth's axis can take away (`docs/certificate.md`, "Independent check"). No verdict changed. The other `exact_*` files came out
the same, but for 0.0001° in some margins, and were left as they are. In `designs.csv` the rows `regional_delta` and `star` are
the designs of the present, exact sweeps. The verdicts on the designs of the sampled sweeps are in the version of commit
a1999882.

`masks.csv`, `planted_gaps.csv` and `rejected.csv` were made when the first two stages of a sampled search had one time step
more, at their end: 18 and 274 instead of 17 and 273. The last stage, on which the conclusions rest, is the same.

The columns `*_sampled_sweep` of `corrected_counts.csv` describe the sampled sweeps, which `data/sweeps/` no longer holds. The
command refuses the exact ones. It needs the older folder:

    git worktree add ../sampled a1999882
    certify counts --data ../sampled/data --output FILE

## The two choices of axes

`equator_of_date`, "Earth axis": the orbits are given about the Earth's axis, as everywhere in this program. `iau_2006`,
"year 2000 axes": the orbits are given in the axes of the year 2000, as in the published paper. The Earth's axis is
tilted by 0.14° against them. In `designs.csv` and `strict.csv` the column `earth_frame` says which one a row uses: the
second for the paper's designs, the first for all others.

No file holds the four shallow gaps on other dates (`docs/certificate.md`, "Verdict on the paper as published"). One of them:

    from datetime import UTC, datetime, timedelta
    from walkersim.exact_coverage.exact_check import Design, ZoneRequirement, check_exactly
    design = Design("delta", 1050e3, 78.363636, num_planes=9, sats_per_plane=6, phasing=5)
    for days in (-730, *range(0, 366, 30), 365):
        date = datetime(2025, 6, 1, tzinfo=UTC) + timedelta(days=days)
        zone = ZoneRequirement((54 + 35 / 60, 83 + 40 / 60), 20.0, "iau_2006", date)
        print(date.date(), check_exactly(design, zone, tolerance_deg=1e-5).lowest_margin_deg)

Nor does any file hold the bands of latitude in which the gaps of the paper's 38 designs lie (`docs/certificate.md`, "Why the sampled
test accepted designs with gaps"). They were found by asking the exact check about single parallels, 0.01° apart or closer, between the first and
the last latitude of `false_acceptance.csv`. The two bands of the 640 km design, 1.3 and 1.1° high:

    import numpy as np
    from walkersim.exact_coverage.exact_check import Design, ZoneRequirement, find_gap
    design = Design("delta", 640e3, 78.363636, num_planes=22, sats_per_plane=5, phasing=16)
    latitudes = np.arange(54.6, 61.5, 0.01)
    print([x for x in latitudes.round(2) if find_gap(design, ZoneRequirement((x, x), 20.0, "iau_2006")).has_gap])

## Columns

- `lowest_margin_deg`: the smallest margin over the whole region and all time, in degrees of central angle. Negative: about
  the radius of the largest uncovered cap (exactly so on a sphere). The proven lower bound is at most 0.001° below it.
- `verdict`: `covers`, `covers at start date only` (proven for 2025-06-01, but the margin is smaller than what the motion
  of the Earth's axis within a year can take away; `iau_2006` only), or `gap`. A gap is proven for 2025-06-01 too. In
  `iau_2006` one shallower than 0.0062° could close within a year; the four such gaps in the paper's designs (540, 620,
  1050, 1170 km) do not.
- `gap_confirmed_by_simulation`: the kernel of the grid search also finds the worst place uncovered at that time.
- `gap_area_time_share`: f_A f_T, from 200 000 random points around the gaps, good to a few percent; `gap_time_share` is
  f_T and `gap_area_share` their quotient, the mean area while there is a gap.
- `exact_*.csv`: `num_smaller` candidates have fewer satellites, and each has a gap, confirmed by simulation at this or a greater
  height; `num_smaller_checked_here` counts those checked at this height (none at 500 and 1000 km, for example).
  `num_covering_for_a_year` is 0 at 500, 600, 610 and 720 km in the year 2000 axes: these counts hold for the start date
  only. Decided in all: 696 303 Deltas about the Earth's axis (695 160 gaps, 1 143 covering), 701 298 in the other axes. `*_designs.csv` lists every covering design of the smallest size.
- `false_acceptance.csv`: the paper's designs that have a gap, through stage 3 from 100 start times. `num_user_rows_in_gap`
  counts the latitudes of the stage's user grid that lie between the southern and northern end of the gaps. `gap_south_deg` and
  `gap_north_deg` are these ends: the first and the last uncovered latitude found. They are not the height of one gap. Thirteen of the designs
  have several bands of gaps with covered latitudes between them, and the ends then lie up to 29° apart (1150 km).
- `strict.csv`: `num_uncovered_samples` of `num_ues` x `num_steps`; `paper_step` is 660 s, `short_step` 10 s.
- `rejected.csv`: `num_of_those_accepted` counts the resampled candidates that pass all stages from at least one of
  `num_starts` other start times. `num_smaller` counts the candidates below `size_found`, the size at which the sampled search
  stopped. At 700 km that is 96, not the proven 100.
