# Does a constellation built for one region need fewer satellites?

The paper and the website cover a region by covering the whole band of its latitudes. `docs/real_constellations.md`
showed that one usual reason for this does not hold: a ground track that repeats can be held. So a constellation could
be built for one region and always pass over it in the same way. This page reports a search for such constellations,
against the smallest ones for the band at the same orbit height and minimum elevation (issue 72, decision D67).

**What is searched.** One shell of circular orbits, one satellite always in view, six repeating tracks. The designs of
the tables lie between 469 and 1741 km. For a region: Walker Deltas at all inclinations from 0 to 180 degrees. For the
band: Walker Deltas, and polar Walker Stars whose neighbouring planes are shifted by half a satellite spacing. A region
is taken in two ways: as a box, all places between two latitudes and two longitudes, as on the website and in the paper;
and by its outline, as a stack of strips of half a degree of latitude, each from its westernmost to its easternmost land.

## The answer

**Against "a band is enough":**

- **A country that is narrow at every latitude can save a sixth, if its outline is followed.** New Zealand with 25°: 198
  satellites where the band needs 237 at 497 km, and 85 where it needs 99 at 827 km. Its box had given 226 and 98. It
  saves something in seven of its twelve cases.
- **Greenland saves satellites in one case of twelve.** With 20° on 15 turns a day, 105 satellites serve its outline
  where the band needs 111 (5 %, 574 km). In the other eleven cases it is proven that no Walker Delta on the track has
  fewer satellites than the band needs at its height. Indonesia's outline saves 2 and 3 satellites in two cases of
  twelve, Denmark's 1 to 3 in four.
- **For a single place, a design of its own can save satellites: up to 13 % in this search.** For one place at 55°
  north, with a minimum elevation of 25° at 506 km, 81 satellites are enough where the band needs 93. For one at 30°
  north, with 20° at 483 km, 68 do and not 76. With slightly other angles, 68 in the same arrangement also serve a strip
  4° of longitude wide.
- **The boxes of narrow regions save less.** New Zealand, 13° wide: 226 satellites where the band needs 237 (25°, 494
  km), and 155 where it needs 158 (20°, 496 km). Denmark, 7° wide: 35 where it needs 37 (25°, 1217 km).
- **24 of the 31 designs for boxes and places that save satellites also hold on more real orbits** (`savings.csv`):
  flown with SGP4, without any correction, they left no gap at ten thousand random moments of the first day, nor of a
  day a month later. The boxes and places named above do, but for the strip of 4°, whose margin is smaller than what
  satellites 7 km lower would lose. The other 7 leave gaps of up to 0.39° of elevation: 55° north with 20° on 15/1 (56 satellites);
  55° north with 20° on 14/1 (36 satellites); 35° north with 20° on 13/1 (27 satellites); 20° north with 20° on 15/1 (45
  satellites); 40° north with 20° on 15/1 (75 satellites); 60° north with 20° on 15/1 (64 satellites); 70° north with
  20° on 13/1 (20 satellites).
- **Of the 14 designs for outlines 9 hold** in the same test, among them both named for New Zealand. **Greenland's does
  not**: its worst elevation is 0.12° below the limit. Nor do Indonesia's two, and two of Denmark's (32 and 26
  satellites).

**For "a band is enough":**

- **The Nordic countries gain nothing, also by their outline**, with the sea up to the Pole or without it (the paper's
  region): 24 cases. In 22 of them it is proven that no Walker Delta on these tracks saves a satellite, in one that none
  saves more than one, and in one a layout was too close to call. From 59.6° north on, the land from Greenland to Finland
  is wider than the distance between tracks. That counts the sea between Greenland and Norway, which was not left out.
- **A region at least as wide as the distance between neighbouring crossings of the track, at every latitude, saves
  nothing.** That distance is 24 to 30° of longitude for tracks that repeat every day, and less for the others. This is a
  proof and not only a search, and it holds for every constellation of one shell, Walker Delta, Walker Star or irregular
  (below). It settles the boxes of Greenland (62° wide), the Nordic countries up to the Pole and the paper's region (107°
  each) and Indonesia (46°).
- **Most boxes of narrow regions save nothing either.** New Zealand, Denmark and Uganda were searched on six tracks with
  two minimum elevations each, 36 cases: in 32 nothing was found, in the other four 1 to 5 %. At most 8 % is possible
  (20 of 237, New Zealand).
- **The saving can also be had with height.** The band needs fewer satellites higher up. For boxes and places, where it
  needs no more than the regional design is 6 to 147 km higher: 16 km for the 226 satellites of New Zealand, 61 km for
  the 81 of the place at 55°, 9 km for Denmark's 35. For outlines it is 1 to 115 km: 16 km for the 105 of Greenland, 46
  km for the 198 of New Zealand and 115 km for its 85. In 18 of the 31 cases of boxes and places the band needs no more
  than the regional design already at a height that the same track has for an inclination above 90 degrees.
- **If only the track is fixed and not the height, the band's design is mostly the smallest too.** Over all inclinations
  from 0 to 180 degrees, Greenland needs 105 satellites on 15/1 with 20° and its band 111; for the Nordic countries it is
  the band's design on every track; for New Zealand with 25° it is 159 against 165 on 15/1 and 80 against 86 on 14/1
  (`smallest_of_track.csv`).
- **It allows no choice of few planes.** On a track that repeats every day, satellites of one plane never follow each
  other on the same track, so a constellation on a single track, as nearly all of these are, has every satellite in a
  plane of its own. In 15 of the 31 cases the band's minimum has that too, so that no plane is lost against it: 81
  planes and 93 for the place at 55°, 226 and 237, 35 and 37. In the others the band takes fewer planes, for example 48
  satellites in 3 planes against 46 in 46. And everywhere the band can be served from few planes for a few satellites
  more, which the region on its single track cannot: 96 satellites in 4 planes against 81 in 81 for the place at 55°,
  252 in 14 against 226 in 226 for New Zealand, 39 in 3 against 35 in 35 for Denmark (`fewer_planes.csv`).

A sentence that the numbers carry: *"For a region that spans the distance between neighbouring ground tracks (24 to 30
degrees of longitude) at all of its latitudes, no constellation of one circular shell needs fewer satellites than for
the whole band, also if the ground track repeats. For the land of the Nordic countries, with the sea between, a search
of Walker Deltas on six repeating tracks found none that does with fewer, and for that of Greenland one case of twelve
that saves 5 %, at equal orbit height. New Zealand, which is at most 5 degrees wide at each latitude, saved up to 16
%."* Sentences that they do **not** carry: "a regional design never needs fewer satellites", and "a band is the best for
Greenland". Where nothing was saved for an outline, the proof is about Walker Deltas on that track; irregular
constellations stay open.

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
- **Real outlines are not so wide everywhere.** Greenland is 1.2° wide at 60° north and wider than 24° only from 68.3° to
  82.6° north. Indonesia has 0.1° at 10.9° south (`outline_widths.csv`, from Natural Earth). They were searched on their
  own, in the next section.

For a Walker Delta on m distinct tracks a box of 360° / (R m) is wide enough, because it looks the same after a turn by
that angle. So only Deltas on few tracks can be better for a narrow region.

## The outline of a country

**How it is taken.** Strips of 0.5° of latitude, each from its westernmost to its easternmost land (Natural Earth, 1:50
million; `src/walkersim/synthesis/regional/outline_strips.csv`). They contain the land of the region's box, so a design
that is proven for the strips is proven for that land. They also contain the sea within each strip, such as that between
Greenland and Norway. North of Greenland, the region up to the Pole has the longitudes of its box. Latitudes without
land, as between New Zealand and its islands in the south, are left out.

**What is proven.** A stack of strips is covered exactly if each strip is, and the exact check for a box decides a
strip. So every design here is proven to cover its strips. On m tracks only the width up to 360° / (R m) counts, and a
Delta on so many tracks that even the narrowest strip is as wide needs as many satellites as for the band. All others
were decided by a gap or a design, as for a box. So where the table has no arrow, **no Walker Delta on that track serves
the strips with fewer satellites than the band needs at the Delta's own height**. That is proven, but for two marks: ᵘ
means that a layout was too close to call, and "≤ 1" that one satellite may be saved. Where there is an arrow, the
design saves the most that was found. More is not possible, unless a number after "≤" says so.

Band's minimum → by the outline, in brackets the lower bound for any constellation with one inclination on this track at
this height or below. The answer for the **box** of the first three regions is the band's minimum, by the argument above.

Minimum elevation 20°:

| Region | 15/1 | 14/1 | 41/3 | 27/2 | 13/1 | 12/1 |
|---|---|---|---|---|---|---|
| Greenland | **111 → 105** (74) | 58 (38) | 48 (31) | 39 (28) | 33 (22) | 22 (16) |
| Nordic countries to the Pole | 140 (92) | 71 (50) | 62 (41) | 52 (37) | 41 (27) | 26 (18) |
| The paper's region | 140 (92; ≤ 1) | 71 (49) | 61 (46) | 52 (36) | 37 (27) | 26 (18) |
| New Zealand | **159 → 155** (94) | **73 → 72** ᵘ (53) | **53 → 52** (36) | 55 (43) | 43 (32) | **30 → 28** (20) |
| Denmark | 77 (60) | **44 → 43** (34) | 38 (32) | 35 (29) | 30 (24) | 22 (18) |
| Uganda | 23 (23) | 15 (14) | 13 (13) | 13 (12) | 11 (11) | 9 (9) |
| Indonesia | **46 → 44** (33) | 23 (23) | 18 (18) | 17 (16) | 14 (13) | 10 (10) |

Minimum elevation 25°:

| Region | 15/1 | 14/1 | 41/3 | 27/2 | 13/1 | 12/1 |
|---|---|---|---|---|---|---|
| Greenland | 178 (116) | 81 (56) | 64 (46) | 60 (41) | 45 (30) | 30 (20) |
| Nordic countries to the Pole | 200 (144) | 102 (64) | 85 (59) | 75 (53) | 56 (40) | 37 (23) |
| The paper's region | 200 (140) | 101 (62) | 85 (57) | 78 (51) | 56 (38) | 36 ᵘ (23) |
| New Zealand | **237 → 198** (143) | **99 → 85** (74; ≤ 19) | 84 (62) | 80 ᵘ (60) | **59 → 54** (41) | 40 (28) |
| Denmark | **84 → 81** (64) | 55 (43) | 48 (40) | 44 (37) | **35 → 32** (28) | **27 → 26** (21) |
| Uganda | 30 (30) | 17 (17) | 16 (15) | 15 (15) | 13 (13) | 10 (10) |
| Indonesia | 99 ᵘ (76; ≤ 3) | **47 → 44** (35) | 28 (27) | 24 (23) | 18 (17) | 12 ᵘ (12) |

- **The height is that of the design** in each cell, as in "The cases" below. So 111 → 105 for Greenland stands beside 129
  at 530 km for the box: the design flies at 103.3° and 574 km, where the band needs 111.
- **The strips matter.** In trials that are not in the tables, strips of 0.25° give the same 105 for Greenland on 15/1
  with 20°. Strips of 1° give nothing, as the southernmost is then 5.6° wide and not 2.3°. On 13/1 with 20°, strips of
  0.25° and of 0.1° still give nothing, with one layout of 30 satellites undecided for 0.1°. Elsewhere finer strips may
  save more.
- **That New Zealand lies aslant is not the reason.** With the same widths, but every strip centred on one meridian, the
  search gives the same 85 for 99 on 14/1 and 54 for 59 on 13/1 (25°; also a trial).

## Which latitudes decide

**What the narrow ends could be worth.** If a band begins further north, it needs fewer satellites (`edges.csv`, each
row at one height):

| Region | Track | Elevation | All of it | 1° less in the south | 2° | 4° | 6° | 8° | 10° | 2° less in the north | 4° |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Greenland | 15/1 | 20° | 111 | 105 | 102 | 90 | 82 | 68 | 62 | 106 | 98 |
| Greenland | 15/1 | 25° | 178 | 175 | 168 | 149 | 140 | 112 | 108 | 175 | 166 |
| Greenland | 13/1 | 20° | 33 | 32 | 30 | 28 | 26 | 23 | 22 | 33 | 33 |
| Greenland | 13/1 | 25° | 45 | 44 | 39 | 39 | 36 | 32 | 30 | 44 | 43 |
| The paper's region | 15/1 | 20° | 140 | 140 | 132 | 125 | 116 | 104 | 90 | 139 | 139 |
| The paper's region | 15/1 | 25° | 200 | 200 | 192 | 178 | 162 | 155 | 139 | 200 | 192 |
| The paper's region | 13/1 | 20° | 37 | 37 | 36 | 33 | 33 | 30 | 28 | 37 | 37 |
| The paper's region | 13/1 | 25° | 56 | 56 | 52 | 48 | 45 | 39 | 36 | 54 | 54 |

So the narrow south of Greenland is where the satellites go: on 15/1 with 20° the band needs 111 satellites from 59.8°
and 68 from 67.8°, from where on the outline is as wide as the distance between tracks. Its narrow north costs little: 5
of the 111 for the last 2°, and none of 33 on 13/1.

**What a regional design gets of it.** `gap_latitudes.csv` has the lowest margin of each design in every strip, for the
longitudes of the region and for all. Where the second one is negative, the gap is there and passes beside the land. It
comes over the land if the tracks are moved.

- **Greenland: only the southernmost half degree.** The 105 satellites cover *all* longitudes from 60.3° to 83.6° north.
  Between 59.8° and 60.3° they have gaps, which pass beside the tip. So this design is one for a band that begins half a
  degree further north, placed so that it takes the tip with it.
- **Indonesia, 15/1 with 20°: the same.** All longitudes from 10.5° south to 6° north; gaps only between 11° and 10.5°
  south.
- **New Zealand: the middle and the north.** The 198 satellites have gaps between 43.1° and 40.6° south and from 38.6°
  to 34.4°, up to 2.4° of footprint deep. The 85 have them from 44.1° to 34.4°, and at the islands in the far south.
  Here it is not only an edge that is relaxed. The country is 0.3 to 5° wide at each latitude, so the gaps can pass
  beside it almost anywhere.
- **Denmark: every latitude**, but for the design with 26 satellites, whose only gaps are in the northernmost 0.2°.

So two kinds of region gained. One is wide and ends in a narrow tip. It saved no more than the last degree of the band
costs: a band that begins at 60.8° needs 105 satellites too. The other is narrow at every latitude. That Greenland is
narrow over eight degrees in the south hardly helped: of the 43 satellites that these cost the band, the design saves 6,
and on the other tracks and with 25° nothing is saved at all.

**Why a wide north spoils it** (a side calculation for Greenland on 13/1 with 20°, not in the tables). A Delta on m
tracks must cover all longitudes wherever the strips are at least 360° / (R m) wide. For those latitudes alone, the
smallest Delta on one track has 24 satellites and that on two tracks 30. On three to thirteen tracks it takes 33 to 42,
no fewer than the 33 for the whole band. So only layouts on one or two tracks could have saved anything, and these leave
gaps elsewhere. One with 29 on a single track comes nearest of those looked at: it lacks 0.8° of footprint, at the tip
and at 75° north at the same time.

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

These are boxes and single places; the outlines are above. Each cell is for **one height**, the one that the design has
on that track. The band's proven minimum at that height comes first. Where a regional Walker Delta is smaller, an arrow
and its size follow, in bold; it was looked for at inclinations from 0 to 180 degrees. Where there is no arrow, the
height is that of the band's own design with an inclination **up to 90 degrees**, and nothing for the region with fewer
satellites was found at any height against the band there. In brackets the lower bound: no constellation with one
inclination, on this track and at this height or below, can have fewer. Turns/days say after how many turns and days the
track repeats.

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
  fewer satellites do there: see the next section.
- **A bound can say little.** The 46 for the paper's region on 41/3 leaves out the better inclinations of that track,
  which lie a few kilometres higher. For the track at any height the bound is 37 (`lower_bound_of_track`).
- **27 for the place at 35° is the lower bound itself**, so nothing smaller exists on this track at that height or
  below. Its margin is tiny (0.007°), and with SGP4 it has gaps.
- **Single places by latitude** (`places.csv`, 20°, every 10 degrees from 0 to 80, all four daily tracks): nothing at 0°
  and 80°, 10 % at 10° and 30° on 15 turns, 11 % at 50° on 13 turns; 15 of the 36 cases save satellites.

## The smallest design of each track

On one track the inclination sets the height. So "the fewest satellites on this track" is another question than "fewer
than the band at the same height". `smallest_of_track.csv` answers it for every row of the tables, over all inclinations
from 0 to 180 degrees: satellites, then the height in km. Where a region's own design is the smallest, it is in bold.

Minimum elevation 20°:

| Region | 15/1 | 14/1 | 41/3 | 27/2 | 13/1 | 12/1 |
|---|---|---|---|---|---|---|
| Greenland, box | 111 (573) | 52 (899) | 42 (1014) | 39 (1078) | 32 (1266) | 22 (1682) |
| Nordic countries to the Pole, box | 144 (565) | 66 (897) | 56 (1016) | 52 (1072) | 37 (1266) | 26 (1646) |
| The paper's region, box | 131 (576) | 66 (897) | 53 (1020) | 50 (1080) | 36 (1268) | 26 (1646) |
| New Zealand, box | 114 (617) | 62 (940) | 53 (1054) | 48 (1113) | 40 (1298) | 30 (1627) |
| Denmark, box | 64 (599) | 40 (914) | 35 (1030) | 32 (1092) | 27 (1280) | 22 (1641) |
| Uganda, box | 17 (659) | 13 (975) | 12 (1089) | 11 (1148) | 10 (1333) | 9 (1611) |
| Indonesia, box | 46 (656) | 17 (975) | 15 (1089) | 14 (1148) | 12 (1333) | 10 (1741) |
| One place at 55° north | **56** (600) | **36** (919) | 32 (1034) | 31 (1095) | 27 (1273) | 20 (1687) |
| One place at 35° north | **57** (632) | 38 (947) | 34 (1060) | 32 (1124) | **27** (1195) | 22 (1713) |
| Greenland, outline | **105** (574) | 52 (899) | 42 (1014) | 39 (1036) | 32 (1266) | 22 (1650) |
| Nordic countries to the Pole, outline | 144 (565) | 66 (898) | 56 (1016) | 52 (1040) | 37 (1266) | 26 (1646) |
| The paper's region, outline | 131 (576) | 66 (898) | 53 (1020) | 50 (1080) | 36 (1268) | 26 (1646) |
| New Zealand, outline | 114 (617) | 62 ᵘ (940) | **52** (1054) | 48 (1113) | 40 (1298) | **28** (1709) |
| Denmark, outline | 64 (600) | 40 (914) | 35 (1030) | 32 (1092) | 27 (1280) | 22 (1641) |
| Uganda, outline | 17 (659) | 13 (975) | 12 (1089) | 11 (1148) | 10 (1333) | 9 (1611) |
| Indonesia, outline | **44** (657) | 17 (975) | 15 (1089) | 14 (1148) | 12 (1333) | 10 (1611) |

Minimum elevation 25°:

| Region | 15/1 | 14/1 | 41/3 | 27/2 | 13/1 | 12/1 |
|---|---|---|---|---|---|---|
| Greenland, box | 161 (572) | 76 (899) | 60 (1016) | 54 (1078) | 42 (1262) | 30 (1682) |
| Nordic countries to the Pole, box | 209 (566) | 100 (894) | 81 (1010) | 71 (1075) | 56 (1264) | 36 (1683) |
| The paper's region, box | 193 (573) | 92 (900) | 78 (1018) | 71 (1076) | 53 (1268) | 35 (1685) |
| New Zealand, box | 165 (621) | 86 (940) | 72 (1055) | 66 (1115) | 53 (1300) | 36 (1710) |
| Denmark, box | 84 (598) | 49 (918) | 44 (1036) | 40 (1091) | **35** (1217) | 27 (1641) |
| Uganda, box | 21 (659) | 15 (975) | 14 (1089) | 13 (1148) | 12 (1333) | 10 (1611) |
| Indonesia, box | 59 (657) | 25 (975) | 20 (1089) | 18 (1148) | 15 (1333) | 12 (1741) |
| One place at 55° north | **75** (603) | **46** (918) | **40** (1036) | 40 (1094) | **32** (1283) | 26 (1697) |
| One place at 35° north | 76 (633) | **47** (946) | 42 (1064) | 40 (1122) | 35 (1308) | **27** (1623) |
| Greenland, outline | 161 (572) | 76 (899) | 60 (1016) | 54 (1078) | 42 (1262) | 30 (1647) |
| Nordic countries to the Pole, outline | 209 (566) | 100 (895) | 81 (1010) | 71 (1075) | 56 (1229) | 36 (1683) |
| The paper's region, outline | 193 (573) | 92 (899) | 78 (1018) | 71 (1076) | 53 (1268) | 35 ᵘ (1685) |
| New Zealand, outline | **159** (611) | **80** (938) | 72 (1055) | 66 ᵘ (1115) | 53 (1300) | 36 (1710) |
| Denmark, outline | **81** (600) | 49 (918) | 44 (1036) | 40 (1091) | **32** (1281) | **26** (1697) |
| Uganda, outline | 21 (659) | 15 (975) | 14 (1089) | 13 (1148) | 12 (1333) | 10 (1611) |
| Indonesia, outline | 59 ᵘ (657) | 25 (975) | 20 (1089) | 18 (1148) | 15 (1333) | 12 ᵘ (1611) |

- **235 of the 241 are proven** to be the smallest Walker Delta of their track for that region, at any inclination. In the
  other six, marked ᵘ where they are in the table, a smaller layout may have been too close to call.
- **It is mostly an orbit above 90 degrees** (209 of 241 rows), up to 190 km higher than the design in "The cases".
- **Mostly the band needs as many there.** In 30 rows it is a design for the region and not for its band. In 12 rows the
  band needs fewer at that height, with an inclination whose own track lies lower.
- **Walker Stars.** In 4 rows, the Nordic countries up to the Pole on 15/1, the polar Star at 90 degrees has fewer
  satellites: 140 and 200 at 551 km. Its satellites repeat their tracks there too. Everywhere else it has as many as the
  Delta or more.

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

A region need not be served by a Walker constellation. Satellites were chosen from a dense Walker pattern of about 130
000 on repeating tracks, as if the others had been taken away. These designs stay in one shell, so they stay together.
Each of them is proven to cover. That no smaller one exists is **not** proven: it is a local search with a fixed number
of steps, at two inclinations per case (whole even degrees, one below and one above 90, where the lower bound leaves
most room), with 1 to 8 satellites in a row on a track for a place, 4 to 8 for a narrow and 5 to 8 for a wide region.
Only tracks that repeat every day were tried.

- **For single places it found a few with fewer satellites than any Walker constellation for the band at their height.**
  At 35° north with 20°: 52 satellites where the band needs 60 at 629 km (13 %), and 21 where it needs 24 at 1625 km. At
  55° north: 20 and not 22 at 1642 km.
- **For regions it found nothing smaller than the band's design**, in 56 cases. For the wide boxes that had to be so, by
  the argument above, unless irregular designs were better for the band as well. For New Zealand, Denmark and Uganda it
  says little: the search did not even come back to designs as good as the known Walker ones (Denmark with 20° at 509
  km: 84 satellites, and the band needs 78).
- **Which one it finds is partly luck.** The stored designs were found with commit 1d08cd8. Since then ties are broken
  in another way, the same on every machine. Made again for eight rows of single places and Denmark, the search came to
  other designs: in five rows they compare with the band as the stored ones do, and in three it did not find again the
  20 for 22 at 55° and the 21 for 24 and 27 for 28 at 35° north (12/1). The stored ones remain proven.
- **How much of the saving for a single place is due to the place is open.** An irregular design might also serve the
  whole band with fewer satellites than the smallest Walker. That was not searched.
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

**The smallest of a track** (`synthesis/regional/smallest_of_track.py`). The inclinations are cut into cells. In each,
the smallest Delta for the band is found at the height of the cell's greatest inclination, where the fewest are needed.
The cell with the fewest satellites is cut further, until its design covers at its own height. Then nothing for the band
is smaller on the track. For narrow regions the layouts on few tracks are settled besides, in every cell, up to that
number.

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
on a daily track. So New Zealand, Denmark and Uganda cannot gain from such a Star. For a single place, for the strips
of `widths.csv` up to 2° and for the outlines, whose strips are narrower, it is open. The band's minimum does not know Stars with another shift or inclination, which are
smaller at a few heights (`docs/baseline.md`).

**The lower bound** is 1 over the largest share of the time that one satellite can be in view: of one place, or of
several places of the region weighted so that it is largest (`synthesis/regional/share_bound.py`).

**What was checked**

- With all longitudes as the region, deciding every layout in the same way gives the band's minimum, without using it:
  three cases with 22 to 39 satellites, inclinations up to 90 degrees.
- No answer is above the band's minimum or below the lower bound, in any of the 241 rows.
- A stack of equal strips has the lowest margin of the box that they make (15 random designs), and the same answer for
  Denmark's box: 35 for 37, and the same smallest size in every cell of inclinations. Strips with all longitudes give the
  band's minimum.
- The designs for outlines that save satellites, with formulas written out separately (an ellipsoid, circles, 400 000
  random places and moments of a whole repetition each, then a descent from the 40 lowest): no gap. The lowest elevations
  are 0.01 to 0.7° above the limit.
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

- **Irregular constellations for an outline.** The proof for the strips is about Walker Deltas. For others there is only
  the lower bound, far below.
- **Whether a design for an outline can spare a satellite.** It was asked for boxes and places only.
- **Outlines finer than strips of half a degree**, and the sea within a strip left out. New Zealand is without the Chatham
  Islands, Norway without Bouvet Island. Land of the Nordic countries outside the paper's box does not count.
- **Ellipses.** Real regional systems at high latitudes use them (Molniya, Tundra), because a satellite hangs over one
  region for hours. They could change the answer, and nothing here speaks about them.
- **Several shells**, geosynchronous orbits, and two or more satellites in view.
- **Other tracks**, such as 29/2 or 43/3, and other heights. Single places were looked at only every 10 degrees and at
  35 and 55.
- **Service for a part of the day.** A region that needs coverage for some hours only may be where a repeating track
  gains more.
- **Better irregular designs**, as said above.
- **Drag, failures and spare satellites.** As for the band, the counts are minima of the model.

## The tables

`data/regional_designs/README.md` describes them. To make them again, about ten hours on one processor in all (a minute
or two per row, up to 20 near the equator; a search that was stopped goes on where it was):

```bash
uv run walkersim synthesize regional                                    # everything
uv run walkersim synthesize regional --table widths --output runs/regional      # eight minutes
uv run walkersim figure regional-designs --output data/regional_designs/figures
```
