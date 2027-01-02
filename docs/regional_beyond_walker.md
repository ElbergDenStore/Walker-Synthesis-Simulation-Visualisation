# What could serve a region with fewer satellites than one Walker shell?

All kinds of design for a region, side by side: [`regional.md`](regional.md).

`docs/regional_designs.md` asked whether a Walker constellation built for one region saves satellites against the
smallest one for the whole band of its latitudes. This page goes on from there (issue 76, decision D68) with two ideas:

- **two shells**, one for the high latitudes of a region and one for the low;
- **irregular constellations**: satellites of one shell that do not form a Walker pattern.

All orbits are circles. One satellite is always in view. A region is a box of latitudes and longitudes. Every design in
the tables is proven to cover by the exact check, and was looked at again with a simulation that shares no formula of
visibility with it.

**Words.** The *band* of a region is all longitudes of its latitudes, and its *minimum* the smallest Walker constellation for it
(`docs/regional_designs.md`). A track *15/1* closes after 15 turns of the satellite and one day. A *train* is a number of
satellites that follow each other on one track at equal distances. The *margin* of a design is the angle by which every
footprint could shrink. A *saving* is counted against the band at the height of the design and, in the text, 5 km higher
(decision D71), because the band's minimum falls in steps.

## The answer

**Against "a band is enough":**

- **One place can save satellites, also when the design is flown.** At 35° north with 20° of elevation, 21 satellites do from
  1625 km where the band needs 24 (and 24 5 km higher), and 72 from 485 km where it needs 78 (77 5 km higher). Flown with SGP4 without
  any correction, no gap was found on the five days looked at, up to the 30th. With 25°, 95 do and not 103 (101 5 km higher), with
  little to spare.
- **Two regions save some on perfect circles, and not when flown as they are.** Denmark (20°, 510 km) takes 72 irregular
  satellites where its band needs 77, also 5 km higher; Chile (20°, 831 km) 104 and not 110. With SGP4 the lowest point for Denmark is
  0.28° below the minimum elevation, for Chile 0.03°.
- **Planes in step are a way for two shells to help each other.** 34 satellites at 900 km and 26 at 1200 km serve Denmark's band (25°)
  though neither shell does alone. That is proven. They still cost a third more than one shell.

**For "a band is enough":**

- **Two Walker shells that slip past each other in planes and in satellites cost more than one**: at least 6 to 89 % more, by
  band and height. That is proven for the bands and heights looked at. The cheapest pairs met cost 10 to 91 % more. It does not hold
  for shells whose planes turn alike; the cheapest of those was not searched.
- **Shells in full step, planes and satellites, have little room at high latitudes**, by an estimate. Where they have some, for New
  Zealand and Chile, a search found no pair that is worth it. That is not a proof.
- **The savings cost planes.** Every irregular design here has one satellite per plane. The band's 24 at 1625 km fly in 12 planes,
  its 78 at 485 km in 26, its 110 for Chile in 55.
- **Height does the same.** The band needs no more than the 72 for Denmark from 23 km higher, than the 72 at 35° from 37 km, and
  than the 21 from 129 km.
- **Most searches found nothing**: 12 of 19 cases for irregular designs.

**Open:** whether the savings are due to the region or to being irregular, at the sizes where they are largest; the best pair
with planes in step; and what lies between the best designs and the lower bounds (72 and 60 for Denmark, 21 and 19 for the
place at 35°).

## Two shells

### Three ways to be in step, or not

Two things can slip between two shells: their orbital planes, because the flattened Earth turns each at a rate that depends on
height and inclination, and their satellites along the orbits, because lower ones go around faster. So there are three cases:

- **both slip**: in general;
- **only the satellites slip**: two heights whose inclinations are matched so that the planes turn alike;
- **nothing slips for good**: *locked* shells, which are back in the same places together after some days.

The issue began with this idea: give each shell a ground track that repeats after the same number of days, and the shells return to
each other whatever their heights and inclinations. **That is not so.** A track repeats after D turns of the Earth *under the
orbital plane*, and the plane itself turns. So two tracks "of one day" do not last equally long. A shell at 502 km and 56° (15
turns) and one at 850 km and 70° (14 turns) differ by 8 minutes a day. In that time a satellite of the second moves 29° along its
orbit. Both shells hold their tracks, but after some days they have met in every possible way.

Two shells on such tracks are locked only if their planes turn alike as well. Below 90° a higher shell then needs a smaller
inclination, above 90° a greater one. So for each pair of tracks there is one free angle and not two:

| Lower shell, 15 turns a day | Partner with 14 turns | with 13 turns | with 12 turns |
|---|---|---|---|
| 50°, 495 km | 40.9°, 821 km | 25.9°, 1188 km | none |
| 55°, 501 km | 47.6°, 826 km | 36.6°, 1193 km | 14.4°, 1612 km |
| 60°, 507 km | 54.0°, 832 km | 45.6°, 1199 km | 32.5°, 1617 km |
| 70°, 520 km | 66.3°, 845 km | 61.4°, 1212 km | 54.8°, 1630 km |
| 80°, 535 km | 78.2°, 861 km | 76.0°, 1228 km | 73.0°, 1645 km |
| 90°, 551 km | 90°, 878 km | 90°, 1245 km | 90°, 1663 km |

`docs/real_constellations.md` (section 7) found the same pairs without tracks, as shells that "meet again after whole
turns". Here they also meet again over the same place.

**How this differs from OneWeb.** OneWeb flies twelve planes at twelve heights, 1175 to 1219 km, at nearly 88°. So close
to the pole a plane hardly turns, and what is left is taken away by slightly different inclinations. That keeps its
*planes* in step, the second of the three cases. Its satellites are not: a plane 4 km higher falls behind by some degrees a day. The locked pairs here keep both, but only in the sense of
a timetable: during the day the satellites of one shell run past those of the other, and after one day all of them are
over the same places again.

### Both slip: a pair costs more than one shell (proven)

If planes and satellites both slip, every position of one shell meets every position of the other sooner or later. So if at some
latitude the first shell alone leaves a gap now and then, and the second one too, the two gaps come together one day. Hence **each
latitude must be served by one of the shells alone.** They cannot help each other; they can only share out the band.

That question is settled by the proven minima for the parts: one shell serves the band up to some latitude and another one from
there. At equal heights the numbers of satellites are added. At different heights a satellite higher up is worth more, so each
number is divided by what one shell of that height needs for the whole band:

    cost = n₁ / N₁ + n₂ / N₂.

From a cost of 1 on, one of the two single shells is at least as cheap, whatever a satellite costs at each height. This is
the measure that is kindest to the pair: at equal prices, Greenland's 65 + 17 cost 1.71 times the 48 of one shell, and not 1.21.
It counts satellites and not planes or launches. (Comparing with the band's minimum at the lower height would call every
second shell a saving, because a higher orbit needs fewer satellites anyway.)

| Band | Min. elevation | Heights of the two shells | Alone | Cheapest pair met | Cost | Proven, if both slip: none below |
|---|---|---|---|---|---|---|
| Greenland | 25° | 1200 and 1200 km | 48 | 44 up to 80.3°, 15 from there | 1.23 | 1.22 |
| Greenland | 25° | 900 and 1200 km | 76 or 48 | 65 up to 78.8°, 17 from there | 1.21 | 1.20 |
| Greenland | 25° | 1200 and 900 km | 48 or 76 | 45 up to 82.5°, 18 from there | 1.17 | 1.17 |
| Nordic countries to the Pole | 25° | 1200 and 1200 km | 62 | 57 up to 83.1°, 13 from there | 1.13 | 1.12 |
| Nordic countries to the Pole | 25° | 900 and 1200 km | 96 or 62 | 84 up to 80.2°, 15 from there | 1.12 | 1.11 |
| Nordic countries to the Pole | 25° | 1200 and 900 km | 62 or 96 | 57 up to 83.1°, 17 from there | 1.10 | 1.09 |
| New Zealand | 25° | 1200 and 1200 km | 59 | 46 up to 45.2°, 42 from there | 1.49 | 1.49 |
| New Zealand | 25° | 900 and 1200 km | 88 or 59 | 63 up to 43.4°, 45 from there | 1.48 | 1.47 |
| New Zealand | 25° | 1200 and 900 km | 59 or 88 | 46 up to 45.2°, 60 from there | 1.46 | 1.46 |
| Denmark | 25° | 1200 and 1200 km | 38 | 37 up to 56.2°, 35 from there | 1.90 | 1.89 |
| Denmark | 25° | 900 and 1200 km | 52 or 38 | 50 up to 56.2°, 35 from there | 1.88 | 1.88 |
| Denmark | 25° | 1200 and 900 km | 38 or 52 | 36 up to 54.8°, 50 from there | 1.91 | 1.88 |
| Greenland | 20° | 500 and 500 km | 137 | 125 up to 80.6°, 34 from there | 1.16 | 1.15 |
| New Zealand | 20° | 500 and 500 km | 158 | 106 up to 43.5°, 106 from there | 1.34 | 1.29 |
| Nordic countries to the Pole | 20° | 500 and 500 km | 168 | no real pair: 168 for all of it, and a second shell for the Pole | 1.11 | 1.06 |

- **Every pair costs more than one shell.** That is proven for every border (`synthesis/beyond_walker/split_band.py`), for shells
  that are Walker constellations of the families of the band's minimum (`band_minimum.py`).
- **The reason:** each shell has to begin with what a single latitude needs, and that is most of what the band needs.
- **Not settled by this:** shells with planes in step (next section); one shell for both edges of a band and the other for its
  middle; shells on held tracks for parts of a narrow region; three shells and more.

### Only the satellites slip: shells can help each other

If the planes turn alike, the planes of one shell stand still among those of the other. A place then has a latitude *and* a
longitude among the planes, and one of the shells alone must serve it there. The next place along the same latitude may be
served by the other shell. So two shells can take turns around the Earth, and the proof above does not hold for them. An earlier
version of this page said it did. An independent referee found the counterexample:

| For Denmark's band, 25° | 900 km | 1200 km | Cost | Margin |
|---|---|---|---|---|
| two planes across two others | 34 satellites in 2 planes, 61.163° | 26 in 2 planes, 56.25°, nodes 90° further east | **1.34** | 0.0003° |
| the same with more to spare | 36 in 2 planes, 61.575° | 26 in 2 planes, 56.75°, nodes 90° further east | 1.38 | 0.016° |

Here it is **proven** that both pairs cover at every offset between the satellites of the two shells
(`exact_coverage/planes_in_step.py`, `tests/exact_coverage/test_planes_in_step.py`), and that neither shell does alone. The planes are
held in step by J2 alone in this calculation. The cheapest pair that shares out the band at these heights costs 1.88.

**The best pair of this kind was not searched.** The referee looked for half a minute each and found nothing below 1.34 for Denmark, 1.48 for
New Zealand and 1.38 for Greenland. So whether a pair can cost less than one shell is open.

### What a mixture of inclinations could give at best

One inclination serves the latitudes just below where its orbits turn back most. In a wide band the other latitudes set
the number of satellites, and the best served ones have too many. Several inclinations can even that out. The lower bound
below counts only time in view: with one inclination for all satellites, and with any mixture
(`synthesis/regional/mixture_bound.py`). It is proven, and it holds for the whole band and every constellation whose
satellites pass all longitudes alike. As numbers of whole satellites the bounds are rounded up.

| Band | 500 km, 20° | 500 km, 25° | 1200 km, 20° | 1200 km, 25° |
|---|---|---|---|---|
| Greenland | 94 → 75 (-21 %) | 138 → 104 (-25 %) | 23 → 23 | 32 → 31 (-4 %) |
| Nordic countries to the Pole | 119 → 85 (-29 %) | 173 → 119 (-31 %) | 29 → 28 (-5 %) | 42 → 35 (-17 %) |
| The paper's region | 113 → 84 (-26 %) | 165 → 119 (-28 %) | 28 → 27 (-6 %) | 41 → 35 (-14 %) |
| New Zealand | 107 → 98 (-8 %) | 155 → 133 (-14 %) | 31 → 30 (-1 %) | 41 → 40 (-2 %) |
| Denmark | 62 → 62 | 82 → 82 | 24 → 24 | 30 → 30 |
| Uganda | 22 → 22 | 27 → 27 | 11 → 11 | 13 → 13 |
| Indonesia | 46 → 46 | 62 → 61 | 13 → 13 | 17 → 17 |

So there is room in principle, for wide bands low down. Overlapping as evenly as one shell does takes locked shells, and
those cannot choose their inclinations freely.

### Locked shells

**An estimate of what they could save.** For each pair of tracks the free inclination was tried in steps of 2°, below 90°. The
number is the cost of the cheapest mixture of the two shells by their time in view, if the pair came as near to its lower bound as
one shell does to its own. **It is an estimate and not a limit**: it divides by lower bounds and not by what a shell really needs, and
the grid makes it 2 to 4 % too high. Chile (17.5 to 55.9° south, 9° wide) is added because it is narrow and spans many
latitudes, which is where two shells could help most.

| Band, 20° / 25° | 15 and 14 turns | 15 and 13 | 14 and 13 | 14 and 12 | 13 and 12 |
|---|---|---|---|---|---|
| Chile | 0.99 / 0.99 | 0.86 / 0.87 | 0.98 / 0.99 | 0.90 / 0.87 | 0.98 / 0.98 |
| New Zealand | 0.93 / 0.94 | 0.98 / 0.96 | 0.98 / 0.96 | 1.00 / 0.99 | 1.01 / 0.99 |
| Greenland | 1.05 / 1.02 | 1.02 / 1.01 | 1.02 / 1.02 | 1.00 / 1.01 | 1.00 / 1.01 |
| Nordic countries to the Pole | 1.04 / 1.02 | 1.04 / 1.03 | 1.00 / 1.02 | 1.01 / 1.00 | 1.01 / 1.01 |
| Denmark | 1.00 / 1.02 | 1.00 / 1.01 | 1.01 / 1.02 | 1.01 / 1.01 | 1.01 / 1.01 |

The referee calculated the same without the grid error: 0.92 / 0.90 for New Zealand, 0.84 / 0.83 and 0.88 / 0.85 for Chile, 0.99 / 0.97 for
Greenland, 0.99 / 0.99 for the Nordic countries and 1.00 / 1.00 for Denmark, each for the best tracks.

**At high latitudes the lock leaves little room**: by these numbers at most 3 % for Greenland. One would like 67° and 83° there at 500 km,
and a shell of 67° whose planes turn as slowly as those of one at 83° would have to fly above 3000 km. What the lock allows are two
shells of nearly the same inclination, and they help little more than one. Further south there is room: about 10 % for New
Zealand with 15 and 14 turns, and 12 to 17 % for Chile with tracks two turns apart.

**What was found** in the two cases with most room that are not too large for the search, for 20° of elevation, with 1000
tries each. The lower shell had 50 to 60° in whole degrees; each shell had at most 12 trains, of the same number of satellites in
both; costs began at 0.8:

| Region | Tracks | Alone (band) | Both shells | Lower shell alone, same search | Higher shell alone, same search |
|---|---|---|---|---|---|
| New Zealand | 15 and 14 turns | 158, 73 | nothing below a cost of 1; the best try has a gap of 0.43° | **155** cover, cost 0.98 | nothing; gap of 0.13° with 72 |
| Chile | 14 and 12 turns | 110, 42 | nothing below a cost of 1; the best try has a gap of 0.76° | **104** cover, cost 0.95 | nothing; gap of 1.15° with 40 |

So **no pair was found that is worth it**, and the same search with the same effort does better with one shell. It is not proven
that none exists: a pair has far more ways to be put together, so 1000 tries say less about it.

The 104 satellites for Chile are 8 trains of 13 at 831 km and 53°, where the band needs 110. They were found on the side and
are proven to cover, with a margin of 0.0046° only. With SGP4 they have a gap.

## Irregular constellations

### The covering problem

**What must be covered** is every place of the region at every moment of one repetition of the track. **What covers it**
are satellites, each given by its track and its place along it. Choosing the fewest is a covering problem. Its size
decides whether a search can work, and two things make it small:

- **Groups.** A design is put together from k equal parts, each moved by two angles of its own. For a region on a track a
  part is a *train*: g satellites at equal distances on one track. The picture over the region then repeats g times as
  often. For a whole band a part is any Walker Delta of g satellites, and the picture repeats after the shifts that lead
  from one of its satellites to another. N = k g; ways to divide N are drawn at random, with at most 40 parts. So for more than
  40 satellites it was never tried to place each one for itself. With k = 1 the design is a Walker
  constellation again. With g = 1 every satellite stands for itself.
- **A coarse grid that need not be right.** Places lie at most 4° apart (at least 4 from edge to edge), moments and
  positions of the candidates 1.5°. For Denmark on 13 turns with 16 satellites per train that is 16 places x 196 moments
  = 3 136 points, and 18 tracks x 196 positions = 3 528 candidate trains; with single satellites it is 50 080 points and
  56 340 candidates. Gaps between the points are not seen on this grid.

Then four steps: a local search chooses k parts that leave as little open as possible; an optimiser moves the parts and
the inclination freely until samples first 3° and in the end 0.08° apart show no gap; the best tries get some kicks; and
the exact check decides. Where it meets a gap, that point joins the samples. So **the grid only has to find a design, and
never vouches for one**.

The trial search of `regional_designs.md` asked for more: on its grid of 1° each step had to be covered without a gap. That
threw away about a degree of every footprint, which is why it came to 84 satellites for Denmark where a Walker needs 78.

### The lower bound, and why solving the relaxation does not improve it

The usual bound for a covering problem comes from its relaxation, in which a tenth of a satellite may be chosen. Here the
relaxation can be solved by thought. If some fractions cover everything, then the same fractions spread evenly over all
positions along the tracks cover everything too, because the problem looks the same at every moment. Then only the share of
the time counts for which a satellite on each track is in view. So **the relaxation gives the bound of
`share_bound.py`, and nothing better**. SciPy's linear solver confirmed it on a grid for the place at 55° (12 turns, 20°,
68° of inclination): 17.206 with single satellites, and 1 / share is 17.206.

What could give more is a proof with whole satellites. On the same grid SciPy's integer solver (HiGHS) came from 17.2 to
18 in 400 seconds, and its best design had 978 satellites. So it is no way to designs, and a slow one to bounds; the
package does not use it. (Tried once, outside the package, which also leaves no solver threads behind.)

**What the bound is a bound on.** All constellations of circular orbits on this track with one inclination, at the height
in the table or below, regular or not: not only those drawn from the candidates. It says nothing about a mixture of
inclinations or other tracks.

### Regions

| Region | Min. elevation | Track | Band's minimum | Best regular | Best irregular | Lower bound | Nearest miss below |
|---|---|---|---|---|---|---|---|
| One place at 55° north | 25° | 13/1, westward | 34 | 32 | none found | 27 | 31, 0.30° |
| One place at 35° north | 25° | 13/1 | 38 | 38 | **37** (37 x 1, 1197 km) | 32 | 35, 0.03° |
| Denmark | 25° | 13/1 | 37 | 35 | none found | 29 | 33, 0.52° |
| New Zealand | 25° | 13/1 | 59 | 59 | none found | 40 | 58, 0.03° |
| One place at 55° north | 20° | 12/1 | 22 | 22 | **20** (10 x 2, 1640 km) | 18 | 19, 1.00° |
| One place at 35° north | 20° | 12/1 | 24 | 24 | **21** (21 x 1, 1625 km) | 19 | 20, 0.93° |
| Denmark | 20° | 12/1 | 22 | 22 | none found | 18 | 21, 0.05° |
| New Zealand | 20° | 12/1 | 30 | 30 | none found | 21 | 28, 0.54° |
| One place at 55° north | 25° | 15/1 | 93 | 81 | none found | 74 | 78, 0.24° |
| One place at 35° north | 25° | 15/1 | 103 | 96 | **95** (19 x 5, 487 km) | 82 | 92, 0.04° |
| Denmark | 25° | 15/1 | 104 | 104 | none found | 79 | 98, 0.02° |
| One place at 55° north | 20° | 13/1 | 29 | 29 | **27** (3 x 9, 1223 km) | 23 | 26, 0.53° |
| One place at 35° north | 20° | 13/1 | 30 | 27 | none found | 25 | 26, 0.93° |
| Denmark | 20° | 13/1 | 30 | 30 | none found | 24 | 28, 0.28° |
| New Zealand | 20° | 13/1 | 43 | 43 | none found | 30 | 42, 1.06° |
| One place at 55° north | 20° | 15/1, westward | 58 | 56 | none found | 48 | 55, 0.03° |
| One place at 35° north | 20° | 15/1 | 78 | 74 | **72** (12 x 6, 485 km) | 63 | 69, 0.16° |
| Denmark | 20° | 15/1 | 77 | 77 | **72** (6 x 12, 510 km) | 60 | 70, 0.67° |
| Denmark | 25° | 13/1, westward | 35 | -ᵇ | none found | 28 | 32, 0.04° |

Each row is for the height of its design (`irregular.csv`); "best regular" is the regional Walker design of `regional_designs.md`, and
the band's minimum is that at the height of the irregular design, or of the track where there is none. In brackets: how many
trains of how many satellites. *Nearest miss*: of the smaller sizes tried, the one whose best try came nearest, and by what angle every
footprint would have to grow for it. It is the result of a search and not a limit.

| Design found | Planes | Band: satellites in planes | Band 5 km higher | Band needs as few from | Lowest point with SGP4 against the limit, day 0 and day 30 |
|---|---|---|---|---|---|
| Chile, 20°, 831 km: **104** | 104 | 110 in 55 | 110 | +54 km | -0.02°, -0.04° |
| Denmark, 20°, 510 km: **72** | 72 | 77 in 77 | 77 | +23 km | -0.28°, -0.29° |
| New Zealand, 20°, 496 km: **155** | 155 | 158 in 79 | 158 | +7 km | +0.33°, +0.33° |
| One place at 35° north, 20°, 485 km: **72** | 72 | 78 in 26 | 77 | +37 km | +0.40°, +0.41° |
| One place at 35° north, 25°, 487 km: **95** | 95 | 103 in 103 | 101 | +30 km | +0.19°, +0.12° |
| One place at 35° north, 25°, 1197 km: **37** | 37 | 38 in 38 | 38 | +14 km | -0.05°, -0.05° |
| One place at 35° north, 20°, 1625 km: **21** | 21 | 24 in 12 | 24 | +129 km | +0.84°, +0.81° |
| One place at 55° north, 20°, 1223 km: **27** | 27 | 29 in 29 | 29 | +14 km | -0.06°, -0.09° |
| One place at 55° north, 20°, 1640 km: **20** | 20 | 22 in 2 | 22 | +38 km | -0.05°, -0.03° |

- **Denmark with 20° at 510 km: 72 satellites and not 77.** No regular design for it is smaller than the band's, and the trial search had 84.
- **For the place at 35°, 21 satellites stand out**: 3 fewer also 5 km higher, the band needs 129 km more height for as few, and
  they keep 0.8° of elevation to spare with SGP4. This is the most robust design of the page.
- **For the best regular designs of the places nothing smaller was found**: 81 satellites at 55° on 15 turns (bound 74), 56 (bound 48), 32 (bound
  27), and 27 at 35° on 13 turns.
- **New Zealand**: nothing found on 12 and 13 turns. On 15 turns, where its regular designs save, irregular ones were not searched: one size
  takes some ten minutes there, and there are about 70 between the bound and the best design.
- **Many misses are small.** Denmark comes within 0.02 to 0.05° with 98 satellites for 104, 21 for 22 and, flown westward, 32 for 35.
- **The gap to the lower bound stays wide**: 72 against 60 for Denmark, 21 against 19 and 20 against 18 for the places at 1630 km. The bound would
  need that two satellites are never in view at once. The 21 come nearest: two are in view for 12 % of the day.
- **Older designs.** The trial search of `regional_designs.md` has one that saves more: 52 satellites for the place at 35° from 629 km,
  flown westward, where the band needs 60. This height was not searched again here.

ᵇ The band's minimum above 90 degrees of inclination, at about 1280 km; no regular design was searched there.

![Ground tracks and satellites in view of the 21 satellites for one place at 35° north](../data/beyond_walker/figures/irregular_place.png)

![Ground tracks and satellites in view of the 72 satellites for Denmark](../data/beyond_walker/figures/irregular_denmark.png)

In both figures: left, the ground tracks of all satellites over one day, and the region (a star or a box); a dot is a satellite at the first
moment, and most satellites are outside the map. Right, how many satellites stand high enough over the worst place of the region in
the first four hours, with the shares for the whole day above it. For the single place nearly all tracks run in one bundle that crosses it
both ways. For Denmark five of the six trains fly on tracks close together, and the sixth on one half-way between them.

### Does an irregular constellation serve the whole band with fewer satellites?

The designs for places and regions above may owe their savings to the region, or just to being irregular. So the same search
was made for whole bands, but **only for 18 to 29 satellites above 1230 km**. The largest savings have 72, 95 and 104 satellites at 485 to
831 km, and there no irregular constellation was looked for in the band. At one height the comparison is a matter of luck, because the smallest Walker constellation falls
in steps. So for each number of satellites N the lowest height was taken from which a Walker constellation of N or fewer serves
the band (proven, to 1 km), and N irregular satellites were looked for 5 to 6 km below it, where every Walker constellation
needs more (`band_from_lower.csv`).

**None was found**, in any of 28 cases: 18 to 28 satellites for the latitude of 55° and 20 to 29 for that of 35° (20°, heights from
1230 to 1890 km), and 23 to 29 for Denmark's band (25°, from 1530 km). Some share a height, so these are 24 heights.

**The search would have seen them.** As a control it was asked for the same numbers 5 km *above* the Walker heights, without
being told the Walker design. It found one in 26 of 28 cases, in some the Walker constellation itself and in others one put
together from two to nine parts. (The two misses, 19 satellites at 55° and 24 for Denmark, are numbers for which the smallest
Walker constellation has one satellite fewer.) The control was made once and is not in the tables. It shows that the search finds designs at or near a Walker pattern. It does not
show that it would find one far from any.

**What this says.** For a single latitude at 1230 km and above, and for Denmark's band at 25°, being irregular gave no satellite, where for
the place at 35° from 1625 km it gave three. A Walker constellation of 21 serves that whole latitude only from 1754 km. So at these sizes
the saving seems to be due to the place. **For the larger savings lower down, and for wide bands, this was not tested.**

The band's minimum knows Walker Stars with one shift only (`band_minimum.py`). Stars with another one are smaller at a few heights
(`docs/baseline.md`). They would have counted as irregular here; for these narrow bands none appeared.

## How long the designs keep covering

Flown with SGP4 from the same places and never corrected. On days 0, 7, 14, 21 and 30 the highest satellite was looked at from a grid of 9 x 9
places (one for a single place) at 10 000 random moments, and then followed downwards from the 80 worst (`sgp4_flight.py`). What is found is the lowest point
of those days and not a proof; the days between were not looked at. `savings.csv` has all five.

- **No gap found:** 21 and 72 satellites for the place at 35° (at least 0.8° and 0.4° to spare), 95 for it with 25° (0.1°), and New Zealand's 155
  (0.33°), which save 3 of 158; the band needs as few from 7 km higher.
- **Gaps on most or all days:** Denmark's 72 (0.28° too low; for 0.7 % of the time by the referee's calculation), Chile's 104 (0.03°), 20 and 27 for the place at 55°, 37 for the one
  at 35°.

The lowest point hardly changes over the month. SGP4 lets satellites swing by some kilometres about the circle of the design, and that is
there from the first day.

Holding a track takes the mean height right to 440 m for 1° in 30 days, and to 36 m for 1° in a year
(`docs/real_constellations.md`, section 7). Locked shells need more: their planes must turn alike, which adds the
inclination of the second shell.

## How it was decided

- **Regions and bands** by the refereed branch and bound (`exact_coverage/region_check.py`, `worst_point.py`). A band of an
  irregular design is checked at all longitudes and phases up to the shifts of its group.
- **Two locked shells** by the same search (`exact_coverage/locked_shells.py`). Each shell has a margin with a proven rate
  at which it can change. A point is covered if any shell covers it, so its margin is the largest of theirs, and the
  largest of several functions changes no faster than the fastest of them. Two equal shells that share the satellites of
  one Walker constellation give the margin of that constellation, and no random sample of random pairs was below the bound
  (`tests/exact_coverage/test_locked_shells.py`).
- **Two shells with planes in step** by boxes of latitude and of longitude among the planes: one shell must serve each box at all its phases
  (`exact_coverage/planes_in_step.py`).
- **A simulation** with the package's propagator, an Earth that turns at the rate of each shell's track, and the elevation
  counted from the vertical of each place: 200 places and 10 000 random moments for each design, no gap.
- **The misses** in the tables are those of the best try. Where samples showed a gap of 0.02° or less, the exact check was asked; deeper ones are as the
  samples have them. They are not proven to be the smallest possible. That a size was not found proves nothing.
- **The rows were made while the search was still being improved** (`data/beyond_walker/README.md`). The designs are checked as they are stored. A
  row made again can have another design or another miss, and the seed is not stored with it. Denmark's 72 was found from each of five
  seeds, which is in no table.

## What was not searched

- **The best pair of shells with planes in step**, for any band. Nor shells of one height at the inclinations i and 180° - i, whose satellites keep in
  step while their planes slip.
- **Irregular constellations for whole bands below 1230 km**, where the largest savings of this page are.
- **Real outlines** (issue 73). The rows for Denmark and New Zealand should be made again for them. Single places, the shares
  of a band and the whole bands do not depend on outlines.
- **Greenland, the Nordic countries, the paper's region and Indonesia as regions.** As boxes they are wider than the tracks
  are apart, so for one shell they are their bands. Irregular designs for those bands were not searched.
- **Single satellites placed each for itself** in designs of more than 40.
- **Uganda**, where the Walker minimum is at the lower bound or one above it on all tracks that repeat daily.
- **Locked shells** for other regions, other inclinations, tracks of two and three days, three shells, and shells above 90°.
- **Trains of different lengths** in one design, and trains together with single satellites.
- A lower bound with whole satellites.

## The tables

`data/beyond_walker/README.md` describes them. To make them again, some hours on one processor; a search that was stopped
goes on where it was:

```bash
uv run walkersim synthesize beyond-walker
uv run walkersim synthesize beyond-walker --table splits
uv run walkersim figure irregular-place --output data/beyond_walker/figures
uv run walkersim figure irregular-denmark --output data/beyond_walker/figures
```
