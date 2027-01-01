# Does a constellation built for one region need fewer satellites?

The paper and the website cover a region by covering the whole band of its latitudes. `docs/real_constellations.md`
showed that one usual reason for this does not hold: a ground track that repeats can be held. So a constellation could
be built for one region and always pass over it in the same way. This page reports a search for such constellations,
against the smallest ones for the band at the same orbit height and minimum elevation (issue 72, decision D67).

## The answer

**Against "a band is enough":**

- **For a single place, a design of its own can save satellites: up to 13 % in this search.** For one place at 55°
  north, with a minimum elevation of 25° at 506 km, 81 satellites are enough where the band needs 93. For one at 30°
  north, with 20° at 483 km, 68 do and not 76, and the same 68 serve a strip 4° of longitude wide.
- **For a narrow region it can save a few.** New Zealand, 13° wide: 226 satellites where the band needs 237 (25°, 494
  km), and 155 where it needs 158 (20°, 496 km). Denmark, 7° wide: 35 where it needs 37 (25°, 1217 km).
- These designs also work on more real orbits. Flown with SGP4 without any correction, four of them left no gap at ten
  thousand random moments of the first day, nor of a day a month later. Moved 6° to the east, each of them does.

**For "a band is enough":**

- **A region as wide as the distance between neighbouring tracks saves nothing, with any Walker constellation.** That
  distance is 24 to 30° of longitude for the heights that repeat every day, and less for the others. This is an argument
  with proof, and not only a search. It settles Greenland (62° wide), the Nordic countries up to the Pole and the
  paper's region (107° each) and Indonesia (46°).
- **Most narrow regions save nothing either.** New Zealand, Denmark and Uganda were searched on six tracks with two
  minimum elevations each, 36 cases: 32 save nothing, the other four 1 to 5 %.
- **What is saved in satellites costs orbital planes.** On a track that repeats every day, satellites of one plane never
  follow each other on the same track. So a constellation on a single track, as nearly all of these are, has every
  satellite in a plane of its own. The 81 satellites need 81 planes; for the whole band, 96 satellites in 4 planes do.
  For New Zealand it is 226 planes against 252 satellites in 14, for Denmark 35 planes against 39 satellites in 3.

A sentence that the numbers carry: *"For a region as wide as the distance between neighbouring ground tracks (24 to 30
degrees of longitude), the smallest Walker constellation is that of its whole band of latitudes, also if the ground
track repeats. In a search at six heights, the best regional Walker Deltas saved up to 5 % of the satellites for three
narrower countries and up to 13 % for a single place, mostly with one satellite per orbital plane."* A sentence that
they do **not** carry: "a regional design never needs fewer satellites".

![Satellites saved for a single place, by latitude, and satellites needed by a strip at 30 degrees of latitude, by its width](../data/regional_designs/figures/regional_designs.png)

Left: the circles are proven, the crosses are the best that a trial search found, each against the band at its own
height. The dotted line is a limit that no constellation on the same track can pass at that height or below. Right: the
band changes between 76 and 77 because the height of the regional design does.

## Why so little

- **The time in view hardly grows.** One satellite at 510 km sees a strip 19° wide (20° of elevation), and neighbouring
  tracks are 24° apart at the equator. That looks like room to gain. But the best orbit for a place turns back near its
  latitude, and there the tracks of many turns pass side by side. So the best track gives a place only a few percent
  more time than a track that does not repeat (`docs/real_constellations.md`, section 8).
- **What can be saved is overlap.** A band must be covered at every longitude at once, and then many satellites are in
  view twice somewhere. For a single place the hand-overs can be arranged better. That works for one track and one
  narrow region. At 30° north a strip of 4° saves 8 satellites, one of 8° saves 2, and one of 12°, half the distance
  between tracks, none.
- **On m tracks the distance shrinks m times.** A Walker Delta on m tracks looks the same after a turn by 360° / (R m),
  with R turns per repetition. A region that wide sees everything that the band sees. The 129 satellites for Greenland
  fly on 129 tracks: there even 0.2° of longitude are as demanding as the whole Earth.
- **Near the equator there is nothing to choose.** The best orbit lies over the equator and passes every longitude on
  every turn.

## The cases

The band's proven minimum; where a regional Walker Delta is smaller, an arrow and its size, in bold. In brackets the
lower bound: no constellation with one inclination, on this track and at this height or below, can have fewer
satellites. Turns/days say after how many turns and days the track repeats; the heights are those of the designs.

Minimum elevation 20°:

| Region | Width | 15/1, 470 to 600 km | 14/1, 806 to 919 | 41/3, 927 to 978 | 27/2, 989 to 1040 | 13/1, 1183 to 1228 | 12/1, 1611 to 1650 |
|---|---|---|---|---|---|---|---|
| Greenland | 62° | 129 (87) | 58 (40) | 48 (31) | 39 (28) | 33 (23) | 22 (17) |
| Nordic countries to the Pole | 107° | 140 (106) | 71 (51) | 62 (41) | 52 (37) | 41 (27) | 26 (18) |
| The paper's region | 107° | 140 (104) | 71 (49) | 61 (55) | 52 (36) | 37 (27) | 26 (18) |
| New Zealand | 13° | **158 → 155** (108) | 73 (57) | 59 (44) | 55 (43) | 43 (33) | 30 (23) |
| Denmark | 7° | 77 (60) | 44 (36) | 38 (32) | 35 (29) | 30 (24) | 22 (18) |
| Uganda | 6° | 23 (23) | 15 (14) | 13 (13) | 13 (12) | 11 (11) | 9 (9) |
| Indonesia | 46° | 69 (60) | 23 (23) | 18 (18) | 17 (16) | 14 (13) | 10 (10) |
| One place at 55° north | 0° | **58 → 56** (48) | **37 → 36** (31) | 35 (31) | 34 (28) | 29 (24) | 22 (17) |
| One place at 35° north | 0° | **78 → 74** (63) | 45 (38) | 38 (33) | 37 (31) | **30 → 27** (27) | 24 (21) |

Minimum elevation 25°:

| Region | Width | 15/1, 469 to 551 km | 14/1, 806 to 946 | 41/3, 927 to 1036 | 27/2, 989 to 1056 | 13/1, 1183 to 1283 | 12/1, 1611 to 1647 |
|---|---|---|---|---|---|---|---|
| Greenland | 62° | 178 (126) | 81 (57) | 64 (46) | 60 (42) | 45 (31) | 30 (21) |
| Nordic countries to the Pole | 107° | 200 (152) | 102 (72) | 85 (59) | 75 (54) | 56 (41) | 37 (24) |
| The paper's region | 107° | 200 (147) | 101 (70) | 85 (57) | 78 (52) | 56 (40) | 36 (24) |
| New Zealand | 13° | **237 → 226** (156) | **99 → 98** (73) | 84 (62) | 80 (61) | 59 (43) | 40 (29) |
| Denmark | 7° | 104 (80) | 55 (44) | 48 (40) | 44 (37) | **37 → 35** (29) | 27 (22) |
| Uganda | 6° | 30 (30) | 17 (17) | 16 (15) | 15 (15) | 13 (13) | 10 (10) |
| Indonesia | 46° | 102 (87) | 47 (35) | 28 (27) | 24 (23) | 18 (17) | 12 (12) |
| One place at 55° north | 0° | **93 → 81** (74) | **48 → 46** (39) | **42 → 40** (35) | **44 → 42** (36) | **34 → 32** (27) | 26 (22) |
| One place at 35° north | 0° | **103 → 96** (82) | **48 → 47** (40) | 48 (41) | 45 (39) | 38 (32) | **28 → 27** (24) |

- **The same track has another height for each inclination**, over 130 to 190 km from 0 to 180 degrees. So rows of one
  column are not at one height. Each design is compared with the band at its own height, which is in `cases.csv`. Where
  the band's design is the smallest, the height is that of the band's design.
- **27 for the place at 35° is the lower bound itself**, so nothing smaller exists on this track at that height or
  below. Its margin is tiny (0.007°), and a strip 1° wide already needs as many as the band.
- **Room for real orbits.** 24 of the 31 regional Walker designs in `cases.csv` and `places.csv` have a larger margin
  than what satellites 7 km lower lose (the swing of a well-kept orbit, `smallest/lower_orbits.py`). Among them are
  those named at the top, but for the strip of 4°, which has 0.094° and would lose 0.105°.
- **Single places by latitude** (`places.csv`, 20°, every 10 degrees from 0 to 80, all four daily tracks): nothing at 0°
  and 80°, 10 % at 10° and 30° on 15 turns, 11 % at 50° on 13 turns; 15 of the 36 cases save satellites.

## Irregular constellations

A region need not be served by a Walker constellation. From a dense Walker pattern of about 130 000 satellites on
repeating tracks, the satellites were taken away that the region can do without. These designs stay in one shell, so
they stay together. Each of them is proven to cover. That no smaller one exists is **not** proven.

- **For single places it found a few that beat every Walker Delta.** At 35° north with 20°: 52 satellites where the band
  needs 60 at 629 km (13 %), and 21 where it needs 24 at 1625 km, as few as the lower bound in the table above allows.
  At 55° north: 20 and not 22 at 1642 km.
- **For regions it found nothing smaller than the band's design**, in 56 cases. This says little: for a region with many
  places the search did not even come back to designs as good as the known Walker ones (Greenland at 530 km: 154
  satellites, and the band needs 129).
- **How much of this is due to the region is open.** An irregular design might also serve the whole band with fewer
  satellites than the smallest Walker. That was not searched.
- **Nothing can be taken away from the smallest Walker designs.** For each that flies on its track, every satellite was
  left out in turn, and the region always had a gap. So it takes a larger pattern to begin with.

## What holding the track costs

From `data/real_constellations/synchronising.csv`, calculated for 547 km: a track stays within 1° for a year if the mean
height is right to 36 m, and within 1° for 30 days if it is right to 440 m. The designs here may be off by a part of a
degree: the strip of 4° at 30° north may be 1° to either side if 2° are to be served. Operators hold mean heights far
better than 36 m, to keep the satellites of a shell in their places. So this cost is small; the orbital planes are the
large one.

## How it was decided

**The same proof as for the band.** The exact check (`docs/certificate.md`) bounds the coverage margin as a function of
latitude, longitude and the phase of the constellation. On a repeating track, a place turns with the Earth by D / R
degrees for each degree of the phase. So the region is another domain of the same function: its latitudes, its
longitudes, and the phases of one whole repetition. The margin changes at most by what the place and the satellites
move, so the bound holds with a larger rate for the phase, and the refereed search for the worst point is used as it is
(`exact_coverage/region_check.py`). No moments are sampled, so none can be missed.

**All Walker Deltas.** All numbers of planes, phasings, inclinations from 0 to 180 degrees (above 90 the satellites fly
westward, which is another constellation for a region) and places over the Earth are settled: by a design that covers,
or by gaps that last over ranges of inclination and place (`synthesis/regional/settle.py`). So the smallest size at each
inclination is proven. Two limits:

- For each cell of 2 degrees of inclination the search ends at the first size that covers. A larger design a few
  kilometres lower in the same cell could save more against its own band. `walkers_save_at_most` is the proven limit for
  that. In 89 of the 92 cases of `cases.csv` in which nothing is saved it is 0, so that is proven; in the other three it
  is 1. Where something is saved, it is at most 2 more than what was found, but for New Zealand at 25° on 15 turns: 11
  are saved, and the limit is 20 of 237.
- One layout, at 20° north, was too close to call, and near the equator the band's minimum is so at a few heights of
  some tracks (`num_heights_undecided`). At every height in the tables above it is proven.

**Walker Stars** were not searched for a region. The band's minimum includes the polar ones. With S satellites in each
plane a Star looks the same to every region at least 360° D' / (R S) wide, with D' the common divisor of D and S: with 9
or more per plane that is at most 3.4° on a daily track. So no narrow region of the tables can gain from a usual Star;
for a single place it is open.

**The lower bound** is 1 over the largest share of the time that one satellite can be in view: of one place, or of
several places of the region weighted so that it is largest (`synthesis/regional/share_bound.py`).

**What was checked**

- With all longitudes as the region, the search gives the band's minimum, without using it: three cases with 22 to 39
  satellites.
- No answer is above the band's minimum or below the lower bound, in any of the 157 rows.
- The worst place and moment of 25 random designs and regions, against 20 000 random samples each with formulas written
  out separately: none was worse.
- Every regional and every irregular design in the tables, against 2 million samples of the package's simulation at
  random places and moments over a whole repetition: no gap. (`walkersim simulate` itself cannot hold a track, as its
  orbits know no flattening. The same program code was given an Earth that turns at the rate of the track.)
- The band's minimum beside four of the designs, again with `walkersim synthesize numerical`: 93, 76, 37 and 237.
- Against the side trial and the bounds of task 70, made with other code. Satellites evenly in time on one track, for a
  place at 55° and inclinations up to 90 degrees: 70, 43 and 30 at 15, 14 and 13 turns, exactly as there (the band needs
  71, 42 and 29 at those heights). Its lower bounds for that place are 59, 34, 23 and 17, here 58, 33, 23 and 17; the 1
  is the coarser allowance here. For Denmark all four agree (60, 34, 24, 18). For Greenland this bound is larger (87,
  40, 23, 17 against 58, 33, 23, 17), because it weighs several latitudes together.

## What was not searched

- **Ellipses.** Real regional systems at high latitudes use them (Molniya, Tundra), because a satellite hangs over one
  region for hours. They could change the answer, and nothing here speaks about them.
- **Several shells**, geosynchronous orbits, and two or more satellites in view.
- **Other tracks**, such as 29/2 or 43/3, and other heights. Single places were looked at only every 10 degrees and at
  35 and 55.
- **Service for a part of the day.** A region that needs coverage for some hours only may be where a repeating
  track gains more.
- **The real shape of a region.** Every region is a box of latitudes and longitudes. New Zealand is without the Chatham
  Islands.
- **Better irregular designs**, as said above.
- **Drag, failures and spare satellites.** As for the band, the counts are minima of the model.

## The tables

`data/regional_designs/README.md` describes them. To make them again, about four hours on one processor in all (a minute
or two per row, up to 13 near the equator; a search that was stopped goes on where it was):

```bash
uv run walkersim synthesize regional                                    # everything
uv run walkersim synthesize regional --table widths --output runs/regional      # eight minutes
uv run walkersim figure regional-designs --output data/regional_designs/figures
```
