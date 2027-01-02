# What could serve a region with fewer satellites than one Walker shell?

`docs/regional_designs.md` asked whether a Walker constellation built for one region saves satellites against the
smallest one for the whole band of its latitudes. This page goes on from there (issue 76, decision D68) with two ideas:

- **two shells**, one for the high latitudes of a region and one for the low;
- **irregular constellations**: satellites of one shell that do not form a Walker pattern.

All orbits are circles. One satellite is always in view. A region is a box of latitudes and longitudes. Every design in
the tables is proven to cover by the exact check, and was looked at again with a simulation that shares no formula of
visibility with it.

## The answer

**Against "a band is enough":**

- **Denmark can be served with 72 satellites where its band needs 77** (20° of elevation, 510 km): an irregular constellation, six
  trains of twelve satellites on a track that repeats daily. No regular design for Denmark saves anything there. For Chile, 104
  are enough where the band needs 110 (831 km). Both are proven for circles, but their margins are so small that they have
  gaps when flown with SGP4.
- **For one place up to 13 % can be saved, also on real orbits:** 21 satellites where the band needs 24 (35° north, 20°, 1625 km),
  72 and not 78 (485 km). Flown with SGP4 without any correction, both left no gap on any of the days looked at, up to the 30th.
- **These savings are due to the region and not to being irregular, as far as a search can tell.** For the whole band of a single latitude or of Denmark, no
  irregular constellation with fewer satellites than the smallest Walker constellation was found.

**For "a band is enough":**

- **Two shells that are not in step never pay** for the bands looked at: Greenland, the Nordic countries, New Zealand and Denmark.
  They cost at least 6 to 89 % more than one shell. This is proven for pairs of Walker shells that share out the band at a border,
  at 500 km and at 900 and 1200 km.
- **Shells whose tracks repeat after the same number of days are not in step by that alone**, against what this task
  began with. Their planes must turn alike too, which leaves one free angle. At high latitudes that takes away all that two
  shells could gain, already in the lower bounds (Greenland, the Nordic countries, Denmark).
- **Where locked shells could gain** (at most 7 % for New Zealand, 10 to 14 % for Chile, by the bounds), a search found no pair that
  is worth it. That is a search and not a proof.
- **Most regions saved nothing here either**: New Zealand on 12 and 13 turns, and Denmark in five of six cases.

What is still open lies between the best designs and the lower bounds: 72 and 60 for Denmark, 21 and 19 for the place at 35°.

## Two shells

### When two shells are in step

The issue began with this idea: give each shell a ground track that repeats with the same period, and the shells return
to each other whatever their heights and inclinations. **That is not so.** A track repeats after D turns of the Earth
*under the orbital plane*, and the plane itself is turned by the flattened Earth, at a rate that depends on height and
inclination. So two tracks "of one day" do not last equally long. A shell at 501 km and 56° (15 turns) and one at 845 km
and 70° (14 turns) differ by 8 minutes a day. In that time a satellite of the second moves 29° along its orbit. Both
shells hold their tracks, but after some days they have met in every possible way.

Two shells are **locked** to each other only if their planes turn alike as well. For a higher shell that needs a smaller
inclination (below 90°; above, a greater one). So for each pair of tracks there is one free angle and not two:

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
*planes* in step, and it is enough, because the planes serve the same latitudes in the same way. Its satellites are not
in step: a plane 4 km higher falls behind by some degrees a day. The locked pairs here keep both, but only in the sense of
a timetable: during the day the satellites of one shell run past those of the other, and after one day all of them are
over the same places again.

### Shells that are not in step cost more than one (proven)

If two shells slip against each other, every position of one meets every position of the other sooner or later. So if
at some place the first shell alone leaves a gap now and then, and the second one too, the two gaps come together one
day. Hence **each place must be served by one of the shells alone.** They cannot help each other; they can only share
out the region.

For a band of latitudes that question is settled by the proven minima for its parts: one shell serves the band up to
some latitude and another one from there. At equal heights the numbers of satellites are added. At different heights a
satellite higher up is worth more, so each number is divided by what one shell of that height needs for the whole band:

    cost = n₁ / N₁ + n₂ / N₂.

From a cost of 1 on, one of the two single shells is at least as cheap, whatever a satellite costs at each height. This
is the fair comparison wherever heights differ. (Comparing with the band's minimum at the lower height would call every
second shell a saving, because a higher orbit needs fewer satellites anyway.)

| Band | Min. elevation | Heights of the two shells | Alone | Cheapest pair met | Cost | Proven: no pair below |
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
| Nordic countries to the Pole | 20° | 500 and 500 km | 168 | 168 up to 90.0°, 19 from there | 1.11 | 1.06 |

- **Every pair costs more than one shell.** That is proven for every border (`synthesis/regional/split_band.py`),
  of shells that are Walker constellations of the families of the band's minimum (`band_minimum.py`).
- **The reason:** each shell has to begin with what a single latitude needs, and that is most of what the band needs.
- **Not settled by this:** one shell for both edges of a band and the other for its middle; shells on held tracks for
  parts of a narrow region; three shells and more, though each of them also has to serve a place alone.

### What a mixture of inclinations could give at best

One inclination serves the latitudes just below where its orbits turn back most. In a wide band the other latitudes set
the number of satellites, and the best served ones have too many. Several inclinations can even that out. The lower bound
below counts only time in view: with one inclination for all satellites, and with any mixture
(`synthesis/regional/mixture_bound.py`). It is proven, and it holds for the whole band and every constellation whose
satellites pass all longitudes alike.

| Band | 500 km, 20° | 500 km, 25° | 1200 km, 20° | 1200 km, 25° |
|---|---|---|---|---|
| Greenland | 94 → 74 (-21 %) | 138 → 103 (-25 %) | 23 → 22 (-0 %) | 32 → 30 (-4 %) |
| Nordic countries to the Pole | 118 → 84 (-29 %) | 172 → 119 (-31 %) | 29 → 27 (-5 %) | 42 → 34 (-17 %) |
| The paper's region | 113 → 84 (-26 %) | 164 → 119 (-28 %) | 28 → 26 (-6 %) | 40 → 34 (-14 %) |
| New Zealand | 107 → 98 (-8 %) | 155 → 133 (-14 %) | 30 → 30 (-1 %) | 40 → 39 (-2 %) |
| Denmark | 62 → 62 (-0 %) | 81 → 81 (-0 %) | 24 → 24 (-0 %) | 30 → 30 (-0 %) |
| Uganda | 21 → 21 (-0 %) | 27 → 27 (-0 %) | 10 → 10 (-0 %) | 12 → 12 (-0 %) |
| Indonesia | 46 → 46 (-0 %) | 61 → 61 (-0 %) | 13 → 13 (-0 %) | 16 → 16 (-0 %) |

So there is room in principle, for wide bands low down. Overlapping as evenly as one shell does takes locked shells, and
those cannot choose their inclinations freely.

### Locked shells

**What they could save at best.** For each pair of tracks the free inclination was tried in steps of 2°. The number is the
lowest cost that the bounds allow, if a pair came as near to its bound as one shell does to its own. It is 2 to 4 %
too high, because the bounds of the single shells are as much too low. Chile (17.5 to 55.9° south, 9° wide) is added
because it is narrow and spans many latitudes, which is where two shells could help most.

| Band, 20° / 25° | 15 and 14 turns | 15 and 13 | 14 and 13 | 14 and 12 | 13 and 12 |
|---|---|---|---|---|---|
| Chile | 0.99 / 0.99 | 0.86 / 0.87 | 0.98 / 0.99 | 0.90 / 0.87 | 0.98 / 0.98 |
| New Zealand | 0.93 / 0.94 | 0.98 / 0.96 | 0.98 / 0.96 | 1.00 / 0.99 | 1.01 / 0.99 |
| Greenland | 1.05 / 1.02 | 1.02 / 1.01 | 1.02 / 1.02 | 1.00 / 1.01 | 1.00 / 1.01 |
| Nordic countries to the Pole | 1.04 / 1.02 | 1.04 / 1.03 | 1.00 / 1.02 | 1.01 / 1.00 | 1.01 / 1.01 |
| Denmark | 1.00 / 1.02 | 1.00 / 1.01 | 1.01 / 1.02 | 1.01 / 1.01 | 1.01 / 1.01 |

**At high latitudes the lock takes all the room away.** Greenland at 500 km would like 67° and 83°. A shell of 67° whose
planes turn as slowly as those of one at 83° would have to fly above 3000 km. What the lock allows there is two
shells of nearly the same inclination, and they help no more than one. Further south there is room: for New Zealand up to
7 % with 15 and 14 turns, for Chile 10 to 14 % with tracks two turns apart.

**What was found** in the two cases with most room that are not too large for the search, for 20° of elevation, with 1000
tries each:

| Region | Tracks | Alone (band) | Both shells | Lower shell alone, same search | Higher shell alone, same search |
|---|---|---|---|---|---|
| New Zealand | 15 and 14 turns | 158, 73 | nothing below a cost of 1; the best try has a gap of 0.43° | **155** cover, cost 0.98 | nothing; gap of 0.13° with 72 |
| Chile | 14 and 12 turns | 110, 42 | nothing below a cost of 1; the best try has a gap of 0.76° | **104** cover, cost 0.95 | nothing; gap of 1.15° with 40 |

So **no pair was found that is worth it**, and the same search with the same effort does better with one shell. It is not proven
that none exists: a pair has far more ways to be put together, so 1000 tries say less about it.

The 104 satellites for Chile are 8 trains of 13 at 831 km and 53°, where the band needs 110. They were found on the side and
are proven to cover, with a margin of 0.0046° only.

## Irregular constellations

### The covering problem

**What must be covered** is every place of the region at every moment of one repetition of the track. **What covers it**
are satellites, each given by its track and its place along it. Choosing the fewest is a covering problem. Its size
decides whether a search can work, and two things make it small:

- **Groups.** A design is put together from k equal parts, each moved by two angles of its own. For a region on a track a
  part is a *train*: g satellites at equal distances on one track. The picture over the region then repeats g times as
  often. For a whole band a part is any Walker Delta of g satellites, and the picture repeats after the shifts that lead
  from one of its satellites to another. N = k g, and all divisors are tried. With k = 1 the design is a Walker
  constellation again. With g = 1 every satellite stands for itself.
- **A coarse grid that need not be right.** Places lie at most 4° apart (at least 4 from edge to edge), moments and
  positions of the candidates 1.5°. For Denmark on 13 turns with 16 satellites per train that is 16 places x 195 moments
  = 3 120 points, and 18 tracks x 195 positions = 3 510 candidate trains; with single satellites it is 49 920 points and
  56 160 candidates. Gaps between the points are not seen on this grid.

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
| One place at 55° north | 25° | 13/1, westward | 34 | 32 | none smaller | 27 | 31, 0.30° |
| One place at 35° north | 25° | 13/1 | 38 | 38 | **37** (37 x 1, 1197 km) | 32 | 35, 0.03° |
| Denmark | 25° | 13/1 | 37 | 35 | none smaller | 29 | 33, 0.52° |
| New Zealand | 25° | 13/1 | 59 | 59 | none smaller | 40 | 58, 0.03° |
| One place at 55° north | 20° | 12/1 | 22 | 22 | **20** (10 x 2, 1640 km) | 18 | 19, 1.00° |
| One place at 35° north | 20° | 12/1 | 24 | 24 | **21** (21 x 1, 1625 km) | 19 | 20, 0.93° |
| Denmark | 20° | 12/1 | 22 | 22 | none smaller | 18 | 21, 0.05° |
| New Zealand | 20° | 12/1 | 30 | 30 | none smaller | 21 | 28, 0.54° |
| One place at 55° north | 25° | 15/1 | 93 | 81 | none smaller | 74 | 78, 0.24° |
| One place at 35° north | 25° | 15/1 | 103 | 96 | **95** (19 x 5, 487 km) | 82 | 92, 0.04° |
| Denmark | 25° | 15/1 | 104 | 104 | none smaller | 79 | 98, 0.02° |
| One place at 55° north | 20° | 13/1 | 29 | 29 | **27** (3 x 9, 1223 km) | 23 | 26, 0.53° |
| One place at 35° north | 20° | 13/1 | 30 | 27 | none smaller | 25 | 26, 0.93° |
| Denmark | 20° | 13/1 | 30 | 30 | none smaller | 24 | 28, 0.28° |
| New Zealand | 20° | 13/1 | 43 | 43 | none smaller | 30 | 42, 1.06° |
| One place at 55° north | 20° | 15/1, westward | 58 | 56 | none smaller | 48 | 55, 0.03° |
| One place at 35° north | 20° | 15/1 | 78 | 74 | **72** (12 x 6, 485 km) | 63 | 69, 0.16° |
| Denmark | 20° | 15/1 | 77 | 77 | **72** (6 x 12, 510 km) | 60 | 70, 0.67° |
| Denmark | 25° | 13/1, westward | 35 | - | none smaller | 28 | 32, 0.04° |

Each row is for the height of its design (`data/regional_more/irregular.csv`); "best regular" is the design of
`regional_designs.md`, and the band's minimum is that at the height of the irregular design, or of the track where there
is none. In brackets: how many trains of how many satellites. The last column is the size below the best design whose best try
came nearest, and by what angle every footprint would have to grow for it. It is the result of a search and not a limit.

- **A region: Denmark with 20° at 510 km needs 72 satellites and not 77** (6 %). No regular design for it is smaller than
  the band's, and the trial search had 84. It was found from each of five seeds, and nothing smaller from any. Its margin is
  only 0.014°, and with SGP4 it has gaps of up to 0.24° of elevation.
- **Single places** save up to 13 % against the band: 21 satellites for 24 at 35° (1625 km), 72 for 78 at 35° (485 km, where the
  best regular design has 74), 95 for 103 (regular: 96), 20 for 22 and 27 for 29 at 55°. At 35° with 25° on 13 turns, 37 for 38.
- **For the best regular designs of these places nothing smaller was found**: 81 satellites at 55° on 15 turns (bound 74), 56 (bound 48), 32 (bound
  27), and 27 at 35° on 13 turns, which is the lower bound at its height.
- **New Zealand saved nothing** on 12 and 13 turns. On 15 turns, where its regular designs save, it was not searched: one size
  takes some ten minutes there, and there are about 70 between the bound and the best design.
- **Many misses are small.** Denmark comes within 0.02 to 0.05° with 98 satellites for 104, 21 for 22 and, flown westward, 32 for
  35. A few kilometres more height, or a tenth of a degree less elevation, would close them.
- **The certified gap stays wide**: 72 against a bound of 60 for Denmark, 21 against 19 and 20 against 18 for the places at 1630 km.
  The bound asks that no two satellites are ever in view at once, which no design here comes near to.

ᵇ Above 90 degrees of inclination, at about 1280 km, for which there is no regular design in the tables.

![Ground tracks and satellites in view of the 21 satellites for one place at 35° north](../data/regional_more/figures/irregular_place.png)

![Ground tracks and satellites in view of the 72 satellites for Denmark](../data/regional_more/figures/irregular_denmark.png)

Left, the tracks of one day, with a dot for each satellite at the first moment; right, how many satellites stand high enough over
the worst place in the first four hours, with the shares for the whole day above it. For the single place nearly all tracks run in one bundle that crosses it both ways, and there is one satellite in
view for 88 % of the day and two for the rest.

### Does an irregular constellation serve the whole band with fewer satellites?

The designs for places and regions above may owe their savings to the region, or just to being irregular. So the same search
was made for whole bands. At one height the comparison is a matter of luck, because the smallest Walker constellation falls
in steps. So for each number of satellites N the lowest height was taken from which a Walker constellation of N or fewer serves
the band (proven, to 1 km), and N irregular satellites were looked for 5 to 6 km below it, where every Walker constellation
needs more (`band_from_lower.csv`).

**None was found**, in any of 28 cases: 18 to 28 satellites for the latitude of 55° and 20 to 29 for that of 35° (20°, heights from
1230 to 1890 km), and 23 to 29 for Denmark's band (25°, from 1530 km).

**The search would have seen them.** As a control it was asked for the same numbers 5 km *above* the Walker heights, without
being told the Walker design. It found one in 26 of 28 cases, in some the Walker constellation itself and in others one put
together from two to nine parts. (The two misses, 19 satellites at 55° and 24 for Denmark, are numbers for which the smallest
Walker constellation has one satellite fewer.) So within about 10 km it finds what there is, and below the Walker height there was
nothing. The control was made once and is not in the tables.

This answers the question as far as a search can: **for a band, being irregular gave no satellite; for a place on a held track it
gave up to three.** The same 21 satellites that serve the place at 35° from 1625 km are enough for its whole latitude only
from 1754 km. So these savings are due to the place. It is not proven, and nothing is said of wide bands (Greenland, the Nordic
countries), where more than one latitude matters and this was not searched.

The band's minimum knows Walker Stars with one shift only (`band_minimum.py`). Stars with another one are smaller at a few heights
(`docs/baseline.md`). They would have counted as irregular here; for these narrow bands none appeared.

## How long the designs keep covering

Flown with SGP4 from the same places and never corrected (`sgp4_covers_to_day`; random moments of ten days up to the 30th):

- **For all 30 days:** 21 satellites for the place at 35° (1625 km; 0.93° of elevation to spare on the first day), 72 for it at 485 km
  (0.41°), 95 for it with 25° (0.25°), and the 155 for New Zealand (0.52°).
- **Gaps from the first day:** 72 for Denmark (0.24° too low), 104 for Chile (0.01°), 20 and 27 for the place at 55° (0.04° and 0.06°),
  37 for the place at 35° (0.05°).

What decides is the margin of the design and not time: SGP4 lets satellites swing by some kilometres about the circle of the
design, which takes about 0.1° of every footprint at once. A design that has more than that to spare keeps covering for the month.


Holding a track takes the mean height right to 440 m for 1° in 30 days, and to 36 m for 1° in a year
(`docs/real_constellations.md`, section 7). Locked shells need more: their planes must turn alike, which adds the
inclination of the second shell, as for the pair of Starlink shells that flew like that for a year.

## How it was decided

- **Regions and bands** by the refereed branch and bound (`exact_coverage/region_check.py`, `worst_point.py`). A band of an
  irregular design is checked at all longitudes and phases up to the shifts of its group.
- **Two locked shells** by the same search (`exact_coverage/several_shells.py`). Each shell has a margin with a proven rate
  at which it can change. A point is covered if any shell covers it, so its margin is the largest of theirs, and the
  largest of several functions changes no faster than the fastest of them. Two equal shells that share the satellites of
  one Walker constellation give the margin of that constellation, and no random sample of random pairs was below the bound
  (`tests/exact_coverage/test_several_shells.py`).
- **A simulation** with the package's propagator, an Earth that turns at the rate of each shell's track, and the elevation
  counted from the vertical of each place: 200 places and 10 000 random moments for each design, no gap.
- **The gaps** in the tables are those of the best try, after the exact check has looked at it. They are not proven to be the
  smallest possible. That a size was not found proves nothing.

## What was not done

- **Real outlines** (issue 73). The rows for Denmark and New Zealand should be made again for them. Single places, the shares
  of a band and the whole bands do not depend on outlines.
- **Greenland, the Nordic countries, the paper's region and Indonesia as regions.** As boxes they are wider than the tracks
  are apart, so for one shell they are their bands. Irregular designs for those bands were not searched.
- **Uganda**, where the Walker minimum is at the lower bound or one above it on all tracks that repeat daily.
- **Locked shells** for other regions, tracks of two and three days, three shells, and shells above 90°.
- **Trains of different lengths** in one design, and trains together with single satellites.
- A lower bound with whole satellites.

## The tables

`data/regional_more/README.md` describes them. To make them again, some hours on one processor; a search that was stopped
goes on where it was:

```bash
uv run walkersim synthesize regional-more
uv run walkersim synthesize regional-more --table splits
uv run walkersim figure irregular-place --output data/regional_more/figures
uv run walkersim figure irregular-denmark --output data/regional_more/figures
```
