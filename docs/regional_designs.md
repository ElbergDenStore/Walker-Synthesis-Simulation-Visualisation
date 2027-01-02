# Does a constellation built for one region need fewer satellites?

The paper and the website cover a region by covering the whole band of its latitudes. `docs/real_constellations.md`
showed that one usual reason for this does not hold: a ground track that repeats can be held. So a constellation could
be built for one region and always pass over it in the same way. This page reports a search for such constellations,
against the smallest ones for the band at the same orbit height and minimum elevation (issue 72, decision D67).

**What is searched.** One shell of circular orbits, one satellite always in view, six repeating tracks. The designs of
the tables lie between 469 and 1661 km. For a region: Walker Deltas at all inclinations from 0 to 180 degrees. For the
band: Walker Deltas, and polar Walker Stars whose neighbouring planes are shifted by half a satellite spacing. A region
is a box, all places between two latitudes and two longitudes, as on the website and in the paper.

## The answer

**Against "a band is enough":**

- **For a single place, a design of its own can save satellites: up to 13 % in this search.** For one place at 55°
  north, with a minimum elevation of 25° at 506 km, 81 satellites are enough where the band needs 93. For one at 30°
  north, with 20° at 483 km, 68 do and not 76. With slightly other angles, 68 in the same arrangement also serve a strip
  4° of longitude wide.
- **For a narrow region it can save a few.** New Zealand, 13° wide: 226 satellites where the band needs 237 (25°, 494
  km), and 155 where it needs 158 (20°, 496 km). Denmark, 7° wide: 35 where it needs 37 (25°, 1217 km).
- **24 of the 31 designs that save satellites also hold on more real orbits** (`savings.csv`): flown with SGP4, without
  any correction, they left no gap at ten thousand random moments of the first day, nor of a day a month later. All
  those named above do, but for the strip of 4°, whose margin is smaller than what satellites 7 km lower would lose. The
  other 7 leave gaps of up to 0.39° of elevation: 55° north with 20° on 15/1 (56 satellites); 55° north with 20° on 14/1
  (36 satellites); 35° north with 20° on 13/1 (27 satellites); 20° north with 20° on 15/1 (45 satellites); 40° north
  with 20° on 15/1 (75 satellites); 60° north with 20° on 15/1 (64 satellites); 70° north with 20° on 13/1 (20
  satellites).

**For "a band is enough":**

- **A box at least as wide as the distance between neighbouring crossings of the track saves nothing.** That distance is
  24 to 30° of longitude for tracks that repeat every day, and less for the others. This is a proof and not only a
  search, and it holds for every constellation of one shell, Walker Delta, Walker Star or irregular (below). It settles
  the boxes of Greenland (62° wide), the Nordic countries up to the Pole and the paper's region (107° each) and
  Indonesia (46°). It does not settle the countries themselves, which are not that wide at every latitude.
- **Most narrow regions save nothing either.** New Zealand, Denmark and Uganda were searched on six tracks with two
  minimum elevations each, 36 cases: in 32 nothing was found, in the other four 1 to 5 %. At most 8 % is possible (20 of
  237, New Zealand).
- **The saving can also be had with height.** The band needs fewer satellites higher up. Where it needs no more than the
  regional design is 6 to 147 km higher: 16 km for the 226 satellites of New Zealand, 61 km for the 81 of the place at
  55°, 9 km for Denmark's 35. In 18 of the 31 cases the band needs no more than the regional design already at a height
  that the same track has for an inclination above 90 degrees.
- **It allows no choice of few planes.** On a track that repeats every day, satellites of one plane never follow each
  other on the same track, so a constellation on a single track, as nearly all of these are, has every satellite in a
  plane of its own. In 15 of the 31 cases the band's minimum has that too, so that no plane is lost against it: 81
  planes and 93 for the place at 55°, 226 and 237, 35 and 37. In the others the band takes fewer planes, for example 48
  satellites in 3 planes against 46 in 46. And everywhere the band can be served from few planes for a few satellites
  more, which the region on its single track cannot: 96 satellites in 4 planes against 81 in 81 for the place at 55°,
  252 in 14 against 226 in 226 for New Zealand, 39 in 3 against 35 in 35 for Denmark (`fewer_planes.csv`).

A sentence that the numbers carry: *"For a region that spans the distance between neighbouring ground tracks (24 to 30
degrees of longitude) at all of its latitudes, no constellation of one circular shell needs fewer satellites than for
the whole band, also if the ground track repeats. In a search on six repeating tracks, regional Walker Deltas saved up
to 5 % at equal orbit height for three narrower countries, where at most 8 % is possible, and up to 13 % for a single
place."* Sentences that they do **not** carry: "a regional design never needs fewer satellites", and "a band is the best
for Greenland", because Greenland is not a box.

![Satellites saved for a single place, by latitude, and satellites needed by a strip at 30 degrees of latitude, by its width](../data/regional_designs/figures/regional_designs.png)

Left: each design is compared with the band at its own height. Every circle is a design that is proven to cover. Where
the circle is filled, it is also proven that no regional Walker Delta on that track saves more; where it is open, it is
the most that was found, and one or two satellites more are possible. Crosses are what a trial search found. The dotted
line is a limit that no constellation on the same track can pass at that height or below. Right: the band changes
between 76 and 77 because the height of the regional design does.

## Wide regions: the argument and its limits

After R turns of the satellites and D turns of the Earth the track repeats. After each single turn, all satellites stand
among their orbits as before, and the Earth has turned on by 360° D / R under them. So whatever a place sees, another
place on the same latitude, 360° D / R further west, sees one turn later. After a whole repetition that has happened at
R longitudes, 360° / R apart. A gap anywhere in the band therefore comes over every region that holds one of these R
longitudes at the latitude of the gap.

- **Condition:** the region spans 360° / R of longitude **at every one of its latitudes**. Then it is covered exactly if
  the band is. A box that wide is such a region.
- **Which constellations:** every one of a single shell of circular orbits of one height and one inclination. Nothing in
  the argument is about Walker constellations. So it settles irregular ones for the wide boxes as well: what covers
  Greenland's box from a held track covers the whole band.
- **Which orbits:** the Earth's field may be anything that is alike at all longitudes, as J2 is, and as SGP4's without
  drag. On real orbits it holds as far as the satellites keep their places.
- **Why "at every latitude" matters.** The 226 satellites for New Zealand also cover *all* longitudes between 50.5° and
  39° south. So they serve a region that is 360° wide in its middle and 13° at its ends, for which the band needs 237.
- **Real outlines are open.** Greenland is 1.2° wide at 60° north and wider than 24° only from 68.3° to 82.6° north.
  Indonesia has 0.1° at 10.9° south (`outline_widths.csv`, from Natural Earth). Whether fewer satellites than the band's
  can serve such an outline was not searched.

For a Walker Delta on m distinct tracks a box of 360° / (R m) is wide enough, because it looks the same after a turn by
that angle. So only Deltas on few tracks can be better for a narrow region.

## Why so little

- **The time in view hardly grows.** One satellite at 510 km sees a strip 19° wide (20° of elevation), and neighbouring
  tracks are 24° apart at the equator. That looks like room to gain. But the best orbit for a place turns back near its
  latitude, and there the tracks of many turns pass side by side. So the best track gives a place only a few percent
  more time than a track that does not repeat (`docs/real_constellations.md`, section 8).
- **What can be saved is overlap.** A band must be covered at every longitude at once, and then many satellites are in
  view twice somewhere. For a single place the hand-overs can be arranged better. That works for one track and one
  narrow region. At 30° north a strip of 4° saves 8 satellites, one of 8° saves 2, and one of 12°, half the distance
  between tracks, none.
- **On many tracks the distance shrinks.** The 129 satellites for Greenland fly on 129 tracks: there even 0.2° of
  longitude are as demanding as the whole Earth.
- **Near the equator there is nothing to choose.** The best orbit lies over the equator and passes every longitude on
  every turn.

## The cases

Each cell is for **one height**, the one that the design has on that track. The band's proven minimum at that height
comes first. Where a regional Walker Delta is smaller, an arrow and its size follow, in bold; it was looked for at
inclinations from 0 to 180 degrees. Where there is no arrow, the height is that of the band's own design with an
inclination **up to 90 degrees**, and nothing for the region with fewer satellites was found at any height against the
band there. In brackets the lower bound: no constellation with one inclination, on this track and at this height or
below, can have fewer. Turns/days say after how many turns and days the track repeats.

Marks: ˢ the band's design is a Walker Star, and ᵍ it is a Delta that has a gap at the slightly lower height at which
its own track repeats. Both serve the region on a track that does not repeat.

Minimum elevation 20°:

| Region | Width | 15/1, 469 to 600 km | 14/1, 806 to 919 km | 41/3, 927 to 978 km | 27/2, 989 to 1040 km | 13/1, 1183 to 1228 km | 12/1, 1611 to 1650 km |
|---|---|---|---|---|---|---|---|
| Greenland | 62° | 129 (87) | 58 (40) | 48 (31) | 39 (28) | 33 (23) | 22 (17) |
| Nordic countries to the Pole | 107° | 140 ˢ (106) | 71 (51) | 62 (41) | 52 (37) | 41 (27) | 26 (18) |
| The paper's region | 107° | 140 ˢ (104) | 71 (49) | 61 (46) | 52 (36) | 37 (27) | 26 (18) |
| New Zealand | 13° | **158 → 155** (108) | 73 (57) | 59 (44) | 55 (43) | 43 (33) | 30 (23) |
| Denmark | 7° | 77 ᵍ (60) | 44 (36) | 38 (32) | 35 (29) | 30 (24) | 22 (18) |
| Uganda | 6° | 23 (23) | 15 (14) | 13 (13) | 13 (12) | 11 (11) | 9 (9) |
| Indonesia | 46° | 69 (56) | 23 (23) | 18 (18) | 17 (16) | 14 (13) | 10 (10) |
| One place at 55° north | 0° | **58 → 56** (48) | **37 → 36** (31) | 35 (31) | 34 (28) | 29 (24) | 22 (17) |
| One place at 35° north | 0° | **78 → 74** (63) | 45 (38) | 38 (33) | 37 (31) | **30 → 27** (27) | 24 (21) |

Minimum elevation 25°:

| Region | Width | 15/1, 469 to 551 km | 14/1, 806 to 946 km | 41/3, 927 to 1036 km | 27/2, 989 to 1056 km | 13/1, 1183 to 1283 km | 12/1, 1611 to 1647 km |
|---|---|---|---|---|---|---|---|
| Greenland | 62° | 178 ᵍ (126) | 81 ᵍ (57) | 64 (46) | 60 (42) | 45 (31) | 30 (21) |
| Nordic countries to the Pole | 107° | 200 ˢ (152) | 102 ˢ (72) | 85 ˢ (59) | 75 ˢ (54) | 56 (41) | 37 (24) |
| The paper's region | 107° | 200 ˢ (147) | 101 (70) | 85 (57) | 78 (52) | 56 (40) | 36 (24) |
| New Zealand | 13° | **237 → 226** (156) | **99 → 98** (73) | 84 (62) | 80 (61) | 59 (43) | 40 (29) |
| Denmark | 7° | 104 (80) | 55 (44) | 48 (40) | 44 (37) | **37 → 35** (29) | 27 (22) |
| Uganda | 6° | 30 (30) | 17 (17) | 16 (15) | 15 (15) | 13 (13) | 10 (10) |
| Indonesia | 46° | 99 (79) | 47 (35) | 28 (27) | 24 (23) | 18 (17) | 12 (12) |
| One place at 55° north | 0° | **93 → 81** (74) | **48 → 46** (39) | **42 → 40** (35) | **44 → 42** (36) | **34 → 32** (27) | 26 ᵍ (22) |
| One place at 35° north | 0° | **103 → 96** (82) | **48 → 47** (40) | 48 (41) | 45 (39) | 38 (32) | **28 → 27** (24) |

- **A track has another height for each inclination**, over 130 to 190 km from 0 to 180 degrees, so the cells of a
  column are not at one height. Exact heights are in `cases.csv`.
- **The numbers without an arrow are not the smallest of their track.** Above 90 degrees the same track lies higher, and
  fewer satellites can do there. Two were looked at (`other_way_round.csv`), both proven to cover: for Greenland with
  20° on 14/1, 52 satellites at 104.1° and 899 km, where the table has 58 at 858 km; for the paper's region with 25° on
  13/1, 53 at 106.9° and 1268 km, where it has 56 at 1229 km. They save nothing against the band at their own height.
  The other cases were not looked at.
- **A bound can say little.** The 46 for the paper's region on 41/3 leaves out the better inclinations of that track,
  which lie a few kilometres higher. For the track at any height the bound is 37 (`lower_bound_of_track`).
- **27 for the place at 35° is the lower bound itself**, so nothing smaller exists on this track at that height or
  below. Its margin is tiny (0.007°), and with SGP4 it has gaps.
- **Single places by latitude** (`places.csv`, 20°, every 10 degrees from 0 to 80, all four daily tracks): nothing at 0°
  and 80°, 10 % at 10° and 30° on 15 turns, 11 % at 50° on 13 turns; 15 of the 36 cases save satellites.

## Which height

The heights here are those of the circles on which this program puts satellites, in the exact check and in both
propagators. Flown there with SGP4, a satellite is back within 0.1° of where it was after one repetition. Published
orbits count the **mean height** differently: for the same track it is up to 7 km greater near the equator, equal at
54.7 degrees of inclination, and 3 km less over the poles. That is the height to compare with real satellites, and the
one that `docs/real_constellations.md` gives (`src/walkersim/geometry/repeating_track.py`).

## What holding the track costs

From `data/real_constellations/synchronising.csv`, calculated for 547 km: a track stays within 1° for a year if the
**mean height** is right to 36 m, and within 1° for 30 days if it is right to 440 m. Whoever took a height of this page
for the mean height would be kilometres off. The designs here may be off by a part of a degree only. Operators hold mean
heights far better than 36 m, to keep the satellites of a shell in their places, so this cost is small.

## Irregular constellations

A region need not be served by a Walker constellation. Satellites of one shell stay together however they are
placed. Choosing the fewest is a covering problem. It was searched twice:

- **The trial search of this page** (the columns `irregular_...` of the tables, made with commit 1d08cd8). It chose
  from a dense pattern on a grid and asked that every step of the grid be covered without a gap, which wasted about a
  degree of each footprint. So it did not even come back to designs as good as the known Walker ones: 84 satellites
  for Denmark with 20° at 509 km, where the band needs 78.
- **A better search** (`docs/regional_beyond_walker.md`), whose grid only has to find a design, which is then moved
  freely and proven. **Where the two differ, its results count.**

Every design of both is proven to cover. None is proven to be the smallest. The best known irregular designs with
fewer satellites than the best regular one (the trial search has some more at other latitudes, one satellite below the
band: `places.csv`):

| Region | Min. elevation | Height | Band | Best regular | Best irregular | Lower bound | Found by |
|---|---|---|---|---|---|---|---|
| Denmark | 20° | 510 km | 77 | 77 | **72** | 60 | better search |
| One place at 35° north | 20° | 485 km | 78 | 74 | **72** | 63 | better search |
| One place at 35° north | 20° | 629 km, westward | 60 | - | **52** | 48 | trial search |
| One place at 35° north | 20° | 1625 km | 24 | 24 | **21** | 19 | both |
| One place at 35° north | 25° | 487 km | 103 | 96 | **95** | 82 | better search |
| One place at 35° north | 25° | 1197 km | 38 | 38 | **37** | 32 | better search |
| One place at 55° north | 20° | 1223 km | 29 | 29 | **27** | 23 | better search |
| One place at 55° north | 20° | 1640 km | 22 | 22 | **20** | 18 | both |
| One place at 55° north | 25° | 1639 km | 26 | 26 | **24** | 21 | trial search |

- **The gap to the lower bound is certified, and wide.** The bound holds for every constellation with one inclination on
  the track at that height or below. Solving the covering problem with fractions of satellites gives the same bound and
  no better one.
- **How much of a saving is due to the place?** For whole bands the same search found no irregular design that beats the
  smallest Walker constellation: not for the latitudes of 35° and 55° at any size from 18 to 29 satellites, nor for
  Denmark's band. So the savings above are due to the place, as far as a search can tell.
- **Nothing can be taken away from the designs of the tables.** For each that flies on its track, every satellite was
  left out in turn, and the region always had a gap.

## How it was decided

**The same proof as for the band.** The exact check (`docs/certificate.md`) bounds the coverage margin as a function of
latitude, longitude and the phase of the constellation. On a repeating track, a place turns with the Earth by D / R
degrees for each degree of the phase. So the region is another domain of the same function: its latitudes, its
longitudes, and the phases of one whole repetition. The margin changes at most by what the place and the satellites
move, so the bound holds with a larger rate for the phase, and the refereed search for the worst point is used as it is
(`exact_coverage/region_check.py`). No moments are sampled, so none can be missed. "Undecided" means that it gave up
after 2 million points, or that a layout was still open in a range of inclinations of 0.0002 degrees.

**Regional Walker Deltas.** All numbers of planes, phasings, inclinations from 0 to 180 degrees (above 90 the satellites
fly westward, which is another constellation for a region) and places over the Earth are decided. Layouts on many tracks
are ruled out by the argument about wide regions and the band's proven minimum. Layouts on few tracks are decided by a
design that covers, or by gaps that last over ranges of inclination and place (`synthesis/regional/settle.py`). What is
proven:

- In each range of 2 degrees of inclination, the smallest size that covers, if it is below the band's minimum at the
  lowest height of the range. The search ends there.
- Lower in the same range the band may need more, so that a design of the same size or a larger one saves more.
  `walkers_save_at_most` is the proven limit. In 89 of the 92 cases of `cases.csv` in which nothing is saved it is 0; in
  the other three it is 1. Where something is saved, it is at most 2 more than what was found, but for New Zealand at
  25° on 15 turns: 11 are saved, and the limit is 20 of 237.
- One layout, at 20° north, was too close to call, and near the equator the band's minimum is so at a few heights of
  some tracks (`num_heights_undecided`). At every height in the tables above it is proven.

**Walker Stars** were not searched for a narrow region. With S satellites in each plane a Star looks the same to every
box at least 360° D' / (R S) wide, with D' the common divisor of D and S: with 9 or more per plane that is at most 3.4°
on a daily track. So New Zealand, Denmark and Uganda cannot gain from such a Star. For a single place and for the strips
of `widths.csv` up to 2° it is open. The band's minimum does not know Stars with another shift or inclination, which are
smaller at a few heights (`docs/baseline.md`).

**The lower bound** is 1 over the largest share of the time that one satellite can be in view: of one place, or of
several places of the region weighted so that it is largest (`synthesis/regional/share_bound.py`).

**What was checked**

- With all longitudes as the region, deciding every layout in the same way gives the band's minimum, without using it:
  three cases with 22 to 39 satellites, inclinations up to 90 degrees.
- No answer is above the band's minimum or below the lower bound, in any of the 157 rows.
- The worst place and moment of 25 random designs and regions, against 20 000 random samples each with formulas written
  out separately: none was worse.
- Every regional and every irregular design in the tables, against 2 million samples of the package's simulation at
  random places and moments over a whole repetition: no gap. (The default propagator of `walkersim simulate` knows no
  flattening, so it cannot hold a track. The same program code was given an Earth that turns at the rate of the track.)
- The band's minimum beside four of the designs, again with `walkersim synthesize numerical`: 93, 76, 37 and 237.
- Against a side trial and the bounds of task 70, made with other code. Satellites evenly in time on one track, for a
  place at 55° and inclinations up to 90 degrees: 70, 43 and 30 at 15, 14 and 13 turns, exactly as there (the band needs
  71, 42 and 29 at those heights). Its lower bounds for that place are 59, 34, 23 and 17, here 58, 33, 23 and 17; the 1
  is the coarser allowance here. For Denmark all four agree (60, 34, 24, 18). For Greenland this bound is larger (87,
  40, 23, 17 against 58, 33, 23, 17), because it weighs several latitudes together.
- **By an independent referee** with geometry, orbits and searches of their own: 61 of the designs over the full
  repetition, 3 million samples for a place and 20 million for a region, no gap; 200 random constellations of every kind
  on eight tracks against the argument about wide regions, no counterexample; 33 lower bounds, none too high; a search
  for one satellite fewer in twelve cases, none found. The referee found the sentences of an earlier version that said
  more than this, above all about countries that are not boxes.

## What was not searched

- **Inclinations above 90 degrees for the wide regions**, where the same track needs fewer satellites higher up, but for
  the two cases above.
- **The real outline of a region.** New Zealand is also without the Chatham Islands.
- **Ellipses.** Real regional systems at high latitudes use them (Molniya, Tundra), because a satellite hangs over one
  region for hours. They could change the answer, and nothing here speaks about them.
- **Several shells** (`docs/regional_beyond_walker.md`), geosynchronous orbits, and two or more satellites in view.
- **Other tracks**, such as 29/2 or 43/3, and other heights. Single places were looked at only every 10 degrees and at
  35 and 55.
- **Service for a part of the day.** A region that needs coverage for some hours only may be where a repeating track
  gains more.
- **Better irregular designs**: `docs/regional_beyond_walker.md` has them.
- **Drag, failures and spare satellites.** As for the band, the counts are minima of the model.

## The tables

`data/regional_designs/README.md` describes them. To make them again, about five hours on one processor in all (a minute
or two per row, up to 13 near the equator; a search that was stopped goes on where it was):

```bash
uv run walkersim synthesize regional                                    # everything
uv run walkersim synthesize regional --table widths --output runs/regional      # eight minutes
uv run walkersim figure regional-designs --output data/regional_designs/figures
```
