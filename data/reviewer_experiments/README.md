# Experiments for the reviewers

Four questions about the paper, answered with the exact check, and the paper's own search by samples to compare with. `docs/findings.md` (finding 5
and part B) says what the answers mean for the text. **These are results of this program, not MATLAB's.**

| Folder | Question |
|---|---|
| `elevation_limits/` | Does the Delta still save satellites at a minimum elevation of 10 or 30 degrees? (reviewer 3) |
| `global/` | What are the right numbers for the paper's Table 5, the constellations for global coverage? |
| `grid/` | Is the minimum of the grid the minimum? |
| `satellites_in_view/` | How many satellites does it take to keep two, three or four in view instead of one? |
| `paper_rule/` | What does the paper's search find when this program runs it? **Sampled: 310 of its 1138 designs have gaps** |

Throughout: circular two-body orbits about the Earth's own axis (`earth_frame = "equator_of_date"`), all longitudes, all
time; only `paper_rule/` uses the axes of the year 2000. The paper's region is 54°35' to 83°40' N.

## Three commands

**`walkersim synthesize grid`** goes through a grid, as in `data/sweeps/`. It wrote `delta_*deg/`, `star_*deg/`,
`grid/fine_inclination/` and `paper_rule/`. Their files are described in `data/sweeps/README.md`.

**`walkersim synthesize numerical`** is the main search. It leaves nothing between the steps either, and stops at the smallest
constellation and those with fewer planes. It wrote `satellites_in_view/`.

**`walkersim certify every-layout`** leaves nothing between the steps. It wrote the `.csv` files. For each number of
planes, satellites per plane and phasing it proves for *every* inclination that there is a gap, or finds the inclination
with the largest margin. A gap of 1° of depth at one inclination rules out the inclinations within about 1° of it, so some
ten checks settle a layout, and the search is faster than the grid. A Star has up to three open angles: the distance
between its planes, the shift from one plane to the next, and the inclination. A gap then rules out a box of angles, and
some hundred to ten thousand boxes settle a layout. The argument is in `src/walkersim/synthesis/smallest/lasting_gaps.py` and
`best_angles.py`. `--star` says which angles are open: `half-stagger`, `polar` or `near-polar`.

- With `--within-ranges` it keeps to the ranges of planes, satellites per plane and inclinations in the configuration.
- Without, it takes any number of planes, down to one satellite per plane, and any inclination.

### Columns

`X.csv` has one row per orbit height:

| Column | Meaning |
|---|---|
| `smallest_num_sats` | the fewest satellites that cover |
| `num_covering_layouts` | how many combinations of planes and phasing of that size cover at some inclination. `X_layouts.csv` lists each with its best inclination |
| `best_...` | the one with the largest margin. The margin (degrees at the Earth's centre) is proven, and at most about 0.001° (Delta) or 0.03° (Star) below the largest possible |
| `best_shift` | how much further along its orbit a satellite is than its neighbour in the plane before, as a share of the distance between two satellites of a plane |
| `num_smaller_layouts` | layouts with fewer satellites. Each has a gap at every angle, at this or a greater height |
| `num_layouts_searched_here`, `num_checks_here` | the work done at this height |

"Or a greater height" holds because a lower satellite stands lower in the sky. On the ellipsoid this fails only within 0.2°
of the zenith and the nadir, so for elevation limits up to 89.8°. The limits here are 10, 20 and 30°.

## `elevation_limits/`: the paper's region at 10, 20 and 30 degrees

500 to 1200 km in steps of 10 km.

| Files | What was searched |
|---|---|
| `smallest_star_*deg.csv` | half-stagger Stars: polar, co-rotating planes equally spaced at any distance from 0.01° to a closed seam, neighbours shifted by half a satellite spacing; any number of planes and satellites |
| `smallest_polar_star_20deg.csv` | the same with *any* shift between neighbours |
| `smallest_near_polar_star_20deg.csv` | with any shift and any inclination from 80 to 100° (a mirror image makes 90 to 100° the same as 80 to 90°). What a Star may choose, and why: `docs/baseline.md` |
| `delta_in_ranges_*deg.csv` | Deltas with 2 to 25 planes and 2 to 25 satellites per plane, as in the paper, at every inclination that can cover (below) |
| `every_delta_*deg.csv` | Deltas of any number of planes and any inclination |
| `delta_10deg/`, `delta_30deg/` | the grid search with the same ranges. For 20 degrees: `data/sweeps/regional_delta/` |
| `star_10deg/`, `star_30deg/` | the grid search for Stars, whose plane spacing comes from the exact street-of-coverage formula |

Why these ranges:

- **Inclination.** To see the region's northern edge, an orbit must reach the latitude 83.67° less a footprint radius.
  The footprint is largest from 1200 km: 24.3° for a limit of 10 degrees, 18.0° for 20 and 13.4° for 30, so nothing
  below 59°, 65° and 70° can cover. The ranges start there and end at 90°, because beyond it a Delta is the mirror image
  of one below. No answer touches them. The best inclinations are 71.9 to 80.3° (10 degrees), 72.6 to 81.9° (20) and
  75.3 to 82.8° (30), so the paper's 70 to 80° cuts off some. At 20 degrees that costs satellites at 660, 840 and 850
  km. The step is the paper's, 1/11 of a degree.
- **Planes and satellites per plane.** The paper's limits, so that the numbers compare with its own. The limit of 25
  planes is touched at 2 heights for 10 degrees, 5 for 20 and 6 for 30. So the counts in `delta_in_ranges_*` and in the
  grid searches are minima of their ranges only. `every_delta_*` has the true minima, and the figures use them. At 10
  degrees the best design has 2 planes, the lower limit, at 14 heights, but a single plane does no better.
- **Star.** The grid has 1 to 20 planes and 2 to 60 satellites per plane, wider than the preset `star`. No answer
  touches them.

## `global/`: Table 5

500, 700, 1000 and 1200 km, minimum elevation 20 degrees.

| Files | What was searched | Table 5 |
|---|---|---|
| `star.csv` | half-stagger Stars, 0 to 90° N, any planes and plane spacing | equal to the formula's Stars, which the table shows |
| `delta_to_80deg.csv` | Deltas, 0 to 90° N, up to 25 planes and 40 satellites per plane, inclination 70 to 80° as in the paper; not 500 km | |
| `delta_to_82deg.csv` | the same up to 82° | Delta |
| `delta_to_90deg.csv` | the same up to 90° | |
| `low_latitude_in_ranges.csv` | Deltas, 0 to 54.58° N, up to 25 planes, 30 to 80° | first half of the composite |
| `high_latitude_in_ranges.csv` | Deltas, 54.58 to 90° N, up to 25 planes, 70 to 82° | second half |
| `every_delta.csv`, `every_low_latitude.csv`, `every_high_latitude.csv` | the same three bands, any number of planes and any inclination | `--designs any-planes` |

- **Why 0 to 90° N is the whole globe.** Half an orbit later, every satellite is exactly opposite to where it was. A
  place that is covered at all times therefore has an opposite place that is, too. This holds for any set of circular
  orbits of one height, so for Delta, Star and each shell of a composite.
- **Why 82°.** From 500 km the footprint radius at the pole is 9.72°, so an orbit below 80.28° never sees the pole. The
  paper's 79° at 500 km cannot be global, whatever the number of satellites. Table 5 has one limit for all heights, 82°. With
  the paper's 80° only 1000 km changes, to 176 satellites. The low-latitude shells were searched to 80°; between 80 and 82°
  no smaller one covers (checked for this table, not stored).
- **Which limits are touched.** The Delta at 500 km and, to 82°, at 1000 km has its best inclination at the upper limit:
  more inclined ones are smaller still (`delta_to_90deg.csv`). At 500 km the low-latitude shell has 25 planes, the
  limit. `every_*.csv` has no limits.
- **What the check says about a composite.** The exact check takes one shell of equal orbits. Each shell is proven for
  its own band. The bands meet at 54.58°, which belongs to both, so together the shells cover the globe, however they
  drift against each other. Each count is the minimum for one shell on its own band, and the sum is not proven to be the
  minimum of a composite. If the shells drift freely, every latitude needs one shell that covers it alone, but this need not
  be the shell of its band: one could relieve the other on some latitudes. The division at 54.58° is the paper's choice.
  Other divisions were not searched.

## `grid/`: the paper's grid, finer

The paper's region at 20 degrees, 2 to 25 planes, 2 to 25 satellites per plane, 70 to 80° of inclination.

| Files | What was searched |
|---|---|
| `fine_inclination/` | the grid search at the table's four heights with a step of 0.01° instead of 0.0909° |
| `every_inclination.csv` | no steps at all, all 71 heights |

Half a step away from the best inclination, the margin has fallen by up to 0.95° per degree, typically by 0.5°. So a step
of 0.0909° can miss a design whose largest margin is below about 0.04°, and one of 0.01° a design below 0.005°.

## `satellites_in_view/`: more than one satellite at once

The paper's region at 20 degrees, from 1000 km: the smallest constellation that keeps at least two, three or four satellites in view of
every place at all times. Any number of planes and any inclination; Stars are half-stagger. The counts for one satellite are those of
`elevation_limits/`.

| In view | Any Delta | Its planes x satellites | Half-stagger Star | Smallest with the fewest planes |
|---|---|---|---|---|
| 1 | 56 | 4 x 14 | 64 | |
| 2 (`at_least_2/`) | 98 | 49 x 2 | 120 | 108 in 4 |
| 3 (`at_least_3/`) | 143 | 143 x 1 | 176 | 156 in 4 |
| 4 (`at_least_4/`) | 185 | 185 x 1 (margin only 0.0007°) | 231 | 208 in 4 |

`designs.csv` has the choice of satellites against planes for each kind, `answer.json` the smallest, `heights/` the same in full, and
`config.toml` the question. The argument for more than one satellite is in `docs/certificate.md`, "At least k satellites at once". The
simulations that the command also writes for each design are left out here.

## `paper_rule/`: the paper's sampled search

`configs/delta_sweep_coverage_threshold.toml` at all 71 heights: three stages with the paper's thresholds of coverage, users on up to 22
parallels, one start time, orbits in the axes of the year 2000. It gives the published number of satellites at 70 heights, and 120 instead of
110 at 640 km. `summary.json` has the stage counts that `docs/findings.md` (finding 10) compares with the paper's Table 3. The tables of every
candidate (`altitudes/*.h5`, 15 MB) are left out. The exact
check, in the same axes, finds a gap in 310 of the 1138 designs that the samples accepted, and in 24 of the 71 that are shown (a run that is not
stored). So these designs are not results.

## Narrow margins

**These are minima of the ideal model.** 0.001° of margin is 110 m on the ground. In the axes used here the Earth's axis
stands still, so a verdict does not depend on the date; the real axis moves by up to 0.0062° in a year against orbits that
keep their planes. A satellite 100 m lower, or a user 100 m above the ellipsoid, costs 0.001° (from 1200 km) to 0.0016° (from
500 km). The height of a real orbit varies by 7 km, which costs 0.07 to 0.10° (`docs/findings.md`, 9). Along its orbit, a
satellite has to keep its place to 120 m for 0.001°. So whether a count with a margin of a few thousandths is 1 satellite
too small for a real system is not a question that this model answers.

Counts that hang on less than 0.01° (the column `best_margin_deg` has the margin of every count):

| Files | Counts, with the margin in degrees |
|---|---|
| `global/`, composite at 500 km | the 176 of the high-latitude shell (0.0014), in the 476 and the 464; the 288 (0.0043), in the 464 |
| `global/every_delta.csv` | 216 at 700 km (0.0008) |
| `satellites_in_view/at_least_4/` | 185 at 1000 km (0.0007); 186 satellites in 31 planes have 0.0935 |
| `smallest_star_*` | 10°: 560 and 590 km (0.0001). 20°: 570 (0.0007), 720 (0.0004), 780, 960 km. 30°: 580, 740 (0.0010), 880 (0.0000), 1110, 1200 km |
| `every_delta_*` | 10°: 570, 590, 800, 950 km. 20°: 750 (0.0019), 880 km. 30°: 500 (0.0013), 530, 550, 630, 650, 670, 870 km |
| `delta_in_ranges_*` | 10°: 740 km. 20°: 890, 920, 1040 km (0.0006). 30°: 540, 770 (0.0002), 900, 910, 1010 km |

It goes the other way too: 114 satellites as a Star at 980 km and 30° (6 x 19) leave a hole of only 0.0003°, so the count there
is 119.

## How they were made

On 2026-12-31 with 1 to 3 processes on a shared four-core Intel Xeon at 2.10 GHz. The `wall_time_s` columns say how long
each height took. All together took about two hours, most of it for the Stars at 30 degrees and the global
constellations. From the root of the repository:

    export OPENBLAS_NUM_THREADS=1      # each process then uses one processor
    E=data/reviewer_experiments
    every() { walkersim certify every-layout "$@" --threads 3; }

    for limit in 10 30; do
        walkersim synthesize grid $E/elevation_limits/star_${limit}deg/config.toml --threads 3 --output runs/star_${limit}deg
        walkersim synthesize grid $E/elevation_limits/delta_${limit}deg/config.toml --threads 3 --output runs/delta_${limit}deg
        every $E/elevation_limits/star_${limit}deg/config.toml --output runs/smallest_star_${limit}deg.csv
        every $E/elevation_limits/delta_${limit}deg/config.toml --output runs/every_delta_${limit}deg.csv
        every $E/elevation_limits/delta_${limit}deg/config.toml --within-ranges --output runs/delta_in_ranges_${limit}deg.csv
    done
    every star --output runs/smallest_star_20deg.csv
    every star --star polar --output runs/smallest_polar_star_20deg.csv
    every star --star near-polar --output runs/smallest_near_polar_star_20deg.csv
    every regional_delta --output runs/every_delta_20deg.csv
    every $E/elevation_limits/delta_20deg.toml --within-ranges --output runs/delta_in_ranges_20deg.csv

    every $E/global/star.toml --output runs/star.csv
    for limit in 80 82 90; do
        every $E/global/delta_to_${limit}deg.toml --within-ranges --output runs/delta_to_${limit}deg.csv
    done
    every $E/global/delta_to_90deg.toml --output runs/every_delta.csv
    for band in low high; do
        every $E/global/${band}_latitude.toml --within-ranges --output runs/${band}_latitude_in_ranges.csv
        every $E/global/${band}_latitude.toml --output runs/every_${band}_latitude.csv
    done

    walkersim synthesize grid $E/grid/fine_inclination/config.toml --threads 3 --output runs/fine_inclination
    every regional_delta --within-ranges --output runs/every_inclination.csv

    walkersim synthesize grid configs/delta_sweep_coverage_threshold.toml --threads 2 --output runs/paper_rule      # 11 minutes

    for number in 2 3 4; do            # two minutes on one processor
        walkersim synthesize numerical $E/satellites_in_view/at_least_$number/config.toml --threads 1 --output runs/at_least_$number
    done

A search that was stopped continues when the same command is given again. It refuses a file that was made with other
settings, or that it did not make: `X.settings.json` beside `X.csv` says how a file was made. The figures and tables:

    walkersim figure elevation-limits
    walkersim figure saving-vs-footprint
    walkersim figure table-elevation-limits
    walkersim figure table-global-constellations                       # corrected; --designs any-planes, --designs paper

A table prints each design with its phasing and with as many decimals of the inclination as it needs to cover. The comment
lines at its top have the margin of each design as printed.

## How sure is it?

- The search over every layout and the grid search are two programs that share the exact check. Where their ranges are
  equal, they agree at all heights but those where a smaller design lies between two inclinations of the grid.
- The search over all angles was changed on the same day, from one open angle to three. The new one gives
  `every_delta_20deg.csv` and `smallest_star_20deg.csv` again: the same counts, layouts and best designs at all 71 heights.
  Its bound, how long a gap lasts while the angles change, was compared with a referee's separate geometry in 240 000
  random changes, half of them to the corners of a box: no violation.
- The two new files of Stars: the angles of a design are rounded to few decimals and then proven, so a design covers as it
  is written. All 71 best near-polar Stars were looked at with the referee's code, 60 000 random places and times each and
  a descent from the worst 100: no gap. A search with the same code for smaller Stars, at six heights, found none.
  `tests/certification/test_smallest_stars.py` repeats the first check with code of its own for 22 stored Stars, 11 of the
  near-polar and 11 of the polar file.
- **Not every row of the near-polar file can be made again by its command.** The heights from 1200 to 680 km ran on
  earlier commits of the same search, and their angles were rounded and proven again afterwards; their `num_checks_here`
  and `wall_time_s` are those of the earlier code (1200 km: 114 098 checks stored, 127 212 with the present code). A fifth
  referee ran eight heights again with the present code (1200, 1060, 1050, 960, 810, 720, 660, 630 km): the same counts
  and covering layouts, seven designs identical, and at 1060 km a design with a margin 0.005° larger than the stored one.
  It also decided all 1106 layout and height cases with a branch and bound of its own: no disagreement.
- At 500, 700, 1000 and 1200 km, Stars with inclinations from 0 to 80° were searched as well: none with fewer satellites
  covers. That search is not stored and cannot be repeated from the repository; the fifth referee's own program found
  none at any of the 71 heights (878 layouts, none covering).
- The best designs of the other files were also checked with separate code (own orbits, ellipsoid and elevation; random places and times,
  and a descent from the worst of them): all 27 in `global/` and 28 regional ones, at 10, 20 and 30 degrees, cover. Of 3
  100 smaller layouts at random inclinations, each had a gap. That code is not stored.
- `tests/certification/test_reviewer_experiments.py` checks designs of each file again and compares the files.
