# How far the optimality claim holds

For the author, to use in the answer to the reviewers. The paper says "every reported result is
guaranteed to be the global minimum of the discretised parameter space, to within the stated confidence of the coverage
test". That has two halves: (i) no smaller design covers the region, and (ii) the reported design does. Every number below is in
`data/certificate/`; the command that makes each file is in the README there.

## Result

1. **There is now a proven minimum at all 71 orbit heights**, with nothing sampled. Every smaller Walker Delta of the paper's grid
   (341 325 at 500 km) has a gap, confirmed by simulation at this or a greater height; the reported design has none.
2. **The published table is not that minimum everywhere.** 38 of the paper's 71 Walker Deltas have gaps in the paper's own
   axes on 1 June 2025, its reference date. The satellite count changes at 17 heights, by up to 10. At the table's heights only 700 km changes: 100, not 96.
3. **More time steps would not have found this.** More than half of the gaps lie between the rows of the user grid, where no time
   step can see them. The 99 % confidence does not apply to them.
4. **The comparison weakens.** Against the published Star baseline the Delta needs from 5 % more to 19 % fewer
   satellites (published: 3 % more to 19 % fewer), 6 % fewer on average. Against the smallest half-stagger
   Star (polar, any plane spacing; `docs/baseline.md`), it needs from 8 % more to 13 % fewer, and saves nothing at 32 of 71 heights.
5. **Reviewer 1 is right about the Walker Star.** Counts below the street-of-coverage formula are real designs, not
   false acceptances, at 14 of 71 heights, among them 48 satellites at 1200 km.

## The exact check

Reviewer 1 asks for "a stricter test, for instance f_A = f_T = 1E-4 or the largest uncovered cap in the band at each
time step". The second option can be done exactly, for all time.

- **All time is one angle.** The satellites move on circles at one rate, so the constellation is described by its
  phase, and it repeats after one satellite spacing. The region that is simulated is a full latitude band, which looks
  the same however far the Earth has turned. Covering at all phases from 0 to 360°/S is covering for ever, from any
  start time. (Reviewer 1 makes the same point under "Zonal, not regional". The 73°W to 33°E box in the text has the
  same answer in the long run, because the Earth's turn brings every gap of the band over it. If the ground track
  repeats, that is so for every box at least as wide as the distance between neighbouring crossings of the equator, 24
  to 30° of longitude on tracks of 12 to 15 turns a day, and this box is 107° wide. For a narrower one it is not:
  `docs/regional_designs.md`.)
- **The margin.** For a point and a phase: the footprint radius minus the angle to the nearest satellite. A negative
  margin is about the radius of the uncovered cap (exactly so on a sphere). Its sign is exact on the WGS84 ellipsoid too:
  it is the elevation rule of the simulation.
- **The proof.** The margin changes by at most 1.02° per degree that the point or the satellites move. So a margin
  at the middle of a box of latitude, longitude and phase bounds the whole box. Boxes that could still hold a gap are
  halved until none is left, or a gap is found. Nothing is sampled. The derivation is in
  `src/walkersim/exact_coverage/margin.py`.
- **Tested** against dense grids of users with separate code on 300 random constellations, zones and times: the grid
  never found a lower elevation than the check, beyond the 0.0002° at which the check stops.

One design takes 0.02 to 1 s, so the whole search was repeated with the exact check: 696 303 Walker Deltas were decided
in 11 minutes on three threads: 695 160 with a gap, 1 143 that cover. A Delta with a gap at one height has one at every
lower height, so it is checked once: seen from the ground, a lower satellite on the same line from the Earth's centre
stands lower. (On the ellipsoid this can fail within 0.2° of the zenith or the nadir, so the search may rely on it for
elevation limits up to 89.8°, and the main search refuses a higher one for several heights. The limits used are 10, 20 and 30°.) At 500
and 1000 km, for example, all smaller designs had already failed at a greater height.

## What the main search proves

`walkersim synthesize numerical` (`src/walkersim/synthesis/smallest/`) has no grid. What it says rests on these steps:

1. **Too few satellites.** Every latitude must have a satellite in view on average, so N satellites that are each in view for a
   share p of the time need N p >= 1. The largest p over all inclinations gives a size below which nothing covers
   (`size_bound.py`). It lies between 64 and 77 % of the smallest size at the 71 heights of the paper's region.
2. **Every larger size**, one after the other, in every number of planes and every phasing. For each such layout one of two things
   is shown: a design that covers, by the exact check above, or a gap at *every* inclination (for a Star, at every distance
   between planes). The second needs only a few gaps: one of depth m at some inclination is a gap at every inclination nearer than m
   divided by the proven rate (`lasting_gaps.py`). Most layouts are far too small, and gaps that the simulation has seen at a few places settle them
   (`quick_look.py`).
3. **Fewer planes.** After the first design that covers, only layouts with fewer planes are left to search, up to twice the smallest
   size. With both kinds that is twice the smaller of their two smallest sizes, and the table ends at the size up to which both were searched,
   so every line is compared with both. **What the table claims:** each line is the fewest satellites, of all constellations searched, for its
   number of planes or fewer, and no line is missing up to the size that is printed below the table. If the search was stopped, a line only
   says that the design covers. "With 2 planes none of those searched covers" is proven for any number of
   satellites: with 720 in each plane and a slightly lower minimum elevation there is still a gap at every choice of angles
   (`size_bound.py`).
4. **The design as printed.** The angles are rounded to a few decimals first and proven afterwards.

**A layout that is too close to call** is neither a gap nor a design. Among the layouts smaller than the smallest design, the search goes
on after it; among those with fewer planes, it gives up that number of planes there. The result then says so, in what is printed and
in the files: "N satellites are enough; whether fewer are could not be decided", with the layouts, and never "the smallest"; a line that such a layout
could replace counts as undecided. If nothing is found, it says how many layouts could not be decided. `answer.json` has one of six words for
the number: `the smallest`, `enough, fewer undecided`, `smallest so far` (an orbit height or a kind is still to be searched), `none found`,
`none found, some undecided` and `none so far`.

As a check of the program, one design drawn from each layout that is ruled out goes through the exact check, which has to find a gap. If it
comes to no decision within its limit, or meets only a gap that rounding could close, the layout stays ruled out, because the proof is step 2 and
not this control. `--verbose` then prints the latitude and the elevation at which the simulation sees the gap. If the control finds that the design covers, the search ends
without an answer.

The margin of a design is proven; that no
other angles have a larger one is not (`walkersim certify every-layout` proves that, too).

What is searched: Walker Deltas, and polar Walker Stars whose neighbouring planes are shifted by half a satellite spacing. A Star with
another shift or inclination can be smaller at a few heights (`docs/baseline.md`); `certify every-layout --star near-polar`
searches those, at a hundred times the cost.

## What the search for the best elevation proves

`walkersim synthesize best-elevation` (`src/walkersim/synthesis/best_elevation/`) asks the main search the other way round: at most N
satellites are given, and the minimum elevation is the unknown. Its answer has two sides, for example for the paper's region from
1000 km with 56 satellites:

1. **This design guarantees 20.39 degrees.** Every place of the band always has a satellite at least that high. It is the verdict of the
   exact check of that design at a minimum elevation of 20.39 degrees, with the angles as printed.
2. **None guarantees 20.40 degrees**: no Walker Delta with at most 56 satellites, whatever its planes, phasing and inclination, and no
   polar half-stagger Star, whatever the distance between its planes. The family is that of the main search, with the limits that a
   person has set.

The second side rests on one fact beyond the main search: the orbits do not depend on the minimum elevation, so a design with a gap at
one elevation has the same gap, at the same place and time, at every higher one. The steps:

- Every layout is asked whether it covers one hundredth of a degree above the best design so far. A no is the main search's proof of a
  gap at every choice of the open angles, at that elevation. The best only rises, so the no also holds one hundredth above the final
  answer.
- A yes gives a design. Its margin says how high its lowest satellite stands, and the exact check is made again at that elevation,
  rounded down to a hundredth. Then the same layout is asked again, until it says no.
- Sizes below the bound of `size_bound.py`, taken at the elevation asked, are not looked at. The bound is a count of satellites in view
  on average, which only falls when the limit rises.
- Layouts come with the fewest planes first. So the same two sides hold for each line of the table, among all with as few planes. Where a
  question with some number of planes stayed undecided, its second side is raised, also if no design with so many planes was found and the
  table has no line for it. Then a sentence below the table names that number of planes and the raised elevation.
- **Undecided.** If the main search cannot settle a layout at one elevation, it is asked at 0.01, 0.02, 0.04 ... degrees more, until it
  says no. The second side then names that elevation, for this and all later layouts. The later ones are not asked about what lies
  between, so the answer says that it is open, and not that each was undecided there. This happens where all worst places of a design are equally bad: a ring right above the equator, over 0 to 5.5 degrees,
  has 33.02 and 33.04.

Not used are the main search's conclusions from one orbit height to a lower one and from planes of ever more satellites. The answer is an
elevation, seen from the ground; the margins of the other sections are angles at the Earth's centre, about half as large at 20 degrees.

**Tested by the worker who wrote it:**

- *Brute force* that shares no code with the check (`tests/exact_coverage/several_satellites.py`): 44 random bands, 3000 to 20 000 km, 5 to
  10 satellites, 1 to 3 in view. None of the 60 designs has a place with a lower satellite than stated, and none of the 98 716 Deltas at
  steps of 2 degrees of inclination does better than the second side; 575 of them were close enough to need a search for their worst place.
- *The main search itself*, asked from the outside at both sides: 94 random questions (Deltas and Stars, 600 to 8000 km, up to 49
  satellites, 1 to 3 in view, some with a limit of planes), 165 lines of tables, no disagreement. Two of them had an undecided gap of 0.02
  degrees.

**What a "no" is about.** "None" always means none of those searched, and the sentence names each limit that was set: the number of satellites,
of planes, the inclinations, the kind (`smallest/those_searched.py`). With at most 3 planes, none with exactly 97 satellites keeps a satellite above
the horizon over the paper's region from 1000 km. In 97 planes, 97 satellites keep 27 degrees there.

**Refereed** by the eighth referee ("Independent check"): no elevation and no "none reaches" was wrong. As in the main search, everything holds for
circular orbits of equal height. The Earth's irregular field takes a well-kept orbit about 7 km below its circle at its lowest point, at every orbit height, and one that is left alone about twice as far (15 km after some weeks from a circle at 1000 km). What that costs depends on the
orbit height and on the elevation e: (R / r) cos e / d for each metre, with the slant range d (`smallest/lower_orbits.py` has the
derivation). If all satellites fly 7 km lower, 20 degrees become 0.36 degrees less at 400 km, 0.29 at 500, 0.15 at 1000, 0.13 at 1200 and 0.08 at 2000
km. The largest loss is 0.49 degrees at 400 km and 0.09 at 2000, both near 40 degrees. The answer states it for its own design. It is the size of the effect
and not a bound, because real satellites are not all equally much lower, nor exactly in their places.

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

"Proven" is about the Earth's own axis. In the axes of 2000 the Deltas are the same, 161 at 500 km for the start date only
(see below). The Star is the smallest with its planes spaced by the exact formula. In the axes of 2000 that Star has 52 satellites at
1200 km, because the 48 have a gap of 0.015° there: they have only 0.017° to spare about the Earth's own axis. With the planes 45.5° apart
instead of 48.57° the same 4 x 12 satellites cover in both axes, with 0.589° to spare about the Earth's own and 0.521° in those of 2000, which
is enough for the whole year. At other heights free spacing makes the Star smaller still (`docs/baseline.md`). The best design is the one with
the largest margin among those of the smallest size.

All heights where the paper's Delta count changes (paper → Earth's own axis; in brackets the axes of 2000 if different):

| | | | | |
|---|---|---|---|---|
| 560: 144 → 147 | 570: 140 → 144 | 580: 132 → 138 (140) | 640: 110 → 119 (120) | 650: 110 → 119 |
| 660: 110 → 119 | 680: 100 → 110 | 690: 100 → 108 | 700: 96 → 100 | 750: 90 → 92 |
| 850: 75 → 76 | 890: 68 → 72 (75) | 920: 68 → 64 (68) | 980: 56 → 60 (64) | 1060: 50 → 54 |
| 1150: 42 → 48 | 1160: 42 → 46 (48) | 590: 132 (133) | 840: 76 (80) | 1170: 42 (46) |

**Verdict on the paper as published** (axes of 2000, on 1 June 2025): 33 of its 71 designs cover, 38 have a gap. At 19
heights no design of its size covers. At 19 more the size is right but the listed inclination or layout is not. About the
Earth's own axis, 36 of the 71 cover. The port's sampled search had too few satellites at 22 heights, and a gap in the
design it showed at 29. The port's search now decides every design with this check, and its stored sweeps (`data/sweeps/`)
equal the proven counts at all 71 heights. The sampled ones are in the git history, last in commit a1999882, and so are the verdicts
on them (`data/certificate/designs.csv` of that commit).

**Numbers in the axes of 2000 belong to that date**, because the Earth's axis moves in them, by up to 0.006° in the year
after it.

- A design with a margin above 0.0062° covers for the whole year. 43 of the 1 181 smallest covering designs have less. At
  500 (161), 600 (130), 610 (120) and 720 km (92) this holds for every design of that size, so these four counts are proven
  for the start date only. So are two of the paper's 33 covering designs (600 and 960 km).
- Likewise, a gap shallower than 0.0062° could close within the year. Four of the 38 are: 540, 620, 1050 and 1170 km (0.0004,
  0.0012, 0.0052 and 0.0038°). Checked again every 30 days for a year, all four stay gaps. Two years earlier the 1050 km
  design covers, by 0.0004°. These runs are not stored; the README in `data/certificate/` has the lines that make them again.

All 71 heights are in `corrected_counts.csv`, all verdicts on the designs of the paper and the stored exact
sweeps in `designs.csv`.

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
return at the same latitude at every pass. Those of the 38 designs lie in one to seven bands of latitude each, and no band is more
than 1.3° from south to north; the widest of a design is mostly 0.3° to 1° (28 of 38). If no row lies in such a band, no number of time
steps finds the gap. For the same reason time does not make up for area: a gap of 0.1 % of the time is met by 2 of the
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
sampled search at the four table heights rejected 341 325, 190 365, 93 795 and 53 613 candidates that are smaller than the size it
found (161, 96, 56 and 42 satellites at 500, 700, 1000 and 1200 km), all but 4, 99, 4 and 10 of them in stage 1 and none in stage 3.
300 of the stage 1 rejections per height, and all later ones, were run again from 20 other start times. None passed once.

At 700 km this says nothing about the proven minimum of 100: the sampled search stopped at 96, a size of which it accepted designs with
gaps. Below 100 there are 202 686 candidates. The 12 321 of them that have 96 satellites or more were decided by the exact check at 700 km; each
has a gap that the simulation confirms (`exact_delta_earth_axis.csv`).

## Independent check

The referees named here are agents that had not written the code and tried to refute what stands here. Their programs, runs and reports are not in this
repository; this document sums up what they reported.

A second agent tried to refute the check with code of its own: orbits, ellipsoid, elevation, precession and nutation. Only
the plane spacing of the Star was taken from this program.

- **The bound:** derived again on paper. No violation in 48 combinations of band and height with 400 000 random geometries
  each, nor in 120 000 random boxes with 400 points each.
- **Hostile designs:** 268 random ones (bands at the poles and the equator, 150 to 35 800 km, single planes, inclinations
  from 0 to 150°), most tuned to within 0.05° of just covering, each against at least 200 000 points and a local search; and
  100 more at limits of 49 to 80°. No verdict was wrong.
- **The paper's 71 designs:** the same 38 gaps and 33 covering designs, margins equal to 0.0006°.
- **The proven designs:** no gap in the tightest one at each height, for Delta and Star in both axes (284 designs).
- **Smaller designs:** 64 828 drawn from the grid, about the Earth's own axis. None covers.

It found four faults in the program. None changed a number here. All are corrected, each with a test that failed before:

- With a minimum elevation of exactly 0° every design was declared covered, because the margin ended at the horizon. It
  now goes on below it, and so does the proven bound on its change. For the paper's region the bound is the same as before.
- A phasing that is not a whole number was cut off. It is now refused. The grid has whole numbers only.
- The allowance for the motion of the Earth's axis used the rate of the ground, not that of the orbits: 0.00621° instead of
  0.00623° at 500 km. All verdicts in the axes of 2000 were made again with the right one; none changed.
- The search had no limit on its effort, and for a margin of almost exactly 0 it might not finish. It now stops after 2
  million points (an ordinary design takes about 10 000) with the verdict "undecided" and the two bounds of the margin. An
  undecided design does not count as covering. No design in these files is undecided.

A second referee found that input that is not a number, such as an unknown inclination, was certified as covered. It is
refused now, by the types and by the search itself.

A third referee examined the search over every inclination and plane spacing (`walkersim certify every-layout`,
`data/reviewer_experiments/`), again with code of its own. The argument held, and no stored count or verdict was wrong:

- 580 random layouts, each decided over all its angles: no disagreement. 27 million random moves of each kind (tilt of a
  Delta, spacing of a Star): none changed a margin by more than the proven bound.
- About 55 000 layouts below the reported minima: none covers. 816 reported or covering designs: all cover.
- 136 rows computed again with this program: the same counts and layouts.

It did find that the generated Table 5 rounded its inclinations to whole degrees. As printed, two of its twelve Deltas had
gaps, the larger one of 0.1°, and five of the twelve without a limit on the planes. Every table now prints a design so that it
covers as printed, and a test reads the numbers back (`tests/plotting/figures/test_stated_designs.py`).

The mean saving against the smallest half-stagger Star is 2.85 % (2.848), as `docs/baseline.md` says. The 2.68 % of the
second referee mixed two families: it had the 56 satellites with a free stagger at 1050 and 1060 km among the
half-stagger Stars, and still the 96 at 720 km.

A fifth referee attacked the search over three open angles, by which the near-polar Star, the smallest with any plane
spacing, any shift and any inclination from 80 to 100°, is found (`docs/baseline.md`), with a program of its own that shares only the proven rate and the check of a single design with
the package:

- **The bound on moves**, derived again: 384 000 changes of the three angles (51.8 million satellite moves), 2 to 20 planes, to
  the corners of the box: no violation; the tightest ratio of margin change to bound is 0.997.
- **The counts:** its own branch and bound decided all 1106 cases of layout and height. All 878 layouts below the minima have
  a gap at every angle, and at every height exactly the stored layouts of the smallest size cover. No disagreement.
- **The stored designs:** all 142 best designs and 156 layout rows cover as written; margins agree to 0.0001°.
- **The Deltas** as the case with one open angle: 183 stored rows come out again.

It found no wrong count, design or comparison number. It found sentences that said too much, now corrected: the comparison of
the paper's grid with the free Star is fair to the Star only (the grid holds the Delta to steps of inclination), and rows of
the near-polar file made on earlier commits cannot be made again one by one by their command.

A fourth referee attacked the faster search, in which the candidates of a layout are decided together, its C++ kernel and the
argument for a GPU, with code of its own. No attack produced a false "covering", a lost covering design or a false rejection:

- **Rejections:** all 25 800 of eight searches computed again. No satellite stands at or above the limit in any; the shallowest gap
  is 0.002° deep.
- **Completeness:** nine searches, each with one and two processes, found the same designs with the same margins as a check of
  every candidate. So did a sweep that was stopped and continued.
- **Undecided:** 108 designs, each with the limit at ten offsets around its own lowest elevation: none is called covering with the
  limit at or above that elevation.
- **The kernel:** 220 000 points under 220 constellations differ from an independent formula by at most 4e-13 in the sine.
- **The stored sweeps:** 8 heights of each came out the same.

It found one error and one weak record. Neither made a wrong design covering. Both are corrected, each with a test that failed before:

- If the middle candidate of a layout was undecided, its neighbours with a clear gap at that place were recorded as undecided too:
  206 of them in the 108 layouts built for this, none in an ordinary search. They are now recorded as what they are, rejected.
- The time of a gap was stored to the millisecond, in which a satellite moves 7 m. Of 425 gaps made to be shallower than
  5e-8°, 416 were closed at the stored time. The time is now stored in full, and a simulation shows each gap again from its record. In
  layouts built like the referee's, with the limit within 5e-8° of the lowest elevation, the simulation sees all 3 496 gaps on record. The referee's code agrees with the recorded
  elevations to 1e-12°, and has a satellite level with the limit, to 1e-12°, in two of them.

Its sentence was: "You can rely on every design the search calls covering and on every gap it reports, and no covering design was
lost in any comparison with brute force; only the 'undecided' count can be too high, until the one-line fix is made." The fix is
made.

A seventh referee attacked the main search without a grid ("What the main search proves") with a search and a check of its own, and
derived its four weakest steps again: the quick look, the bound on the size, "these planes never cover", and the northern image with what
one height settles for the next. They held.

- **Answers:** 190 requests (strips, caps, the equator, the globe; 400 to 2000 km, 0 to 40°, 1 to 4 satellites in view, with and
  without limits) compared line by line with its own search from 1 satellite upwards: no wrong smallest size.
- **Designs:** all 1 635 that were printed or stored cover as written.
- **The arguments under stress:** 1 367 covering designs with the limit 0.02° below their own lowest elevation: none was ruled out, and no size bound
  exceeded the size of its design.
- **Stored results:** 60 heights came out again.

It found three faults at the edges, corrected since, each with a test that failed before:

- With both kinds, each was searched to twice its *own* smallest size, so a line above twice the smaller one was not compared with the other kind.
  One was wrong: 138 satellites in 3 planes as a Star, where a Delta of 135 covers (1931 km, 38.1 to 39.1° N, 20°, two in view,
  inclinations from 75°).
- A number of planes that was given up as undecided was not mentioned if a design with fewer planes was found later, and a search in which nothing was
  found because layouts were undecided said that nothing covers. It met neither in an ordinary request and forced both.
- A control check that came to no decision counted as a contradiction and ended a valid request with an error.

Correcting them showed a fourth: if a number of planes was given up, a design with as many could still be shown or not, depending on
the number of processors. Its sentence was: "For circular two-body orbits, every printed design covers as printed, and the smallest number
for each kind and height is proven unless undecided layouts are reported; but do not show the 'fewer planes' rows as proven when both kinds are
searched, nor the first number as the smallest, until a1 and a2 are fixed." These are the first two faults above. It did not check Stars with free
stagger or inclination, minima above about 165 satellites, or more than 4 in view.

An eighth referee attacked the search for the best elevation and the corrections after the seventh, with its own orbits, ellipsoid and search.
The argument held: one pass over the layouts, the raised limits, the kinds in turns, and exactly N.

- **None reaches:** 197 requests (3 to 150 satellites, 1 to 3 in view, 400 to 2000 km; strips, caps, the equator, southern bands, the globe; with and without
  limits). 376 658 layouts were asked at the elevation that the answer calls out of reach, and none covers. Its search left 8 undecided; for
  these this program puts the best 0.002 to 0.02° below that elevation.
- **Designs:** 1 431 stated ones, none with a gap. 18 cases of exactly N that are more than 1° below the best with at most N agree.
- **Stopped and continued:** 48 searches with 285 stops: each limit on the way equals the final one, and every final file is the same.
- **The main search with both kinds:** about 105 requests, and about 385 runs with layouts made undecided: no line beaten, none missing, no wrong
  smallest size.

What was wrong is what the program said at the edges. Corrected since, each with a test that failed before:

- "Exactly N satellites cannot be arranged to keep a satellite above the horizon" was printed where a limit of planes, or an undecided layout, was the
  reason. The website said it too. The same pattern was found and corrected in other sentences of both searches.
- A limit that was raised at a number of planes without a design was in the files only, and not in the table.
- With the single plane made undecided, the main search could give a Star with its planes on top of each other, and ended with an error. Such a
  Star is one plane, and is not given any more.
- A search killed in the milliseconds between two writings could go on without the kind it was at.
- "Real orbits can take 0.1 to 0.3 degrees off" is wrong at low and at high orbits.

Its sentence was: "For circular two-body orbits, both elevations shown, for at most N satellites, exactly N and each line of planes, held against
an independent search and may be called proven; correct the sentence 'exactly N cannot be arranged' before the page goes public." It did not check more than 150
satellites, more than 3 in view, several heights in one search, several processors, or the users on the other side of the equator.

Not checked again: the sampled runs and the planted gaps. Not checked by anybody: the GPU part on a real GPU.

**The sentence to rely on:** for circular two-body orbits of equal height about the Earth's own axis, the full latitude band
from 54.58° to 83.67° N and a minimum elevation of 20°, the reported Walker Delta counts are the global minimum of the stated discrete
grid, decided by branch and bound with a proven error bound, up to the rounding of double precision and without statistical
qualification. In the axes of the year 2000, 38 of the 71 published designs have coverage gaps on 1 June 2025.

**And for the search over every layout**, in the words of the third referee: "For ideal circular two-body orbits of equal
height about the Earth's own axis, the reported counts are the proven minima over all phasings and all inclinations (Walker
Delta) or all plane spacings (polar half-stagger Star) within the stated limits, provided each design is quoted with its
phasing and with its inclination or spacing to the stored precision."

## At least k satellites at once

The requirement can ask for more than one satellite (`min_satellites_in_view`, k below): at every place of the band, at
every time, at least k satellites stand at or above the minimum elevation. The check above is then made for the k-th
highest satellite instead of the highest. This section derives why that is a proof. A sixth referee has examined it
(below); the section "Independent check" is about k = 1.

**1. The margin.** A design has n satellites. At a place and phase p, satellite i stands at the elevation e_i(p) and has
the margin m_i(p) = psi(limit) - psi(e_i(p)), as before. Let M_k(p) be the k-th largest of the numbers m_1(p) ...
m_n(p), where equal ones count as often as they occur.

- Because psi only falls with the elevation, M_k is the margin of the k-th highest satellite.
- m_i >= 0 says that satellite i is in view. M_k(p) >= 0 says that at least k of these numbers are not negative. So it
  is the requirement itself, on the ellipsoid too.
- No m_i is below the margin of a satellite straight below, so M_k is not either. The bound used before anything is
  known stays the same.
- If n is less than k, there is no k-th satellite. The missing ones count as standing straight below. The margin is then
  that lowest one, which is negative, so the design has a gap. This needs a limit above -90 degrees; at -90 any number
  of satellites would do, and that case is refused for k above 1.
- If M_k(p) is negative, fewer than k footprints come nearer to p than its size. On a sphere this is the radius of a cap
  in which nobody has k satellites. If the lowest M_k is m >= 0, all footprints could shrink by m and every place would
  still have k.

**2. How fast it changes.** *If going from p to q changes no m_i by more than L, it does not change M_k by more than L.*
At p, at least k satellites have a margin of M_k(p) or more. At q each of these has at least M_k(p) - L. So at least k
satellites have that much, which is M_k(q) >= M_k(p) - L. Exchanging p and q gives the other side.

- Nothing here asks which satellite is the k-th, or whether it is the same at p and at q. M_k need not have a derivative
  where two satellites change places, and none is used. The missing satellites of step 1 do not move, so they fit in
  too.
- What it asks is that L holds for *every* satellite, also one far below the horizon. For k = 1 it had to hold for one
  satellite only, the highest at p. The rates of `margin.py` are the largest over all elevations from -90 to 90 degrees,
  all places of the zone, and all directions of motion, so they are a bound for each satellite by itself.
- *Straight above and straight below* the derivation divides by cos e = 0, and an m_i can have a kink. m_i is continuous
  there. Take a path from p to q. On the part of it where satellite i stands exactly straight above, m_i has one
  constant value, and on the part where it is straight below, another. Outside these parts the rate holds. Between two
  moments of the same part, m_i has changed by 0. So only the stretches outside count, and there are finitely many that
  lead from one part to the other, because m_i needs a stretch of some length for that. The sum is at most the rate
  times the length of the path.
- *At a pole* the longitude has no meaning, and a box there has no width along the parallel (its cosine is taken at the
  latitude nearest the equator). The point and its vertical are the same for every longitude, and the two radii of
  curvature are equal. Nothing in this is about the number of satellites.

So the lower bound of a box, the margin M_k at its middle less the largest change to its faces, is a bound for the whole
box, with the same rates as for k = 1. Branch and bound does not know what function it is given: "covers", "gap" and
"undecided" mean what they meant, for M_k. Undecided is a lowest M_k between 0 and 1e-7 degrees, or no answer after 2
million points.

**3. All time and all longitudes.** After one satellite spacing the satellites have exchanged places, and a Walker Delta
turned by one plane spacing is the same set of satellites at another phase. M_k depends on the set and not on the
numbering. So the same ranges of phase and longitude stand for all.

**4. The motion of the Earth's axis** is a turn of all satellites by at most one angle against the ground, whatever its
direction. It changes each m_i by at most that angle times the rate of the satellites, so by step 2 also M_k. The
allowance is the same for every k.

**5. A gap is a gap at every lower height** (Walker Delta, limits up to 89.8 degrees as before). Lower a satellite along
its line from the Earth's centre. If it was out of view at some place, it stays so. So at the same place and phase, no
more satellites are in view than before. If they were fewer than k, they still are. For a Star this does not hold, for k
= 1 neither, because its planes are placed anew for each height.

**6. A gap shared by a layout.** The search looks up the place and time of one design's gap under the other
inclinations, in the simulation. It now asks how high the k-th highest satellite stands there. If that is below the
limit by more than 1e-6 degrees and the rounding, so are all satellites after it, and at most k - 1 are in view. The
k-th largest of the computed sines is wrong by no more than a single sine, by step 2 with the rounding as L. Nothing is
concluded from one design about another, as before. The search over every inclination or plane spacing does conclude
something: a gap of depth m stays one while no satellite has moved by more than m divided by the rate. By step 2 this is
true of M_k as well. The program did not do this at first: when the referee examined it, `walkersim certify every-layout`
looked at the highest satellite whatever k was, and gave 56 satellites where at least two in view take 98. It has
looked at the k-th highest since then.

**What follows at once.** M_k is never above M_(k-1), so a design proven for k covers for k - 1, and the smallest design
of a family for k has at least as many satellites as that for k - 1. That it has more is seen, not proven: a design for
k with one satellite taken away covers for k - 1, but it is no Walker constellation.

**Tested** by the worker who wrote this, with a brute force that shares no code with the check
(`tests/exact_coverage/several_satellites.py`: orbits, WGS84, elevation from the local vertical, 20 000 points and a
search around the worst 80):

- 525 random Walker Deltas for k = 1 to 4 (300 to 2500 km, inclinations from 0 to 140 degrees, bands from pole to pole
  and single parallels). For each, the limit was put 0.0001, 0.001 and 0.03 degrees above the lowest elevation that the
  brute force met, so that there is a gap for certain. None was called covering, and the simulation counted fewer than k
  at every gap reported.
- With the limit 0.001 degrees below that elevation, 480 cover, and the two lowest elevations agree to 0.0009 degrees.
  In 29 the check found a lower place than the brute force, which the simulation confirmed. The other 16 were undecided
  after 2 million points. In this campaign none of the 16 had k = 1. That is no rule: some Walker Stars, such as
  10 x 10 at 90 degrees over the globe, are undecided for k = 1 too. Most of the 16 have one or two planes: with k
  above 1 the lowest margin is more often the same along a whole curve of places and times. The searches of the paper's grids at 1000 km for k = 1 to
  4, Delta and Star, left no design undecided.
- For k = 1, 2444 designs (every stored one, and smaller ones with gaps) and four whole searches give the same numbers
  as before the change, to the last bit.

**A sixth referee** (31 December 2026) examined this section and the program with code of its own, and derived the ten
steps again. No false "covered", no false gap and no lost design came up in the check or in the grid search:

- **Rates:** 9.1 million moves over 63 pairs of zone and height (150 to 35 786 km). The largest change was 0.99900 of the
  proven bound, which is the bound's built-in allowance.
- **The k-th largest margin:** 120 000 random boxes on 400 random constellations, k = 1 to 6: at most 0.9989 of the bound.
- **The kernel:** 200 000 points under 2000 patterns, k from 1 to 20, with ties: at most 4.7e-13 from its own formula.
- **End to end:** 465 designs (240 Deltas, 225 Stars), k = 1 to 4, with the limit 0.001 and 0.03 degrees to either side
  of each design's own minimum. No "covered" was refuted, and no reported gap had k satellites in view. 39 were
  undecided, all with bounds on both sides of 0.
- **The grid search:** 14 small searches for k = 2 and 3 found the same designs as a check of every candidate. In none of
  13 964 rejections computed again are k satellites in view.
- **k = 1:** all 1143 Deltas and 78 Stars of the stored sweeps cover, with the stored margins.

What it found wrong was built around the check and thought of one satellite: `certify every-layout` (step 6), the wait and
the picture of `synthesize nearest-miss`, the sentences of the website, and `measure_gaps`, which never ended for a design
that covers once but not twice. All four carry k now, each with a test. It did not check the axes
of the year 2000 or the allowance of a year for k above 1, sweeps over several heights, a Star with free spacing, or k
above 4 from end to end.

Its sentence was: "You can rely on every 'covers k-fold' and every gap that the exact check and the grid search (`synthesize
numerical`) report for circular orbits, but not on `certify every-layout`, `nearest-miss` or the website's sentences when more than one
satellite is required, until these carry k or refuse it."
The grid search has been called `synthesize grid` since.

**What does not carry over, or needs care:**

- **The device.** For k = 1 a faulty device can never create coverage, because no satellite it could name stands higher
  than the highest. A wrongly named satellite can stand higher than the k-th. So for k above 1 "covers" would rest on
  the device, and it refuses (`docs/gpu.md`).
- **The sampled search** and its stages reject at the first user with no satellite at all. With k above 1 only
  `verification = "exact"` is accepted.
- **Two satellites at one place count as two.** So the requirement reads, and so the simulation counts. In a Walker
  Delta of inclination 0 or 180 degrees whole planes can lie on each other, and near these inclinations almost. For a
  serving system such a pair is worth little, and it would collide.
- **The planes of a Walker Star** are spaced by the street-of-coverage formula for one satellite. For k above 1 this is
  a family of designs like any other, but no longer one made for the task. A Star with free plane spacing can be much
  smaller.

## What to write

> The region is a latitude band and the orbits are circular, so coverage for all time depends on one angle, the phase
> of the constellation. We therefore decide coverage exactly: a branch-and-bound search over latitude, longitude and
> phase bounds the smallest margin of each design with a proven error. For circular two-body orbits of equal height
> about the Earth's own axis, the latitude band 54.58° to 83.67° N and a minimum elevation of 20°, every reported Walker Delta
> covers the band at all times, and every smaller Walker Delta of the search space has a coverage gap, confirmed by simulation
> at the same or a greater altitude. The reported Walker Delta counts are thus the global minimum of the discretised search space, up
> to the rounding of double precision and without a statistical qualification.

This is about the Deltas of the grid. If the paper compares them with the near-polar Star, as `docs/baseline.md` recommends, the Star needs
sentences of its own, because no grid was searched for it:

> The Walker Star baseline is not taken from a grid. For any number of equally spaced co-rotating planes with any number of satellites, the same
> error bound proves that every smaller Walker Star leaves a gap, whatever the distance between its planes up to a closed seam, the shift
> from each plane to the next and the common inclination between 80° and 100°, and that the reported one covers the band at all times.

Both are true for the proven counts about the Earth's own axis, not for the paper's present table. If the new version keeps
the axes of the year 2000, use the Delta counts for those axes. The near-polar Stars were not searched there: at 15 of the 71 heights the
stored one has a gap in those axes, so the search would have to be made again. Add:

> The orbital elements refer to the celestial frame of the year 2000. As the Earth's axis moves slowly in that frame, the
> counts hold for the epoch of 1 June 2025.

## What cannot be claimed

- **Other motion.** The proof holds for circular two-body orbits of equal height. Real orbits vary in height by several
  km (`docs/findings.md`, 9). A satellite 7 km lower loses 0.07 (at 1200 km) to 0.10° (at 500 km) of footprint radius, more than the margin of
  many of these designs. The counts are minima of the model, not of a flying system, which needs a reserve.
- **More than the grid.** Between the grid's inclinations (0.09° apart), or outside its ranges, smaller Deltas exist at 53 of the 71 heights
  (`docs/findings.md`, "Is it the global minimum?").
- **More than the family of Stars.** Unequal distances between the planes, shifts that differ from plane to plane and inclinations below 80° are
  not part of the proof for the near-polar Star. (Below 80° two searches found nothing smaller: `docs/baseline.md`.)
- **Narrow regions on a repeating track.** The minimum is for the full band, all longitudes. It is also the minimum for a
  box of latitudes and longitudes, for circular orbits of one height and inclination, if the track does not repeat, or if
  it repeats and the box is at least as wide as the distance between its crossings of the equator. For a narrower box on a
  repeating track fewer can do, and for a country that is wide only at some of its latitudes the question is open
  (`docs/regional_designs.md`).
- **A connection to the ground.** The check asks for a satellite in view of every user. With ground stations or
  inter-satellite links as a requirement (`[backhaul]`) it does not apply, and coverage can only be sampled (D45).
- **Time.** "All time" is time in the model. The real Earth's axis moves by 0.006° a year against the orbits. About its own
  axis, all best designs but one have a larger margin (920 km: 0.003°). Everything in the axes of 2000 is tied to 1 June 2025.
- **Rounding.** The check uses double precision, not interval arithmetic: rounding is about 1e-12°. The smallest margin is
  0.003° among the best designs per height, and 0.0001° among all designs called covering.
- "4.6 million pseudo-independent samples give 99 % confidence" should be deleted, not repaired.
