# How far the optimality claim holds

For the author, to use in the answer to the reviewers. The paper says every reported result is "the global
minimum of the discretised parameter space up to the stated statistical confidence of the coverage". That has two
halves: (i) no smaller design covers the region, and (ii) the reported design does. Every number below is in
`data/certificate/`; the command that makes each file is in the README there.

## Result

1. **Half (i) holds.** At all 71 orbit heights every smaller design of the grid has a gap. At 500 km that is
   341 325 designs. The simulation confirms each gap at its place and time.
2. **Half (ii) does not hold everywhere.** 38 of the paper's 71 Walker Deltas have gaps. At 19 heights no design
   of the paper's size covers, and the true minimum is 1 to 10 satellites higher. At the other 52 heights the
   paper's number of satellites is right, but at 19 of them the listed inclination or layout must change.
3. **More time steps would not have found this.** Most of the gaps lie between the rows of the user grid, where no time
   step can see them. The 99 % confidence does not apply to them.
4. **The conclusions survive.** Walker Delta needs from 5 % more to 19 % fewer satellites than the paper's
   Walker Star baseline (the paper says 3 % more to 19 % fewer).
5. **Reviewer 1 is right about the Walker Star.** Counts below the street-of-coverage formula are real designs, not
   false acceptances, at 11 of 71 heights.

## The exact check

Reviewer 1 asks for "a stricter test, for instance f_A = f_T = 1E-4 or the largest uncovered cap in the band at each
time step". The second option can be done exactly, for all time.

- **All time is one angle.** The satellites move on circles at one rate, so the constellation is described by its
  phase, and it repeats after one satellite spacing. The region that is simulated is a full latitude band, which looks
  the same however far the Earth has turned. Covering at all phases from 0 to 360°/S is covering for ever, from any
  start time. (Reviewer 1 makes the same point under "Zonal, not regional". The 73°W to 33°E box in the text has the
  same answer in the long run, because the Earth's turn brings every gap of the band over it, unless the ground
  track repeats.)
- **The margin.** For a point and a phase: the footprint radius minus the angle to the nearest satellite. A negative
  margin is the radius of the uncovered cap. On the WGS84 ellipsoid, the elevation rule of the simulation is used.
- **The proof.** The margin changes by at most 1.02° per degree that the point or the satellites move. So a margin
  at the middle of a box of latitude, longitude and phase bounds the whole box. Boxes that could still hold a gap are
  halved until none is left, or a gap is found. Nothing is sampled. The derivation is in
  `src/walkersim/certification/margin.py`.
- **Tested** against dense grids of users with separate code on 300 random constellations, zones and times: the grid
  never found a lower elevation than the check, beyond the 0.0002° at which the check stops.

One design takes 0.02 to 1 s, so the whole search was repeated with the exact check: 700 117 Walker Deltas were decided
in 16 minutes on three threads. A Delta with a gap at one height has one at every lower height (now provable: seen from
the ground, a lower satellite on the same line from the Earth's centre stands lower), so it is checked once.

## Counts

Heights of the paper's comparison table. "Margin" belongs to the best design of the exact size.

| Height (km) | Star, paper | Star, exact | Delta, paper | Delta, exact | The paper's Delta | Best design | Margin |
|---|---|---|---|---|---|---|---|
| 500 | 168 | 168 | 161 | 161 | has a gap | 23 x 7, F 16, 77.45° | 0.007° |
| 700 | 102 | 102 | 96 | **100** | has a gap | 20 x 5, F 14, 78.82° | 0.050° |
| 1000 | 65 | 64 | 56 | 56 | covers, 0.155° | 4 x 14, F 2, 76.82° | 0.171° |
| 1200 | 52 | 52 | 42 | 42 | covers, 0.020° | 7 x 6, F 2, 72.45° | 0.289° |

The 19 heights where the paper's count changes (paper → exact):

| | | | | |
|---|---|---|---|---|
| 560: 144 → 147 | 570: 140 → 144 | 580: 132 → 140 (138) | 590: 132 → 133 (132) | 640: 110 → 120 (119) |
| 650: 110 → 119 | 660: 110 → 119 | 680: 100 → 110 | 690: 100 → 108 | 700: 96 → 100 |
| 750: 90 → 92 | 840: 76 → 80 (76) | 850: 75 → 76 | 890: 68 → 75 (72) | 980: 56 → 64 (60) |
| 1060: 50 → 54 | 1150: 42 → 48 | 1160: 42 → 48 (46) | 1170: 42 → 46 (42) | |

In brackets: the count with the orbits about the Earth's own axis, where it differs. There, 920 km also changes, from 68
to 64. The port's sampled search, which rejects at the first gap from three start times, still has too few satellites at
16 of these heights.

All 71 heights are in `corrected_counts.csv`, all verdicts on the designs of the paper and of the stored sweeps in `designs.csv`.

**Which axes.** The paper's toolbox reads the orbits in the axes of the year 2000, against which the Earth's axis is
tilted by 0.14° today. All verdicts here use these axes, because they are the paper's, unless something else is said.
For the new version the Earth's own axis is the better choice (decision D39): it is the usual meaning of a Walker
constellation, and the proof then holds for all time, not for one year. With it, the paper's count changes at 17
heights, Walker Delta needs from 5 % more to 19 % fewer satellites than the formula, and Walker Star needs 48 at 1200 km,
reviewer 1's number, by a margin of 0.03°. In the axes of 2000 that Star has a gap 0.002° deep.

## Why the sampled test accepted designs with gaps

The formula gives a gap of area share f_A and time share f_T the probability 1 - (1 - f_A f_T)^N to be found, if the N
samples are independent. Reviewer 3: "The authors should validate this assumption through repeated simulations with
known coverage gaps". Three experiments:

- **The paper's own designs.** The 38 with gaps were run through stage 3 from 100 start times each. The
  formula expects at least 99 % to be rejected for 17 of them; on average 12 % were, and 11 of the 17 never. For 20
  of the 38, no row of users lies at the latitudes of the gap: these were rejected in 0 of 2 000 runs.
- **Planted gaps.** The minimum elevation of a proven 1200 km design was raised until gaps with f_A f_T = 1.0e-6
  opened. The formula says 98.9 % are found; stage 3 found 0 of 100. In a 1000 km design it found 100 of 100, because a
  row of users happens to lie at the right latitude.
- **Planted caps without satellites** (10 000 each, f_A f_T = 1e-6, so 99 % expected). Area 0.1 % and time 0.1 %, the
  case in the paper's words: 89 % if the gap comes and goes, 100 % if it is one long gap. Area 0.01 %, time 1 %: 47 % and
  19 %. Area 1 %, time 0.01 %: 19 % and 22 %.

The reason is the user grid. Stage 3 has 2 146 users on only 22 latitudes, 1.4° apart. The gaps of a Walker design
return at the same latitude at every pass; they are 0.1° to 1° high. If no row lies in that band, no number of time
steps finds them. For the same reason time does not make up for area: a gap of 0.1 % of the time is met by 2 of the
2 147 time steps on average, and by none in 12 % of the runs.

## Finer sampling, as asked

@STRICT@

## Smaller designs that were rejected

A rejection is one uncovered place at one time, so it is certain, and the start time cannot change it. Re-running the
search at the four table heights rejected 341 325, 190 365, 93 795 and 53 613
smaller candidates (500, 700, 1000, 1200 km), all but 4, 92, 2 and 7 of them in stage 1 and none in stage 3. 300 of
the stage 1 rejections per height, and all later ones, were run again from 20 other start times. None passed once.

## What to write

> The region is a latitude band and the orbits are circular, so coverage for all time depends on one angle, the phase
> of the constellation. We therefore decide coverage exactly: a branch-and-bound search over latitude, longitude and
> phase gives the smallest margin of each design with a proven error bound. Every smaller design of the search space
> has a coverage gap, whose place and time we list, and every reported design covers the band at all times under
> two-body motion. The reported counts are thus the global minimum of the discretised search space, without a
> statistical qualification.

This is true for the counts in the column "exact", not for the paper's present table.

## What cannot be claimed

- **Other motion.** The proof holds for circular two-body orbits of equal height. Real orbits vary in height by several
  km (`docs/findings.md`, 6b). A satellite 7 km lower loses 0.08 to 0.10° of footprint radius, more than the margin of
  many of these designs. The counts are minima of the model, not of a flying system, which needs a reserve.
- **Finer grids.** Between the grid's inclinations (0.09° apart), or outside its ranges, a smaller design may exist.
- **Longitude boxes.** The minimum is for the full band.
- **Time.** The Earth's axis moves by 0.006° a year against the orbits' axes. "Covers" includes one year from 1 June
  2025; 4 of the 71 best designs (500, 600, 610 and 720 km, margins below 0.007°) are proven for the start date only.
- **Rounding.** The check uses double precision, not interval arithmetic: rounding is about 1e-12°, the smallest margin
  0.004°.
- "4.6 million pseudo-independent samples give 99 % confidence" should be deleted, not repaired.
