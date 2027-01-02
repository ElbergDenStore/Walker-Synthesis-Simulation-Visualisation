# What could serve a region with fewer satellites than one Walker shell?

`docs/regional_designs.md` asked whether a Walker constellation built for one region saves satellites against the
smallest one for the whole band of its latitudes. This page goes on from there (issue 76, decision D68) with two ideas:

- **two shells**, one for the high latitudes of a region and one for the low;
- **irregular constellations**: satellites of one shell that do not form a Walker pattern.

All orbits are circles. One satellite is always in view. A region is a box of latitudes and longitudes. Every design in
the tables is proven to cover by the exact check, and was looked at again with a simulation that shares no formula of
visibility with it.

## The answer

@@ANSWER@@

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

@@SPLITS@@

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

@@MIXTURES@@

So there is room in principle, for wide bands low down. To use it, shells must overlap as evenly as one shell does, which
takes locked shells, and those cannot choose their inclinations freely: what Greenland at 500 km would like is 67° and
83°, and a shell that is locked to one of 83° and less steep by 16° would fly far above 2000 km.

### Locked shells for New Zealand

New Zealand is the region of `regional_designs.md` with most room for a mixture that is not wider than its tracks are
apart.

@@LOCKED@@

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

@@REGIONS@@

### Does an irregular constellation serve the whole band with fewer satellites?

@@BANDS@@

## How long the designs keep covering

@@SGP4@@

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
uv run walkersim figure regional-more --output data/regional_more/figures
```
