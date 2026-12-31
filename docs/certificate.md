# How far the optimality claim holds

For the author, to use in the answer to the reviewers. The paper says "every reported result is
guaranteed to be the global minimum of the discretised parameter space, to within the stated confidence of the coverage
test". That has two halves: (i) no smaller design covers the region, and (ii) the reported design does. Every number below is in
`data/certificate/`; the command that makes each file is in the README there.

## Result

1. **There is now a proven minimum at all 71 orbit heights**, with nothing sampled. Every smaller design of the grid
   (341 325 at 500 km) has a gap, which the simulation confirms at its place and time; the reported design has none.
2. **The published table is not that minimum everywhere.** 38 of the paper's 71 Walker Deltas have gaps in the paper's own
   axes. The satellite count changes at 17 heights, by up to 10. At the table's heights only 700 km changes: 100, not 96.
3. **More time steps would not have found this.** More than half of the gaps lie between the rows of the user grid, where no time
   step can see them. The 99 % confidence does not apply to them.
4. **The comparison weakens.** Against the published Star baseline the Delta needs from 5 % more to 19 % fewer
   satellites (published: 3 % more to 19 % fewer), 6 % fewer on average. Against the smallest Star that covers, which is
   the fair comparison (`docs/baseline.md`), it needs from 8 % more to 13 % fewer, and saves nothing at 32 of 71 heights.
5. **Reviewer 1 is right about the Walker Star.** Counts below the street-of-coverage formula are real designs, not
   false acceptances, at 14 of 71 heights, among them 48 satellites at 1200 km.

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

One design takes 0.02 to 1 s, so the whole search was repeated with the exact check: 695 160 Walker Deltas were decided
in 11 minutes on three threads. A Delta with a gap at one height has one at every lower height (now provable: seen from
the ground, a lower satellite on the same line from the Earth's centre stands lower), so it is checked once.

## Counts

Two choices of axes matter. The new version gives the orbits about the **Earth's own axis**, the usual meaning of a
Walker constellation (decision D39). The published paper's toolbox read them in the **axes of the year 2000**, against
which the Earth's axis is tilted by 0.14° today. The heights of the paper's comparison table, satellites:

| Height (km) | Delta, paper | Delta, proven | The paper's design (axes of 2000) | Best design | Its margin | Star, paper | Star, proven |
|---|---|---|---|---|---|---|---|
| 500 | 161 | 161 | has a gap, 0.087° | 23 x 7, F 16, 77.45° | 0.007° | 168 | 168 |
| 700 | 96 | **100** | has a gap, 0.078° | 20 x 5, F 14, 78.82° | 0.051° | 102 | 102 |
| 1000 | 56 | 56 | covers, margin 0.155° | 4 x 14, F 2, 76.91° | 0.193° | 65 | 64 |
| 1200 | 42 | 42 | covers, margin 0.020° | 7 x 6, F 2, 72.55° | 0.302° | 52 | 48 |

"Proven" is about the Earth's own axis; the Deltas are the same in the axes of 2000, the 1200 km Star is then 52. The best
design is the one with the largest margin among those of the smallest size. The Star has its planes spaced by the exact
formula; with free spacing it can be smaller still.

All heights where the paper's Delta count changes (paper → Earth's own axis; in brackets the axes of 2000 if different):

| | | | | |
|---|---|---|---|---|
| 560: 144 → 147 | 570: 140 → 144 | 580: 132 → 138 (140) | 640: 110 → 119 (120) | 650: 110 → 119 |
| 660: 110 → 119 | 680: 100 → 110 | 690: 100 → 108 | 700: 96 → 100 | 750: 90 → 92 |
| 850: 75 → 76 | 890: 68 → 72 (75) | 920: 68 → 64 (68) | 980: 56 → 60 (64) | 1060: 50 → 54 |
| 1150: 42 → 48 | 1160: 42 → 46 (48) | 590: 132 (133) | 840: 76 (80) | 1170: 42 (46) |

**Verdict on the paper as published** (axes of 2000): 33 of its 71 designs cover, 38 have a gap. At 19 heights no design of
its size covers. At 19 more the size is right but the listed inclination or layout is not. About the Earth's own axis, 36
of the 71 cover. The port's sampled search has too few satellites at 22 heights, and a gap in the design it shows at 29.

All 71 heights are in `corrected_counts.csv`, all verdicts on the designs of the paper and the stored sweeps in
`designs.csv`.

## Why the sampled test accepted designs with gaps

The formula gives a gap of area share f_A and time share f_T the probability 1 - (1 - f_A f_T)^N to be found, if the N
samples are independent. Reviewer 3: "The authors should validate this assumption through repeated simulations with
known coverage gaps". Three experiments:

- **The paper's own designs.** The 38 with gaps were run through stage 3 from 100 start times each. The
  formula expects at least 99 % to be rejected for 17 of them; on average 11 % were, and 11 of the 17 never. For 20
  of the 38, no row of users lies at the latitudes of the gap: these were rejected in 0 of 2 000 runs.
- **Planted gaps.** The minimum elevation of a proven 1200 km design was raised until gaps with f_A f_T = 1.0e-6
  opened. The formula says 98.9 % are found; stage 3 found 0 of 100. In a 1000 km design it found 97 of 100, because a
  row of users happens to lie at the right latitude.
- **Planted caps without satellites** (10 000 each, f_A f_T = 1e-6, so 99 % expected). Area 0.1 % and time 0.1 %, the
  case in the paper's words: 89 % if the gap comes and goes, 100 % if it is one long gap. Area 0.01 %, time 1 %: 47 % and
  20 %. Area 1 %, time 0.01 %: 19 % and 22 %.

The reason is the user grid. Stage 3 has 2 146 users on only 22 latitudes, 1.4° apart. The gaps of a Walker design
return at the same latitude at every pass; they are 0.1° to 1° high. If no row lies in that band, no number of time
steps finds them. For the same reason time does not make up for area: a gap of 0.1 % of the time is met by 2 of the
2 147 time steps on average, and by none in 12 % of the runs.

## Finer sampling, as asked

Reviewer 1's first option (f_A = f_T = 1e-4) and reviewer 3's "more ground-based points and shorter simulation time
steps", by simulation: 21 460 users by 21 460 time steps, 100 times the samples of stage 3 (`strict.csv`, 127 runs).

- **All 71 designs of the paper**, 660 s steps over 164 days: 32 of the 38 designs with a gap were caught, with 2 to 21 478
  uncovered samples. Six slipped through, all with small gaps (540, 620, 850, 970, 1050, 1170 km; at most 0.027°). None of the 33 designs that the exact check passes had an uncovered sample.
- **The table heights**, from three start times and with 10 s steps over 60 hours: the designs at 500 and 700 km fail every
  time (about 300 and 140 uncovered samples), those at 1000 and 1200 km and the proven designs never.
- **Finer sampling can still miss a gap.** The same 96 satellites at 700 km, about the Earth's own axis, have a gap of
  0.078° in 1 % of the time, at a place the simulation confirms. Three runs of 460 million samples, and a fourth with 10 s
  steps, saw nothing: the gap is always between two of the 70 rows of users. Only the exact check settles this.

## Smaller designs that were rejected

A rejection is one uncovered place at one time, so it is certain, and the start time cannot change it. Re-running the
search at the four table heights rejected 341 325, 190 365, 93 795 and 53 613
smaller candidates (500, 700, 1000, 1200 km), all but 4, 99, 4 and 10 of them in stage 1 and none in stage 3. 300 of
the stage 1 rejections per height, and all later ones, were run again from 20 other start times. None passed once.

## What to write

> The region is a latitude band and the orbits are circular, so coverage for all time depends on one angle, the phase
> of the constellation. We therefore decide coverage exactly: a branch-and-bound search over latitude, longitude and
> phase gives the smallest margin of each design with a proven error bound. Every smaller design of the search space
> has a coverage gap, confirmed by simulation, and every reported design covers the band at all times under
> two-body motion. The reported counts are thus the global minimum of the discretised search space, without a
> statistical qualification.

This is true for the proven counts, not for the paper's present table.

## What cannot be claimed

- **Other motion.** The proof holds for circular two-body orbits of equal height. Real orbits vary in height by several
  km (`docs/findings.md`, 6b). A satellite 7 km lower loses 0.08 to 0.10° of footprint radius, more than the margin of
  many of these designs. The counts are minima of the model, not of a flying system, which needs a reserve.
- **Finer grids.** Between the grid's inclinations (0.09° apart), or outside its ranges, a smaller design may exist.
- **Longitude boxes.** The minimum is for the full band.
- **A connection to the ground.** The check asks for a satellite in view of every user. With ground stations or
  inter-satellite links as a requirement (`[backhaul]`) it does not apply, and coverage can only be sampled (D45).
- **Time.** "All time" is time in the model. The real Earth's axis moves by 0.006° a year against the orbits. About its own
  axis, all best designs but one have a larger margin (920 km: 0.003°). In the axes of 2000 "covers" includes one year from
  1 June 2025; two of the paper's designs (600 and 960 km) are proven for the start date only.
- **Rounding.** The check uses double precision, not interval arithmetic: rounding is about 1e-12°, the smallest margin
  0.003°.
- "4.6 million pseudo-independent samples give 99 % confidence" should be deleted, not repaired.
