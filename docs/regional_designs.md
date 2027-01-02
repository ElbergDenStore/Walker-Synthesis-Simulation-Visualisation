# Does a constellation built for one region need fewer satellites?

The paper and the website cover a region by covering the whole band of its latitudes. Could a constellation do with
fewer that is built for one region and always passes over it in the same way? This page reports a search for low
circular orbits (issues 72 and 73, decision D67). Ellipses and geosynchronous orbits are another answer, in
`docs/regional_ellipses.md`.

| Region | Satellites for the region, and for its band at the same height | Saves | Saves against the band 5 km higher | The band needs no more | Flown with SGP4 |
|---|---|---|---|---|---|
| Greenland, outline | 105 and 111 (20°, 15/1, 574 km) | 6 (5 %) | 1 (1 %) | 16 km higher | has gaps |
| Nordic countries to the Pole, outline | as many | 0 | 0 | – | – |
| The paper's region, outline | as many | 0 | 0 | – | – |
| New Zealand with its far islands, outline | 198 and 237 (25°, 15/1, 497 km) | 39 (16 %) | 37 (16 %) | 46 km higher | no gap found |
| New Zealand's main islands, outline | 46 and 52 (25°, 13/1, 1200 km) | 6 (12 %) | 6 (12 %) | 71 km higher | no gap found |
| Denmark, outline | 32 and 35 (25°, 13/1, 1281 km) | 3 (9 %) | 3 (9 %) | 69 km higher | has gaps |
| Uganda, outline | as many | 0 | 0 | – | – |
| Indonesia, outline | 44 and 47 (25°, 14/1, 807 km) | 3 (6 %) | 3 (6 %) | 23 km higher | has gaps |
| One place at 55° north | 81 and 93 (25°, 15/1, 506 km) | 12 (13 %) | 11 (12 %) | 61 km higher | no gap found |

Only the best case of each region is shown, of twelve: six ground tracks, two minimum elevations. "Saves" compares with
the smallest constellation for the whole band at exactly the height of the design. That number falls in steps as the
height grows, so a design can stand just below a step. What is left 5 km higher is the saving that somebody could use.
Most of what New Zealand saves with its far islands is another matter, as the fourth point below says.

## The answer

**Mostly a band is enough. Where it is not, a country saved about a tenth of the satellites, and a single place up to 13
%.**

- **The Nordic countries and the paper's region gain nothing**, neither as a box nor by the outline of their land: none
  of 48 cases.
- **Greenland gains nothing that can be used.** As a box it is proven to gain nothing. By its outline it saves six
  satellites of 111 in one case of twelve, at 574 km. Less than 1 km higher the band needs 106 and not 111, and one
  satellite is left.
- **A narrow country can gain about a tenth.** New Zealand's main islands save something in six cases of twelve, at best
  46 satellites for 52 (25°, 1200 km). A single place saves up to 13 %: 81 for 93 at 55° north (25°, 506 km).
- **Small islands far away can make it look like more.** All of New Zealand, with the Auckland and Campbell Islands up
  to 5° of latitude further south, takes 198 satellites and its band 237, a sixth. But a band for the main islands alone
  takes 192. What is saved is mostly the cost of the far islands to the band, and not narrowness.
- **Some more height does the same.** For outlines, the band needs no more satellites than the regional design 1 to 115
  km higher.

A sentence that the numbers carry: *"For a region that spans the distance between neighbouring ground tracks (24 to 30
degrees of longitude) at all of its latitudes, no constellation of one circular shell needs fewer satellites than for
the whole band, also if the ground track repeats. In a search of Walker Deltas on six repeating tracks, none was found
that serves the land of the Nordic countries, with the sea between, with fewer. Against the band 5 km higher, the best
design for Greenland saved 1 (1 %) and the best one for New Zealand's main islands, at most 5 degrees wide at each
latitude, 6 (12 %)."* Sentences that they do **not** carry: "a regional design never needs fewer satellites"; "a narrow
country saves a sixth"; "a band is the best for Greenland". Where nothing was saved for an outline, the proof is about
Walker Deltas on that track; irregular constellations stay open.

## Words

- **Band**: all longitudes between two latitudes. **Box**: what lies between two latitudes and two longitudes.
  **Outline**: strips of half a degree of latitude, each from the westernmost to the easternmost land.
- **15/1**: a ground track that repeats after 15 turns of the satellite in 1 day. Day means a turn of the Earth under
  the orbital plane. Its neighbouring crossings of the equator are 360° / 15 = 24° apart, which is "the distance between
  tracks".
- **Its own track**: for each inclination there is one height at which the track repeats, and it grows with the
  inclination, by 130 to 190 km from 0 to 180 degrees.
- **Walker Delta T/P/F**: T satellites in P planes spread over the full circle, with the phasing F. **Walker Star**:
  planes spread over a half circle, here over the poles and shifted by half a satellite spacing. A **layout** is T/P/F
  without the inclination.
- **Footprint**: the area that sees a satellite above the minimum elevation. **Margin**: the angle, seen from the
  Earth's centre, by which every footprint could shrink before a gap opens. 0.01° are 1.1 km on the ground.
- **The band's minimum**: the smallest Walker Delta or Star of these kinds that always covers the band at a height. It
  is proven (`docs/certificate.md`), and it needs no track that repeats.

**What is searched.** One shell of circular orbits, one satellite always in view, six repeating tracks, heights from 469
to 1741 km. For a region: Walker Deltas at all inclinations from 0 to 180 degrees.

## What goes against a band, and what for it

**Against:**

- **New Zealand by its outline** (25°): 198 satellites where the band needs 237 at 497 km, and 85 where it needs 99 at
  827 km. 5 km higher the band needs 235 and 99. Its box had given 226 and 98. It saves something in seven of its twelve
  cases.
- **Most of that is the cost of two far groups of islands.** The main islands end at 47.3° south. An ordinary band for
  them alone, and the design for the outline of the whole country at the same height, need: 130 and 155 (15/1, 20°), 192
  and 198 (15/1, 25°), 61 and 72 (14/1, 20°), 86 and 85 (14/1, 25°), 52 and 54 (13/1, 25°), 26 and 28 (12/1, 20°), 45
  and 52 (41/3, 20°). In six of these seven cases the band for the main islands is the smaller one. Both things are
  needed for the large saving: in a trial with the main islands taken at all longitudes, and only the far ones as
  strips, nothing better than the box's 226 was found on 15/1, and nothing at all on 14/1.
- **The main islands alone** save about a tenth at best: 120 for 135 at 490 km (15/1, 20°), 177 for 198 at 490 km (15/1,
  25°), 47 for 52 at 942 km (14/1, 20°), 70 for 72 at 943 km (14/1, 25°), 46 for 52 at 1200 km (13/1, 25°), 48 for 50 at
  1008 km (27/2, 20°).
- **Denmark by its outline** saves 1 to 3 satellites in four cases of twelve, and one of these is gone 1 km higher.
  Bornholm is no far end: it lies within Denmark's latitudes. It does widen the strips. Without it there is one more
  case, 46 for 50 on 14/1 with 25° (a trial).
- **Indonesia by its outline** saves 2 and 3 satellites in two cases. That is the cost of its southern end again, the
  islands of Rote and Savu: a band from 10.4° south, without them, needs 35 where the design has 44, and 37 where the
  design has 44.
- **For a single place, a design of its own can save up to 13 %.** For one place at 55° north, with 25° at 506 km, 81
  satellites are enough where the band needs 93. For one at 30° north, with 20° at 483 km, 68 do and not 76. With
  slightly other angles, 68 in the same arrangement also serve a strip 4° of longitude wide.
- **The boxes of narrow regions save less.** New Zealand, 13° wide: 226 satellites where the band needs 237 (25°, 494
  km), and 155 where it needs 158 (20°, 496 km). Denmark, 7° wide: 35 where it needs 37 (25°, 1217 km).

**For:**

- **A region at least as wide as the distance between tracks, at every latitude, saves nothing.** That distance is 24 to
  30° of longitude for tracks that repeat every day, and less for the others. This is a proof and not only a search, and
  it holds for every constellation of one shell, Walker Delta, Walker Star or irregular (below). It settles the boxes of
  Greenland (62° wide), the Nordic countries up to the Pole and the paper's region (107° each) and Indonesia (46°).
- **The Nordic outlines save nothing either.** In 22 of 24 cases it is proven that no Walker Delta on these tracks saves
  a satellite, in one that none saves more than one, and in one a layout was too close to call. From 59.6° north on, the
  land from Greenland to Finland is wider than the distance between tracks. That counts the sea between Greenland and
  Norway, which was not left out.
- **Most boxes of narrow regions save nothing.** New Zealand, Denmark and Uganda were searched on six tracks with two
  minimum elevations each, 36 cases: in 32 nothing was found, in the other four 1 to 5 %. At most 8 % is possible (20 of
  237, New Zealand).
- **The saving can also be had with height.** For boxes and places, where the band needs no more than the regional
  design is 6 to 147 km higher: 16 km for the 226 satellites of New Zealand, 61 km for the 81 of the place at 55°, 9 km
  for Denmark's 35. For outlines it is 1 to 115 km: 16 km for the 105 of Greenland, 46 km for the 198 of New Zealand and
  115 km for its 85.
- **Some savings are only a step in the band's minimum.** Of the 51 designs that save satellites, 2 save none against
  the band 1 km higher: 52 for 53 (New Zealand, 41/3), 43 for 44 (Denmark, 14/1). They are marked † below. Greenland's
  six satellites become one.
- **If only the track is fixed and not the height**, the band's design is mostly the smallest Walker Delta too ("The
  smallest Walker Delta of each track").
- **On a single track every satellite has a plane of its own.** On a track that repeats every day, satellites of one
  plane never follow each other on the same track. So it is for 30 of the 31 designs for boxes and places and for 13 of
  the 20 designs for outlines. Greenland's 105 fly on three tracks, in 35 planes. The band can always be served from few
  planes for a few satellites more: 96 satellites in 4 planes against 81 in 81 for the place at 55°, 252 in 14 against
  226 in 226 for New Zealand's box, 39 in 3 against 35 in 35 for Denmark's (`fewer_planes.csv`).
- **With SGP4 not all of them hold**, and three of New Zealand's seven hold only because it is in the south ("Flown with
  SGP4").

![Satellites saved for a single place, by latitude, and satellites needed by a strip at 30 degrees of latitude, by its width](../data/regional_designs/figures/regional_designs.png)

Left: each design is compared with the band at its own height. Every circle is a design that is proven to cover. Where
the circle is filled, it is also proven that no regional Walker Delta on that track saves more; where it is open, it is
the most that was found, and one or two satellites more are possible. Crosses are what a trial search for irregular
constellations found; there is one only where that saves satellites, though all were searched. The dotted line is a
limit that no constellation on the same track can pass at that height or below. Right: the band changes between 76 and
77 because the height of the regional design does.

![The band's minimum about the height of two designs for an outline, and the designs](../data/regional_designs/figures/regional_outlines.png)

The band's minimum is a staircase. Greenland's 105 satellites (left) fly just below a step from 111 to 106. New
Zealand's 85 (right) stay well below the band's line for 115 km.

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

**How it is taken.** Strips of 0.5° of latitude, each from its westernmost to its easternmost land, rounded outwards to
0.1° (Natural Earth, 1:50 million; `src/walkersim/synthesis/regional/outline_strips.csv`). They contain the land of the
region's box in that data, so a design that is proven for the strips is proven for that land. They also contain the sea
within each strip, such as that between Greenland and Norway. North of Greenland, the region up to the Pole has the
longitudes of its box. Latitudes without land, as between New Zealand and its islands in the south, are left out.

**What is not in it.** The Chatham Islands, beyond the 180th meridian. The Snares, Bounty, Antipodes and Three Kings
Islands, which that data does not have; at one point each, both designs for New Zealand named above cover the first
three, but not the Three Kings, where the 198 satellites lack 0.15° of footprint. Norway is without Bouvet Island.

**How exact a coast has to be.** The 198 satellites still cover if every strip is 0.1° wider on each side, and have a
gap at 0.2°. The 85 cover with 0.4°.

**What is proven.** A stack of strips is covered exactly if each strip is, and the exact check for a box decides a
strip. So every design here is proven to cover its strips. On m tracks only the width up to 360° / (R m) counts, and a
Delta on so many tracks that even the narrowest strip is as wide needs as many satellites as for the band. All others
were decided by a gap or a design, as for a box. So where the table has no arrow, **no Walker Delta on that track serves
the strips with fewer satellites than the band needs at the Delta's own height**. That is proven, but for the marks ᵘ
and ≤.

Each cell: the band's minimum → satellites for the outline, both at the height of that design. In brackets the lower
bound: no constellation with one inclination on this track, at this height or lower, has fewer. Without an arrow nothing
was saved at any height, and the cell is at the height of the band's own design up to 90 degrees. Marks: † the saving is
gone 1 km higher; ‡ at most half of it is left there; ᵘ a layout was too close to call; "≤ 19": up to 19 satellites may
be saved, more than was found. For the boxes of Greenland and the two Nordic regions the answer is the band's minimum,
by the argument above.

Minimum elevation 20°:

| Region | 15/1 | 14/1 | 41/3 | 27/2 | 13/1 | 12/1 |
|---|---|---|---|---|---|---|
| Greenland | **111 → 105** ‡ (74) | 58 (38) | 48 (31) | 39 (28) | 33 (22) | 22 (16) |
| Nordic countries to the Pole | 140 (92) | 71 (50) | 62 (41) | 52 (37) | 41 (27) | 26 (18) |
| The paper's region | 140 (92; ≤ 1) | 71 (49) | 61 (46) | 52 (36) | 37 (27) | 26 (18) |
| New Zealand | **159 → 155** (94) | **73 → 72** ᵘ (53) | 53 → 52 † (36) | 55 (43) | 43 (32) | **30 → 28** (20) |
| New Zealand's main islands | **135 → 120** (92) | **52 → 47** (37) | 52 (40) | **50 → 48** (35) | 40 ᵘ (28) | 28 (21) |
| Denmark | 77 (60) | 44 → 43 † (34) | 38 (32) | 35 (29) | 30 (24) | 22 (18) |
| Uganda | 23 (23) | 15 (14) | 13 (13) | 13 (12) | 11 (11) | 9 (9) |
| Indonesia | **46 → 44** (33) | 23 (23) | 18 (18) | 17 (16) | 14 (13) | 10 (10) |

Minimum elevation 25°:

| Region | 15/1 | 14/1 | 41/3 | 27/2 | 13/1 | 12/1 |
|---|---|---|---|---|---|---|
| Greenland | 178 (116) | 81 (56) | 64 (46) | 60 (41) | 45 (30) | 30 (20) |
| Nordic countries to the Pole | 200 (144) | 102 (64) | 85 (59) | 75 (53) | 56 (40) | 37 (23) |
| The paper's region | 200 (140) | 101 (62) | 85 (57) | 78 (51) | 56 (38) | 36 ᵘ (23) |
| New Zealand | **237 → 198** (143) | **99 → 85** (74; ≤ 19) | 84 (62) | 80 ᵘ (60) | **59 → 54** (41) | 40 (28) |
| New Zealand's main islands | **198 → 177** (134) | **72 → 70** (48) | 72 (55) | 64 (48) | **52 → 46** (39) | 36 (26) |
| Denmark | **84 → 81** (64) | 55 (43) | 48 (40) | 44 (37) | **35 → 32** (28) | **27 → 26** (21) |
| Uganda | 30 (30) | 17 (17) | 16 (15) | 15 (15) | 13 (13) | 10 (10) |
| Indonesia | 99 ᵘ (76; ≤ 3) | **47 → 44** (35) | 28 (27) | 24 (23) | 18 (17) | 12 ᵘ (12) |

- **The strips matter.** In trials that are not in the tables, strips of 0.25° give the same 105 for Greenland on 15/1
  with 20°. Strips of 1° give nothing, as the southernmost is then 5.6° wide and not 2.3°. On 13/1 with 20°, strips of
  0.25° and of 0.1° still give nothing, with one layout of 30 satellites undecided for 0.1°. Elsewhere finer strips may
  save more.
- **That New Zealand lies aslant is not the reason.** With the same widths, but every strip centred on one meridian, the
  search gives the same 85 for 99 on 14/1 and 54 for 59 on 13/1 (25°; also a trial).

## Which latitudes decide

**What the ends cost the band** (`edges.csv`, each row at one height). For the widths, the strips count here:
Greenland's are as wide as the distance between tracks on 15/1 from 67.8° to 82.8° north. The land itself is so from
68.3° to 82.6°.

| Region | Track | Elevation | All | 1° less in the south | 2° | 4° | 6° | 8° | 10° | 2° less in the north | 4° |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Greenland | 15/1 | 20° | 111 | 105 | 102 | 90 | 82 | 68 | 62 | 106 | 98 |
| Greenland | 15/1 | 25° | 178 | 175 | 168 | 149 | 140 | 112 | 108 | 175 | 166 |
| Greenland | 13/1 | 20° | 33 | 32 | 30 | 28 | 26 | 23 | 22 | 33 | 33 |
| Greenland | 13/1 | 25° | 45 | 44 | 39 | 39 | 36 | 32 | 30 | 44 | 43 |
| The paper's region | 15/1 | 20° | 140 | 140 | 132 | 125 | 116 | 104 | 90 | 139 | 139 |
| The paper's region | 15/1 | 25° | 200 | 200 | 192 | 178 | 162 | 155 | 139 | 200 | 192 |
| The paper's region | 13/1 | 20° | 37 | 37 | 36 | 33 | 33 | 30 | 28 | 37 | 37 |
| The paper's region | 13/1 | 25° | 56 | 56 | 52 | 48 | 45 | 39 | 36 | 54 | 54 |

So the narrow south of Greenland is where the satellites go: on 15/1 with 20° the band needs 111 from 59.8° and 68 from
67.8°. Its narrow north costs little: 5 of the 111 for the last 2°, and none of 33 on 13/1.

**Without a far end.** The same for the designs that save satellites, if the band leaves out the end that costs most:

| Region | Track | Elevation | Its band | The outline | The band without the end | The end |
|---|---|---|---|---|---|---|
| Greenland | 15/1 | 20° | 111 | 105 | 105 | the tip, south of 60.3° |
| New Zealand | 15/1 | 20° | 159 | 155 | 130 | the Auckland and Campbell Islands |
| New Zealand | 15/1 | 25° | 237 | 198 | 192 | the Auckland and Campbell Islands |
| New Zealand | 14/1 | 20° | 73 | 72 | 61 | the Auckland and Campbell Islands |
| New Zealand | 14/1 | 25° | 99 | 85 | 86 | the Auckland and Campbell Islands |
| New Zealand | 13/1 | 25° | 59 | 54 | 52 | the Auckland and Campbell Islands |
| New Zealand | 12/1 | 20° | 30 | 28 | 26 | the Auckland and Campbell Islands |
| New Zealand | 41/3 | 20° | 53 | 52 | 45 | the Auckland and Campbell Islands |
| Indonesia | 15/1 | 20° | 46 | 44 | 35 | Rote and Savu |
| Indonesia | 14/1 | 25° | 47 | 44 | 37 | Rote and Savu |

Greenland has no far islands: its tip, 59.8° to 60.3°, belongs to the mainland in this data. Denmark, Uganda and the
Nordic countries have no small land far to the north or south of the rest.

**Where the gaps are.** `gap_latitudes.csv` has the lowest margin of each design in every strip, for the longitudes of
the region and for all. Where the second one is negative, the gap is there and passes beside the land. It comes over the
land if the tracks are moved.

- **Greenland: only the southernmost half degree.** The 105 satellites cover *all* longitudes from 60.3° to 83.6° north.
  Between 59.8° and 60.3° they have gaps, which pass beside the tip. So the design is one for a band that begins half a
  degree further north, which needs 105 as well, placed so that it takes the tip with it.
- **Indonesia, 15/1 with 20°: the same.** All longitudes from 10.5° south to 6° north; gaps only between 11° and 10.5°
  south.
- **New Zealand: the middle and the north.** The 198 satellites have gaps between 43.1° and 40.6° south and from 38.6°
  to 34.4°, up to 2.4° of footprint deep. The 85 have them from 44.1° to 34.4°, and at the islands in the far south. The
  country is 0.3 to 5° wide at each latitude, so the gaps can pass beside it almost anywhere.
- **Denmark: every latitude**, but for the design with 26 satellites, whose only gaps are in the northernmost 0.2°.

So there are two ways to gain. One is an end of the region that is small and costs the band much: the tip of Greenland,
the far islands of New Zealand, Rote and Savu. Serving such an end by other means, with an ordinary band for the rest,
saves as much or more in nine of these ten cases, without any track to hold. The other is a region that is narrow at
every latitude, as New Zealand's main islands, which saves about a tenth at best. A wide north spoils both for
Greenland: on 15/1, whatever covers its strips from 67.8° to 82.8° covers these latitudes at all longitudes.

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
on that track. The band's minimum at that height comes first. Where a regional Walker Delta is smaller, an arrow and its
size follow, in bold; it was looked for at inclinations from 0 to 180 degrees. Where there is no arrow, the height is
that of the band's own design with an inclination **up to 90 degrees**, and nothing for the region with fewer satellites
was found at any height against the band there. In brackets the lower bound: no constellation with one inclination, on
this track and at this height or below, can have fewer.

Marks: ˢ the band's design is a Walker Star, and ᵍ it is a Delta that has a gap at the slightly lower height at which
its own track repeats. Both serve the region on a track that does not repeat. † and ‡ as for the outlines.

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

## The smallest Walker Delta of each track

On one track the inclination sets the height. So "the fewest satellites on this track" is another question than "fewer
than the band at the same height". `smallest_of_track.csv` answers it for Walker Deltas and every row of the tables,
over all inclinations from 0 to 180 degrees. Here are only the rows in which the smallest design is one for the region
and leaves gaps elsewhere in its band: satellites, then the height in km. The last column is the smallest design for the
box of a region that was also taken by its outline.

| Region | Elevation | Track | For the region | Its box |
|---|---|---|---|---|
| One place at 55° north | 20° | 15/1 | 56 (600) | – |
| One place at 35° north | 20° | 15/1 | 57 (632) | – |
| One place at 55° north | 25° | 15/1 | 75 (603) | – |
| One place at 55° north | 20° | 14/1 | 36 (919) | – |
| One place at 55° north | 25° | 14/1 | 46 (918) | – |
| One place at 35° north | 25° | 14/1 | 47 (946) | – |
| One place at 35° north | 20° | 13/1 | 27 (1195) | – |
| Denmark, box | 25° | 13/1 | 35 (1217) | – |
| One place at 55° north | 25° | 13/1 | 32 (1283) | – |
| One place at 35° north | 25° | 12/1 | 27 (1623) | – |
| One place at 55° north | 25° | 41/3 | 40 (1036) | – |
| Greenland, outline | 20° | 15/1 | 105 (574) | 111 (573) |
| New Zealand, outline | 25° | 15/1 | 159 (611) | 165 (621) |
| New Zealand, outline | 25° | 14/1 | 80 (938) | 86 (940) |
| New Zealand, outline | 20° | 12/1 | 28 (1709) | 30 (1627) |
| New Zealand, outline | 20° | 41/3 | 52 (1054) | 53 (1054) |
| New Zealand's main islands, outline | 20° | 15/1 | 88 (624) | – |
| New Zealand's main islands, outline | 25° | 15/1 | 120 (626) | – |
| New Zealand's main islands, outline | 20° | 14/1 | 47 (942) | – |
| New Zealand's main islands, outline | 25° | 14/1 | 70 (943) | – |
| New Zealand's main islands, outline | 25° | 13/1 | 44 (1304) | – |
| Denmark, outline | 25° | 15/1 | 81 (600) | 84 (598) |
| Denmark, outline | 25° | 13/1 | 32 (1281) | 35 (1217) |
| Denmark, outline | 25° | 12/1 | 26 (1697) | 27 (1641) |
| Indonesia, outline | 20° | 15/1 | 44 (657) | 46 (656) |

- **246 of the 253 rows are proven** to be the smallest Walker Delta of their track for that region, at any inclination.
  In the others a smaller layout may have been too close to call.
- **It is mostly an orbit above 90 degrees** (221 of the 253), up to 190 km higher than the design in "The cases". There
  the band needs fewer satellites as well: for Greenland's box with 20° on 14/1, 52 at 899 km and not 58 at 858 km.
- **At that height the band can need fewer still.** In 12 rows it does, with another inclination, whose own track lies
  lower.
- **Walker Stars are not in it.** For the Nordic countries up to the Pole on 15/1 the polar Star has fewer satellites
  than the smallest Delta: 140 and 200 at 551 km, against 144 and 209 at 565 and 566 km. Its satellites repeat their
  tracks there too. In all other rows the Star at 90 degrees has as many as the Delta or more.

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

**An outline** is a stack of strips, and each strip is a region like a box. A gap in one strip settles as many places of
the constellation over the Earth as that strip is wide.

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
  25° on 15 turns: 11 are saved, and the limit is 20 of 237. For outlines the limits are in the table.
- For boxes and places one layout, at 20° north, was too close to call, and for outlines those marked ᵘ. Near the
  equator the band's minimum is undecided at a few heights of some tracks (`num_heights_undecided`). At every height in
  the tables above it is proven.

**Walker Stars** were not searched for a narrow region. With S satellites in each plane a Star looks the same to every
box at least 360° D' / (R S) wide, with D' the common divisor of D and S: with 9 or more per plane that is at most 3.4°
on a daily track. So New Zealand, Denmark and Uganda cannot gain from such a Star. For a single place, for the strips of
`widths.csv` up to 2° and for the outlines, whose strips are narrower, it is open. The band's minimum does not know
Stars with another shift or inclination, which are smaller at a few heights (`docs/baseline.md`).

**The lower bound** is 1 over the largest share of the time that one satellite can be in view: of one place, or of
several places of the region weighted so that it is largest (`synthesis/regional/share_bound.py`).

## What was not searched

- **Irregular constellations for an outline.** The proof for the strips is about Walker Deltas. For others there is only
  the lower bound, far below.
- **Whether a design for an outline can spare a satellite.** It was asked for boxes and places only.
- **Outlines finer than strips of half a degree**, and the sea within a strip left out. Land of the Nordic countries
  outside the paper's box does not count.
- **Ellipses.** Real regional systems at high latitudes use them (Molniya, Tundra), because a satellite hangs over one
  region for hours. They are another answer, searched in `docs/regional_ellipses.md`.
- **Several shells**, and two or more satellites in view.
- **Other tracks**, such as 29/2 or 43/3, and other heights. Single places were looked at only every 10 degrees and at
  35 and 55.
- **Service for a part of the day.** A region that needs coverage for some hours only may be where a repeating track
  gains more.
- **Better irregular designs**, as said above.
- **Drag, failures and spare satellites.** As for the band, the counts are minima of the model.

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

## Flown with SGP4

The proof is for circles. SGP4 is the usual model of real satellites: the height swings by some kilometres within each
turn. The designs of `savings.csv` were flown with it without air drag and without any correction, on the first day and
on a day a month later. "Holds" means here that **no gap was found on these two days**. The search looks from a grid of
places at 10 000 random moments of the day, and goes down from the lowest moments of the 80 worst places. So the numbers
are the lowest found and not proven.

- **24 of the 31 designs for boxes and places hold.** The others, with the elevation that they lack: One place at 55°
  north, 15/1, 20° (56 satellites, 0.09°); One place at 55° north, 14/1, 20° (36 satellites, 0.08°); One place at 35°
  north, 13/1, 20° (27 satellites, 0.12°); 20° north, 15/1, 20° (45 satellites, 0.39°); 40° north, 15/1, 20° (75
  satellites, 0.17°); 60° north, 15/1, 20° (64 satellites, 0.07°); 70° north, 13/1, 20° (20 satellites, 0.15°). The 68
  satellites for the strip of 4° have gaps too.
- **15 of the 20 designs for outlines hold.** The others, with the elevation that they lack: Greenland, 15/1, 20° (105
  satellites, 0.25°); Denmark, 13/1, 25° (32 satellites, 0.13°); Denmark, 12/1, 25° (26 satellites, 0.09°); Indonesia,
  15/1, 20° (44 satellites, 0.27°); Indonesia, 14/1, 25° (44 satellites, 0.09°).
- **Three of New Zealand's seven hold only because it is in the south.** The Earth is not the same north and south of
  the equator (J3), and orbits that are begun as circles then run about 4 km higher over the south than designed and 5
  to 7 km lower over the north. How far the lowest elevation of the designs for its outline is above the limit, and that
  of the same designs for a mirror image of the country in the north: 155 satellites +0.17° and -0.02°; 198 satellites
  +0.08° and -0.28°; 72 satellites +0.34° and +0.07°; 85 satellites +0.49° and +0.15°; 54 satellites +0.56° and +0.28°;
  28 satellites +0.61° and +0.45°; 52 satellites +0.13° and -0.09°. On circles the mirror image is exactly as good.
- **Small margins are small.** The 198 satellites have 0.0037° on circles. They get a gap when flown 300 m lower, or
  with 0.01° more inclination.

## What was checked

- With all longitudes as the region, deciding every layout in the same way gives the band's minimum, without using it:
  three cases with 22 to 39 satellites, inclinations up to 90 degrees.
- No answer is above the band's minimum or below the lower bound, in any of the 253 rows.
- A stack of equal strips has the lowest margin of the box that they make (15 random designs), and the same answer for
  Denmark's box: 35 for 37, and the same smallest size in every cell of inclinations. Strips with all longitudes give
  the band's minimum.
- The designs for outlines that save satellites, with formulas written out separately (an ellipsoid, circles, 400 000
  random places and moments of a whole repetition each, then a descent from the 40 lowest): no gap. The lowest
  elevations are 0.01 to 1.1° above the limit.
- The worst place and moment of 25 random designs and regions, against 20 000 random samples each with formulas written
  out separately: none was worse.
- Every regional and every irregular design in the tables, those of `smallest_of_track.csv` too, against 2 million
  samples of the package's simulation at random places and moments over a whole repetition: no gap. (The default
  propagator of `walkersim simulate` knows no flattening, so it cannot hold a track. The same program code was given an
  Earth that turns at the rate of the track.)
- The band's minimum beside four of the designs, again with `walkersim synthesize numerical`: 93, 76, 37 and 237.
- Against a side trial and the bounds of task 70, made with other code. Satellites evenly in time on one track, for a
  place at 55° and inclinations up to 90 degrees: 70, 43 and 30 at 15, 14 and 13 turns, exactly as there (the band needs
  71, 42 and 29 at those heights). Its lower bounds for that place are 59, 34, 23 and 17, here 58, 33, 23 and 17; the 1
  is the coarser allowance here. For Denmark all four agree (60, 34, 24, 18). For Greenland this bound is larger (87,
  40, 23, 17 against 58, 33, 23, 17), because it weighs several latitudes together.
- **By an independent referee, before there were outlines**, with geometry, orbits and searches of their own: 61 of the
  designs over the full repetition, 3 million samples for a place and 20 million for a region, no gap; 200 random
  constellations of every kind on eight tracks against the argument about wide regions, no counterexample; 33 lower
  bounds, none too high; a search for one satellite fewer in twelve cases, none found. The referee found the sentences
  of an earlier version that said more than this, above all about countries that are not boxes.
- **By a second referee, for the outlines**, again with their own code: the 14 designs for an outline that save
  satellites, but for those of the main islands, which were added later, have no gap, and their margins agree to
  0.0003°. The strips of Greenland and New Zealand, made again from the land, agree but for one that cut 0.011° off the
  Auckland Islands, which is corrected. 21 102 random Deltas gave no counterexample to the argument about tracks. In
  three cases without a saving no design with one satellite fewer was found, and five of the smallest designs of a track
  cover. Not checked by anyone else: that the designs with a saving are the smallest, and the trials. This referee found
  what an earlier version of this page overstated: that New Zealand saves a sixth because it is narrow, and that
  Greenland's saving is worth more than a few hundred metres of height.

## The tables

`data/regional_designs/README.md` describes every column, how to fly a design from its row, and how each table is made.
A row that is in the folder is not made again, so the first command makes everything from nothing in a new folder:

```bash
uv run walkersim synthesize regional --output runs/regional                            # about twelve hours
uv run walkersim synthesize regional --output runs/widths --table widths               # eight minutes
uv run walkersim figure regional-designs --output data/regional_designs/figures        # and regional-outlines
uv run python -m walkersim.synthesis.regional.outlines                                 # the strips and widths of the land
```
