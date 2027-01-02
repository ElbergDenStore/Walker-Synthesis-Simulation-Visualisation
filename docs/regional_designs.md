# Does a constellation built for one region need fewer satellites?

All kinds of design for a region, side by side: [`regional.md`](regional.md).

The paper and the website cover a region by covering the whole band of its latitudes. Could a constellation do with
fewer that is built for one region and always passes over it in the same way? This page reports a search for low
circular orbits (issues 72 and 73, decision D67). Ellipses and geosynchronous orbits are another answer:
`docs/regional_ellipses.md`. How everything was decided and checked is in `data/regional_designs/README.md`.

A region is taken by its **outline**: the latitudes of its land in strips of half a degree, each from the westernmost to
the easternmost land. **15/1** is a ground track that repeats after 15 turns in 1 day. **SGP4** is the usual model of
real satellites; the designs themselves are proven for perfect circles.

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

Of the twelve cases of each region, six tracks with two minimum elevations, the table has the one that saves the largest
share of the band's satellites 5 km higher. Why 5 km: the band's minimum falls in steps as the height grows, and a
design can stand just below a step. Real satellites swing by about as much about their circle.

## The answer

**Mostly a band is enough.** Eight regions were searched by the outline of their land, in 96 cases. 20 of these save
satellites at equal height. 13 are left if the design must also show no gap when flown with SGP4, and must still save
against the band 5 km higher: twelve for New Zealand, and one for Denmark (81 satellites for 84).

- **New Zealand** with all its islands: 198 satellites for 237 (25°, 497 km). But an ordinary band for the main islands
  alone needs 192 there. So most of the saving is what two small groups of islands 3 to 5° further south cost the band.
  For **the main islands** alone the best is 46 satellites for 52 (25°, 1200 km). It is a constellation for the band
  from 44.7° S to 34.4° S, which needs 46 too, placed so that it takes the south with it.
- **Being narrow is not enough.** Uganda is 4 to 5° wide at most latitudes and gains nothing, and Denmark's largest
  saving has gaps with SGP4. And New Zealand is helped by being in the south: in the north seven of its 13 designs would
  have a gap.
- **Greenland, the Nordic countries and the paper's region gain nothing that can be used.** The last two save nothing at
  all, as a box or by their outline: none of 48 cases. Greenland's only design with a saving has 105 satellites for 111,
  at 574 km. 1 km higher the band needs 106, and with SGP4 the design has gaps. As a box Greenland is proven to gain
  nothing.
- **A single place** saves up to an eighth. At 55° north 81 satellites do for 93 (25°, 506 km), 13 %. 20 of the 27
  designs for a single place with a saving are left by the same two tests.
- **Some more height does the same** as a regional design: 6 to 77 km for the main islands of New Zealand, 1 to 115 km
  for all outlines.

A sentence that the numbers carry: *"For a region that spans the distance between neighbouring ground tracks (24 to 30
degrees of longitude) at all of its latitudes, no constellation of one low circular shell needs fewer satellites than for
the whole band, also if the ground track repeats. In a search of Walker Deltas on six repeating tracks for eight regions
by the outline of their land, 13 of 96 cases gave a design that needs fewer than the band 5 km higher and showed no gap
when flown with SGP4. For New Zealand it saved up to 37 (16 %), and up to 6 (12 %) without its islands in the far south;
for Denmark 3 (4 %); and nothing for Greenland, the Nordic countries, Uganda and Indonesia."* They do **not** carry "a
regional design never needs fewer satellites", nor "a narrow country saves a tenth".

## Words

- **Band**: all longitudes between two latitudes. **Box**: what lies between two latitudes and two longitudes.
- **Distance between tracks**: 360° / 15 = 24° at the equator for 15/1, from one northward crossing to the next one
  beside it. A "day" is a turn of the Earth under the orbital plane.
- **Height and inclination**: a track repeats only at one height for each inclination, because the flattened Earth turns
  the orbital plane, and how fast depends on both. From 0 to 180 degrees of inclination that height grows by 130 to 190
  km.
- **Walker Delta**: planes spread over the full circle; above 90 degrees of inclination its satellites fly westward.
  **Walker Star**: planes over the poles, spread over a half circle, with the satellites of one plane half a spacing
  ahead of those of the next. A **layout** is the number of satellites, planes and the phasing between planes.
- **Margin**: the angle, seen from the Earth's centre, by which every satellite's footprint could shrink before a gap
  opens. 0.01° is 1.1 km on the ground.
- **The band's minimum**: the smallest Walker Delta or Star of these kinds that always covers the band at a height. It
  is proven (`docs/certificate.md`), and needs no track that repeats.

## How much is left a little higher

![The band's minimum about the height of two designs for an outline, and the designs](../data/regional_designs/figures/regional_outlines.png)

The green line is the band's proven minimum, calculated every 0.5 km (left) and every 1 km (right) and drawn with the
larger number in between. The vertical axes do not begin at 0. Greenland's design stands just below a step; that for New
Zealand's main islands does not. Three of all 51 savings are gone 5 km higher: 52 for 53 (New Zealand, 41/3), 43 for 44
(Denmark, 14/1), 26 for 27 (Denmark, 12/1).

**Planes.** On a track that repeats every day, satellites of one plane never follow each other on the same track. So 43
of the 51 designs with a saving have as many planes as satellites. A band can be served from few planes for a few
satellites more, for example the place at 55° from 96 satellites in 4 planes against 81 in 81 (`fewer_planes.csv`).

![Satellites saved for a single place, by latitude, and satellites needed by a strip at 30 degrees of latitude, by its width](../data/regional_designs/figures/regional_designs.png)

Left: single places on two of the four tracks that were searched, each design against the band at its own height. Every
circle is proven to cover. Where it is filled, no regional Walker Delta on that track saves more; where it is open, one
or two satellites more are possible. Crosses are irregular constellations from a trial search, on either track, shown
where they save something. No constellation on the same track can pass the dotted line at that height or below. Right:
the wider the strip, the less is saved, and nothing from half the distance between tracks on.

## Wide regions: why nothing can be saved

After each turn of the satellites, all of them stand among their orbits as before, and the Earth has turned on by 360° D
/ R under them (R turns in D days). So whatever a place sees, another one on the same latitude sees one turn later.
After a whole repetition that has happened at R longitudes, 360° / R apart. A gap anywhere in the band therefore comes
over every region that holds one of these longitudes at the latitude of the gap.

- **So a region that is 360° / R wide at every one of its latitudes is covered exactly if its band is.** This is a
  proof, for every constellation of one height and one inclination, also an irregular one, as long as the Earth's field
  is alike at all longitudes. It settles the boxes of Greenland, the Nordic countries, the paper's region and Indonesia.
- **At every latitude** matters. Greenland is 1.2° wide at 60° north and wider than 24° only from 68.3° to 82.6° north.
  Therefore the outlines were searched.
- A Walker Delta on m different tracks repeats itself after 360° / (R m), so that only Deltas on few tracks can be
  better for a narrow region.

## The outline of a country

The land is that of Natural Earth, 1:50 million, and each strip also holds the sea within it, such as that between
Greenland and Norway. Left out are New Zealand's Chatham, Snares, Bounty, Antipodes and Three Kings Islands and Norway's
Bouvet Island. The 198 satellites still cover if every strip is 0.1° wider on each side, and not at 0.2°. Lower strips
could save more; for Greenland, half as low ones gave the same in the two cases tried.

**Every design is proven to cover its strips. Where there is no arrow, it is proven that no Walker Delta on that track,
at any inclination, serves the strips with fewer satellites than the band needs at the Delta's own height.** The marks
say where that is open.

Each cell: the band's minimum → satellites for the outline, at the height of that design. Without an arrow it is the
band's minimum at the height of its own design up to 90 degrees. In brackets a lower bound: on this track, at this
height or lower, no constellation has fewer. Bold: something is still saved 5 km higher. † nothing is. ‡ at most half
is. ᵘ a layout was too close to call. ≤ 19: so many may be saved, more than was found.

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
| New Zealand's main islands | **198 → 177** (134) | **72 → 70** ‡ (48) | 72 (55) | 64 (48) | **52 → 46** (39) | 36 (26) |
| Denmark | **84 → 81** (64) | 55 (43) | 48 (40) | 44 (37) | **35 → 32** (28) | 27 → 26 † (21) |
| Uganda | 30 (30) | 17 (17) | 16 (15) | 15 (15) | 13 (13) | 10 (10) |
| Indonesia | 99 ᵘ (76; ≤ 3) | **47 → 44** (35) | 28 (27) | 24 (23) | 18 (17) | 12 ᵘ (12) |

## Where the gaps are

Every design that saves has gaps, and they pass beside the region. Of the 20 designs for an outline, eight have gaps
only at an end of the region's latitudes, seven also in the middle, and five at most latitudes. Three of the first kind
have exactly as many satellites as a band for the other latitudes needs. `kinds.csv` has the exact latitudes:

| Region | Case | Satellites | Gaps at some longitude | Longest range without | Its band needs |
|---|---|---|---|---|---|
| Greenland | 15/1, 20° | 105 for 111 | at an end | 60.3° N to 83.6° N | 105 |
| New Zealand's main islands | 15/1, 25° | 177 for 198 | at an end | 46.2° S to 39.3° S | 141 |
| New Zealand's main islands | 14/1, 25° | 70 for 72 | at an end | 47° S to 34.4° S | 68 |
| New Zealand's main islands | 13/1, 25° | 46 for 52 | at an end | 44.7° S to 34.4° S | 46 |
| New Zealand's main islands | 27/2, 20° | 48 for 50 | at an end | 46.7° S to 34.4° S | 46 |
| Denmark | 12/1, 25° | 26 for 27 | at an end | 54.6° N to 57.6° N | 26 |
| Indonesia | 15/1, 20° | 44 for 46 | at an end | 10.5° S to 6° N | 36 |
| Indonesia | 14/1, 25° | 44 for 47 | at an end | 10.2° S to 6° N | 35 |
| New Zealand | 15/1, 20° | 155 for 159 | in the middle | 49° S to 42° S | 99 |
| New Zealand | 15/1, 25° | 198 for 237 | in the middle | 52.6° S to 42.7° S | 162 |
| New Zealand | 14/1, 20° | 72 for 73 | in the middle | 42.7° S to 35.5° S | 52 |
| New Zealand | 13/1, 25° | 54 for 59 | in the middle | 40.1° S to 35.5° S | 42 |
| New Zealand | 12/1, 20° | 28 for 30 | in the middle | 52.6° S to 43.4° S | 24 |
| New Zealand | 41/3, 20° | 52 for 53 | in the middle | 46.4° S to 34.4° S | 45 |
| New Zealand's main islands | 14/1, 20° | 47 for 52 | in the middle | 43.5° S to 36.5° S | 46 |
| New Zealand | 14/1, 25° | 85 for 99 | at most latitudes | 51° S to 44° S | 68 |
| New Zealand's main islands | 15/1, 20° | 120 for 135 | at most latitudes | 46.8° S to 41.5° S | 95 |
| Denmark | 15/1, 25° | 81 for 84 | at most latitudes | 54.6° N to 55° N | 78 |
| Denmark | 14/1, 20° | 43 for 44 | at most latitudes | – | – |
| Denmark | 13/1, 25° | 32 for 35 | at most latitudes | – | – |

So there are three ways to save:

- **An end of the region.** The design is one for a shorter band, or not much more, and takes the end with it because of
  where its tracks lie. Greenland's has gaps only beside the last half degree of its southern tip.
- **Far islands.** All designs for the whole of New Zealand, and those for Indonesia with the islands of Rote and Savu
  in the south. The band without these islands, at the same height:

| Region | Track | Elevation | Its band | The outline | The band without the end | The end |
|---|---|---|---|---|---|---|
| New Zealand | 15/1 | 20° | 159 | 155 | 130 | the Auckland and Campbell Islands |
| New Zealand | 15/1 | 25° | 237 | 198 | 192 | the Auckland and Campbell Islands |
| New Zealand | 14/1 | 20° | 73 | 72 | 61 | the Auckland and Campbell Islands |
| New Zealand | 14/1 | 25° | 99 | 85 | 86 | the Auckland and Campbell Islands |
| New Zealand | 13/1 | 25° | 59 | 54 | 52 | the Auckland and Campbell Islands |
| New Zealand | 12/1 | 20° | 30 | 28 | 26 | the Auckland and Campbell Islands |
| New Zealand | 41/3 | 20° | 53 | 52 | 45 | the Auckland and Campbell Islands |
| Indonesia | 15/1 | 20° | 46 | 44 | 35 | Rote and Savu |
| Indonesia | 14/1 | 25° | 47 | 44 | 37 | Rote and Savu |

- **A region narrow at most latitudes**: Denmark, and New Zealand's 120 and 85 satellites. Here the gaps pass beside the
  land almost anywhere.

In eight of these nine cases a band that leaves the islands out needs no more satellites than the design. Whatever
serves the islands then comes on top. In Greenland the narrow south costs the band most, but little of it can be saved:
the band needs 111 satellites from 59.8° N and 68 from 67.8° N, on 15/1 with 20° (`edges.csv`).

## Why so little

- **The time in view hardly grows.** The best orbit for a place turns back near its latitude, and there the tracks of
  many turns pass side by side. So the best track gives a place only a few percent more time than one that does not
  repeat (`docs/real_constellations.md`, section 8).
- **What can be saved is overlap.** A band must be covered at every longitude at once, and then many satellites are in
  view twice somewhere. For a place or an end of a region the hand-overs can be arranged better. On many tracks that is
  lost again: the 129 satellites for Greenland's band fly on 129 tracks, and 0.2° of longitude are as demanding as the
  whole Earth.

## Boxes and single places

The same as above for the boxes of narrow regions and for two places. The boxes of Greenland, the Nordic countries, the
paper's region, Indonesia and Uganda save nothing in any case (`cases.csv`). ˢ: the band's design is a Walker Star; ᵍ:
it has a gap at the slightly lower height at which its own track repeats. Both serve the region without a track that
repeats.

Minimum elevation 20°:

| Region | 15/1 | 14/1 | 41/3 | 27/2 | 13/1 | 12/1 |
|---|---|---|---|---|---|---|
| New Zealand | **158 → 155** (108) | 73 (57) | 59 (44) | 55 (43) | 43 (33) | 30 (23) |
| Denmark | 77 ᵍ (60) | 44 (36) | 38 (32) | 35 (29) | 30 (24) | 22 (18) |
| One place at 55° north | **58 → 56** (48) | **37 → 36** (31) | 35 (31) | 34 (28) | 29 (24) | 22 (17) |
| One place at 35° north | **78 → 74** (63) | 45 (38) | 38 (33) | 37 (31) | **30 → 27** (27) | 24 (21) |

Minimum elevation 25°:

| Region | 15/1 | 14/1 | 41/3 | 27/2 | 13/1 | 12/1 |
|---|---|---|---|---|---|---|
| New Zealand | **237 → 226** (156) | **99 → 98** (73) | 84 (62) | 80 (61) | 59 (43) | 40 (29) |
| Denmark | 104 (80) | 55 (44) | 48 (40) | 44 (37) | **37 → 35** (29) | 27 (22) |
| One place at 55° north | **93 → 81** (74) | **48 → 46** (39) | **42 → 40** (35) | **44 → 42** (36) | **34 → 32** (27) | 26 ᵍ (22) |
| One place at 35° north | **103 → 96** (82) | **48 → 47** (40) | 48 (41) | 45 (39) | 38 (32) | **28 → 27** (24) |

Of the 36 cases in `places.csv`, a place at every tenth degree of latitude with 20° on four tracks, 15 save satellites:
none at 0° and 80°, and at most 11 %, at 50°.

## If only the track is fixed

Then the height is free, and the question is which Walker Delta is the smallest on the track at any inclination
(`smallest_of_track.csv`). For 246 of the 253 rows it is proven to be the smallest Walker Delta. 221 lie above 90
degrees. There a saving can shrink: on 13/1 with 25° the main islands of New Zealand need 44 satellites at 1304 km, and
their band 45 at that height. Only for the Nordic countries up to the Pole on 15/1 is the polar Star at 90 degrees
smaller still: 140 and 200 satellites for 144 and 209.

## Irregular constellations

A region need not be served by a Walker constellation. Satellites of one shell stay together however they are
placed. Choosing the fewest is a covering problem. It was searched twice:

- **The trial search of this page** (the columns `irregular_...` of the tables, made with commit 1d08cd8). It chose
  from a dense pattern on a grid and asked that every step of the grid be covered without a gap, which wasted about a
  degree of each footprint. So it did not even come back to designs as good as the known Walker ones: 84 satellites
  for Denmark with 20° at 509 km, where the band needs 78.
- **A better search** (`docs/regional_beyond_walker.md`), whose grid only has to find a design, which is then moved
  freely and proven. **It replaces** the trial search for the regions and
  tracks in the table below that it is named for. The other stored irregular designs stand only from the trial search.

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
  the track at that height or below. Solving the covering problem with fractions of satellites gives the same bound.
- **How much of a saving is due to the place?** At 1230 km and above, with 18 to 29 satellites, the same search found no
  irregular design for a whole band that beats the smallest Walker constellation (the latitudes of 35° and 55°, and
  Denmark's band with 25°). So there the savings seem due to the place. For the larger designs lower down it was not
  tested.
- **They cost planes, and some do not fly.** Each has one satellite per plane. Flown with SGP4, no gap was found for the
  21, 72 and 95 at 35°; Denmark's 72 has one from the first day.
- **Of the regular designs, none can spare a satellite.** This was asked for the boxes and single places of `cases.csv`,
  `places.csv` and `widths.csv` whose design flies on its track: every satellite was left out in turn, and there was always
  a gap. It was not asked for the outlines.

## How it was decided

The exact check that proves coverage of a band (`docs/certificate.md`) bounds the margin at every latitude, longitude
and moment. On a repeating track a region is only another set of these, so the same proof holds for it, strip by strip,
and no moments are sampled. All layouts, inclinations and places over the Earth are decided: those on many tracks by the
argument about wide regions and the band's minimum, the others by a design that covers or by gaps that last over ranges
of inclination and place. The README says what is proven in each column, and where a layout stayed open.

## Flown with SGP4

Without air drag and without correction, on the first day and a day a month later. "No gap found" means just that: the
search goes down from the lowest of 10 000 random moments at each of the 80 worst places, and proves nothing.

- **15 of the 20 designs for outlines and 24 of the 31 designs for boxes and places show no gap.** `savings.csv` has the
  worst elevation of each.
- **New Zealand is helped by being in the south.** Begun as circles, the orbits run about 4 km higher than designed over
  the south and 5 to 7 km lower over the north, because the Earth's halves are unequal (J3). All 13 designs for New
  Zealand hold. For a mirror image of the country in the north, seven of them have a gap: three of the seven for the
  whole country and four of the six for the main islands. The 46 satellites of the first table hold in both. On circles
  both hemispheres are alike.
- The 198 satellites have a margin of 0.0037° on circles. A gap opens when they fly 300 m lower, or with 0.01° more
  inclination.

## What was not searched

- **Irregular constellations and Walker Stars for an outline.** The proofs for outlines are about Walker Deltas.
- **Several shells**, two or more satellites in view, other tracks such as 29/2, and service for a part of the day.
- **Finer strips**, the sea within a strip left out, and whether a design for an outline can spare a satellite.
- **Better irregular designs**, as said above. **Drag, failures and spare satellites**: the counts are minima of the
  model.

## Height, and holding the track

The heights are those of the circles on which this program puts satellites. The mean height of published orbits is up to
7 km greater near the equator and 3 km less over the poles for the same track, and a track stays within 1° for a year if
that is right to 36 m (`docs/real_constellations.md`). Operators do better than that, so holding the track costs little.

## What was checked, and the tables

Two referees with programs of their own found no gap in any design that they flew and no counterexample to the argument
about wide regions. Nobody else has checked that the designs are the smallest, nor the designs for New Zealand's main
islands. What was done, trial by trial, how to fly a design from its row, and how to make each table again:
`data/regional_designs/README.md`.
