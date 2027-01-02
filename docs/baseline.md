# Which Walker Star should the paper compare with?

For the author. The paper's region (54°35' to 83°40' N), minimum elevation 20 degrees, 500 to 1200 km.

**Answer.** Reviewer 1 is right: the published formula asks for too many satellites at 14 of 71 heights, and 48 cover at
1200 km. But the exact formula is not the minimum either. At 37 heights a still smaller Star covers, mostly because its seam
may be wider than any street-of-coverage formula allows. The published baseline therefore flatters the Delta.

**The comparison no longer needs the words "upper limit".** The Star now gets every freedom that the Delta has: any
number of planes, any equal distance between them up to a closed seam, any shift from one to the next, and any near-polar
inclination. That makes it smaller than the half-stagger Star (below) at only five of the 71 heights, by 1 to 6 satellites, and lowers the
mean saving of the paper's Delta from 2.8 to 2.5 %.

What the Delta saves depends on two families, so each number needs both names:

- **Half-stagger Star:** the smallest Star with polar orbits, equal distances between the co-rotating planes and
  neighbours shifted by half a satellite spacing, at *any* distance between the planes. Proven.
- **Near-polar Star:** the smallest Star with *any* shift between neighbours and *any* inclination from 80 to 100°,
  the same for all planes. Proven.
- **Grid Delta:** the smallest Delta of the paper's grid, up to 25 planes and 70 to 80° in steps of 0.09°. Proven.
- **Any Delta:** the smallest Delta of any number of planes and any inclination, often with one satellite per plane.
  Proven.

| Stars from | Grid Delta saves | mean | saves nothing at | Any Delta saves | mean | nothing at |
|---|---|---|---|---|---|---|
| the published formula | -5.0 to 19.2 % (published: "3 % more to 19 % fewer") | 6.1 % | 20 of 71 heights | 0.0 to 21.4 % | 9.6 % | 2 |
| the exact formula (`ellipsoidal`, now the default) | -5.9 to 19.2 % | 5.1 % | 23 | 0.0 to 19.2 % | 8.7 % | 2 |
| half-stagger Star | -8.3 to 12.5 % | 2.8 % | 32 | 0.0 to 16.1 % | 6.5 % | 7 |
| polar Star, every shift | -8.3 to 12.5 % | 2.8 % | 32 | 0.0 to 16.1 % | 6.4 % | 7 |
| **Walker Star, every shift and near-polar inclination** (recommended) | **-10.2 to 12.5 %** | **2.5 %** | **33** | **0.0 to 16.1 %** | **6.1 %** | **8** |

The last row is the fair one for the Star: it comes from a proven search over everything that a Star may choose here. The Delta
beside it is only as free as its column says. What each of its freedoms is worth against that near-polar Star:

| Delta | saves | mean | nothing at | is larger at | File in `data/` |
|---|---|---|---|---|---|
| the paper's grid: up to 25 planes, 70 to 80° in steps of 0.09° | -10.2 to 12.5 % | 2.5 % | 33 | 18 | `certificate/exact_delta_earth_axis.csv` |
| the same without steps | -10.2 to 12.5 % | 2.6 % | 33 | 17 | `reviewer_experiments/grid/every_inclination.csv` |
| up to 25 planes, any inclination | -8.3 to 12.5 % | 2.7 % | 33 | 15 | `reviewer_experiments/elevation_limits/delta_in_ranges_20deg.csv` |
| any number of planes, any inclination | 0.0 to 16.1 % | 6.1 % | 8 | 0 | `reviewer_experiments/elevation_limits/every_delta_20deg.csv` |

So the steps cost 2 satellites at 890 and 1040 km, the range of 70 to 80° costs 1 to 5 at 660, 840 and 850 km, and the limit of planes
decides the rest: up to 11 satellites. Two things follow for the paper:

- Between the Delta of its grid (up to 25 planes) and the near-polar Star there is little. The Delta is larger at 18 heights,
  equal at 15 and smaller at 38. It saves 7.1 % on average from 900 km up; below, it needs 1.1 % more.
- With any number of planes and any inclination the Delta is never larger than the Star, and saves 6.1 % on average.

## What a Walker Star may choose

A Walker Star (Walker's "star pattern", and the "streets of coverage" of Rider and of Adams and Rider) is a set of
circular orbits of one height and one inclination, near the pole, whose ascending nodes spread over about a half circle
instead of a full one. So neighbouring planes move the same way, except at one place, the seam, where the first and the
last move in opposite directions. The co-rotating planes are equally far apart, and the seam gets what is left of 180°.
(The paper cites these authors; their papers were not read again for this.) Beside the Delta:

| | Walker Delta | Walker Star here |
|---|---|---|
| planes, satellites per plane | any | any |
| distance between planes | 360°/P, or the circle does not close | any, up to a closed seam: 180°/(P - 1) |
| shift from one plane to the next | F · 360°/T with a whole number F, for the same reason | any |
| inclination | any | any from 80 to 100° |

Nothing has to close across the seam of a Star, so its distance and its shift need not be fractions of the circle.

**Why 80 to 100°.** The paper itself gives 80 to 90° as the range in which a Star works (line 208), and what lies beyond
90° is the mirror image of what lies below. The limits do not matter: the best Stars have inclinations from 88.6 to 90°.
An orbit need not pass over the pole for this region, but leaving it hardly pays. Tilting all planes moves the northbound
tracks east and the southbound ones west, so the seam gets as much wider on one side of the Earth as it gets narrower
on the other. At the four heights of the paper's table inclinations below 80° were searched as well: no Star with fewer satellites
covers there either. That search is not stored and has no command. The fifth referee's own program, which decided all smaller layouts at all 71
heights, found none below 80° either.

**What each freedom is worth.** The shift alone makes the Star smaller at 1060 km, the inclination on top of it at 630,
660, 810 and 1050 km. At the other 66 heights the half-stagger Star is already as small as the near-polar one, the four heights of
the paper's table included.

| Height (km) | Half-stagger | Polar, any shift | Near-polar | Its planes x satellites | Distance | Shift | Inclination | Margin | Grid Delta | Any Delta |
|---|---|---|---|---|---|---|---|---|---|---|
| 630 | 120 | 120 | **119** | 7 x 17 | 26.724° | 0.5675 | 89.813° | 0.0050° | 120 | 113 |
| 660 | 114 | 114 | **108** | 6 x 18 | 31.04° | 0.528 | 89.17° | 0.0488° | 119 | 108 |
| 810 | 85 | 85 | **80** | 5 x 16 | 36.822° | 0.5704 | 89.257° | 0.0194° | 80 | 78 |
| 1050 | 60 | 60 | **56** | 4 x 14 | 44.911° | 0.649 | 89.737° | 0.0089° | 54 | 52 |
| 1060 | 60 | 56 | **56** | 4 x 14 | 45.15° | 0.634 | 89.71° | 0.1083° | 54 | 52 |

The shift is a share of the distance between two satellites of a plane; 0.5 is half-stagger. An independent agent had
found Stars of this size at 1050 and 1060 km before; the others are new. The designs of all heights are in
`data/reviewer_experiments/elevation_limits/smallest_near_polar_star_20deg.csv`.

The grid Deltas are in `data/certificate/exact_delta_earth_axis.csv`, any Deltas in
`data/reviewer_experiments/elevation_limits/every_delta_20deg.csv`. The published Deltas are too small at 16 of the 71
heights (`docs/certificate.md`), so they would flatter the Delta as well.

## The formulas

A design covers if no place in the region is without a satellite at any time. This was decided by the exact check of
`walkersim.exact_coverage`, which bounds the margin over all places and times instead of sampling them.

| Rule | Asks for more than `ellipsoidal` | Asks for less | Leaves gaps |
|---|---|---|---|
| `linearised` (published) | at 14 heights, by 1 to 6 | never | never |
| `spherical_geocentric` | 690, 740, 1200 km | never | never |
| `spherical` (reviewer 1) | never | at 7 heights | at 8: 520, 600, 720, 760, 960, 990, 1040, 1070 km |
| `ellipsoidal` | | | never |

The gaps of `spherical` are tiny, 0.0002 to 0.020 degrees in radius (at most 2.2 km), but they are gaps. `ellipsoidal`
is sufficient at every height and never above another rule that is. At 1200 km its 4 x 12 = 48 has a margin of 0.017
degrees, with the planes 48.57° apart. The same 4 x 12 with its planes 45.5° apart, the smallest half-stagger and near-polar Star, has 0.589
degrees: the formula closes the seam further than it needs and leaves the co-rotating planes no reserve.

**How far apart two planes may be that move the same way** (`_co_rotating_spacing` in
`src/walkersim/geometry/plane_spacing.py`, used by every rule but `linearised`). Seen from above, north up, both planes
northbound:

```
   plane A                                   plane B
      |                                         |
      o  satellite of A                         |
      | \                                       |
      |   \ gamma                               |
      |     \                                   |
      F ----- P - - - - - - gamma - - - - - - - o  satellite of B
      |     /                                   |
      |   / gamma                               |
      | /                                       |
      o  satellite of A                         |
      |                                         |
      |<- a ->|<-------------- b -------------->|   differences in longitude
```

- P is the weakest point of plane A's street: the edges of two successive footprints (radius gamma) meet there, so A alone
  covers nothing further east. P is placed on the lowest latitude to cover, where planes are furthest apart.
- F is the point of A's track nearest to P, at the distance gamma_street and half-way between the two satellites.
- Plane B is shifted along its orbit by half a satellite spacing. When P is at its weakest, B has a satellite at the same
  latitude as F.
- B may be so far away that this satellite is just gamma from P. The spacing is a + b: the longitude from F to P, and from P
  to B's satellite. The code finds a from the positions of F and P, and b by the spherical law of cosines.

P can also lie on the western edge of plane B, waiting for a satellite of A. For inclined orbits that gives another number,
and the smaller one counts (`side` in the code).

**What each step of the published formula does**, at 54.58 degrees:

- *The parallel is treated as a straight line* when widths become differences in ascending node: 0.6 % (500 km) to
  2.0 % (1200 km) too narrow between co-rotating planes, 0.4 to 1.2 % at the seam. Conservative. This is the error that
  costs satellites.
- *The circumference (6) is the length of the parallel in units of a, while the widths are angles at the local
  radius.* Taken alone this is 0.22 % optimistic, not 0.001 %.
- *The vertical of the ellipsoid leans north*, so a user sees further north than south. Not in the paper; ignoring it is
  conservative by about the same amount. A user at 54.583 degrees (54.401 geocentric) has a footprint centred at 54.467
  (500 km) to 54.498 degrees (1200 km). The last two errors cancel to within 0.07 %, so the footnote's conclusion
  holds, but not its reason.
- *The seam must close even where both planes are at their weakest at once.* They are at a few fixed latitudes only.
  Conservative, and the reason why the half-stagger Star is smaller than every formula.

## Per height

Satellites. *Pub*: published. *Sph*: `spherical`, * if it leaves a gap. *Ell*: `ellipsoidal`. *Min*: half-stagger Star.
*Δ*: grid Delta. All designs and margins: `data/baseline/walker_star.csv`.

| km | Pub | Sph | Ell | Min | Δ | | km | Pub | Sph | Ell | Min | Δ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 500 | 168 | 168 | 168 | 168 | 161 | | 820 | 85 | 80 | 80 | 80 | 80 |
| 510 | 161 | 161 | 161 | 161 | 161 | | 830 | 80 | 80 | 80 | 80 | 80 |
| 520 | 160 | 154* | 160 | 154 | 161 | | 840-850 | 80 | 80 | 80 | 75 | 76 |
| 530 | 154 | 154 | 154 | 154 | 153 | | 860 | 80 | 75 | 75 | 75 | 75 |
| 540 | 147 | 147 | 147 | 147 | 147 | | 870-880 | 75 | 75 | 75 | 75 | 75 |
| 550 | 147 | 147 | 147 | 140 | 147 | | 890 | 75 | 75 | 75 | 70 | 72 |
| 560 | 140 | 140 | 140 | 140 | 147 | | 900 | 75 | 75 | 75 | 70 | 68 |
| 570 | 140 | 140 | 140 | 133 | 144 | | 910 | 70 | 70 | 70 | 70 | 68 |
| 580 | 133 | 133 | 133 | 132 | 138 | | 920 | 70 | 70 | 70 | 70 | 64 |
| 590 | 132 | 132 | 132 | 132 | 132 | | 930-940 | 70 | 70 | 70 | 68 | 64 |
| 600 | 132 | 126* | 132 | 126 | 130 | | 950 | 70 | 70 | 70 | 65 | 64 |
| 610 | 126 | 126 | 126 | 126 | 120 | | 960 | 70 | 68* | 70 | 64 | 64 |
| 620 | 126 | 120 | 120 | 120 | 120 | | 970 | 65 | 65 | 65 | 64 | 64 |
| 630 | 120 | 120 | 120 | 120 | 120 | | 980 | 65 | 65 | 65 | 64 | 60 |
| 640 | 119 | 114 | 114 | 114 | 119 | | 990 | 65 | 64* | 65 | 64 | 56 |
| 650-660 | 114 | 114 | 114 | 114 | 119 | | 1000 | 65 | 64 | 64 | 64 | 56 |
| 670 | 108 | 108 | 108 | 108 | 110 | | 1010-1020 | 64 | 64 | 64 | 60 | 56 |
| 680 | 108 | 108 | 108 | 102 | 110 | | 1030 | 64 | 60 | 60 | 60 | 56 |
| 690 | 108 | 102 | 102 | 102 | 108 | | 1040 | 64 | 60* | 60 | 60 | 56 |
| 700 | 102 | 102 | 102 | 102 | 100 | | 1050-1060 | 60 | 60 | 60 | 60 | 54 |
| 710 | 102 | 102 | 102 | 100 | 96 | | 1070 | 60 | 56* | 60 | 56 | 50 |
| 720 | 102 | 100* | 102 | 95 | 92 | | 1080 | 60 | 56 | 56 | 56 | 50 |
| 730 | 96 | 96 | 96 | 95 | 92 | | 1090-1110 | 56 | 56 | 56 | 56 | 50 |
| 740 | 96 | 95 | 95 | 95 | 92 | | 1120 | 56 | 56 | 56 | 52 | 50 |
| 750 | 95 | 95 | 95 | 90 | 92 | | 1130-1140 | 56 | 52 | 52 | 52 | 48 |
| 760 | 95 | 90* | 95 | 90 | 90 | | 1150 | 52 | 52 | 52 | 48 | 48 |
| 770 | 90 | 90 | 90 | 90 | 90 | | 1160 | 52 | 52 | 52 | 48 | 46 |
| 780 | 90 | 90 | 90 | 85 | 90 | | 1170-1190 | 52 | 52 | 52 | 48 | 42 |
| 790 | 90 | 85 | 85 | 85 | 80 | | 1200 | 52 | 48 | 48 | 48 | 42 |
| 800-810 | 85 | 85 | 85 | 85 | 80 | | | | | | | |

A search over Stars that spaces the planes by the exact formula and varies only their number gives *Ell* at every height, when the
exact check decides (`data/certificate/exact_star_earth_axis.csv`). To find *Min*, the spacing must vary too.

## For the reply to reviewer 1

> We recomputed the baseline with the exact spherical plane spacing, applied to the footprint on the WGS84 ellipsoid.
> It needs fewer satellites at 14 of the 71 altitudes, among them 48 instead of 52 at 1200 km. We also verified that
> counts below the street-of-coverage result can be valid rather than false acceptances: the method requires the seam
> to close for the worst relative position of the satellites of two counter-rotating planes, which occurs at a few
> latitudes only. We therefore now compare with the smallest Walker Star that has any number of equally spaced
> co-rotating planes, any distance between them up to a closed seam, any one shift from each plane to the next and any one inclination from
> 80° to 100°. A branch-and-bound search over these three angles proves that every smaller Star of this family leaves a gap. The Walker Delta
> of the paper's grid (up to 25 planes, 70° to 80° in steps of 0.09°) then needs between 10 % more and 13 % fewer satellites,
> 2.5 % fewer on average. Without the steps in inclination the mean is 2.6 %, and with up to 25 planes at any inclination 2.7 % (between 8 %
> more and 13 % fewer). A Delta with any number of planes and any inclination, often one satellite per plane, never needs more satellites than
> the Star: up to 16 % fewer, 6.1 % fewer on average.

The sentence in section III-E that "any constellation with fewer satellites will have coverage gaps" is wrong and
should go. Whoever quotes 48 at 1200 km should name the distance between the planes: at the formula's 48.57° the design has 0.017° to
spare, 2 km on the ground; at 45.5° it has 0.589°, 65 km.

## What this rests on

- **Polar means over the Earth's pole**, as everywhere in this program (`equator_of_date`). MATLAB's toolbox takes orbits
  in the axes of the year 2000 (`iau_2006`), from which the Earth's axis has moved 0.142 degrees by June 2025. There the
  `ellipsoidal` designs at 690, 740, 820, 1030, 1130 and 1200 km leave gaps of 0.003 to 0.019 degrees. Designing for a
  latitude 0.142 degrees lower closes all of them, for 1 to 6 satellites more. The Stars with free spacing were searched about the Earth's
  own axis only. In the axes of 2000 the best stored design has a gap at 11 of the 71 heights (half-stagger) and at 15 (near-polar); whether
  another design of its size covers there was not searched. At 1200 km the 48 satellites with their planes 45.5 degrees apart cover there too, for
  the whole year from 1 June 2025, with 0.521 degrees to spare. (Runs of `check_exactly` with `earth_frame = "iau_2006"`, not stored.)
- **The search over all angles** (the argument is in `src/walkersim/synthesis/smallest/lasting_gaps.py`). For every number of
  planes and satellites it proves that each choice of distance, shift and inclination leaves a gap, or finds one that
  covers. No values are sampled: a gap found at one choice of angles lasts while they change by a proven amount, and
  boxes of that size fill the whole range. With the shift and the inclination held fixed, the same search gives the
  half-stagger Stars at all 71 heights again. All best near-polar Stars were checked with separate code, which found
  no gap in them.
- All Stars here have equally spaced co-rotating planes, one shift and one inclination. Unequal distances, or shifts that differ from
  plane to plane, make other constellations than Walker's. They were not searched, for the Delta neither.
- *Min* assumes equal spacing of the co-rotating planes, polar orbits and a stagger of half a satellite spacing. Within
  that, no plane spacing from 0.01 degrees up is left out (`src/walkersim/certification/every_layout.py`). At 570 km
  (133 satellites, margin 0.0007 degrees) and 720 km (95, 0.0004) it covers only for spacings from 26.619 to 26.624 and
  from 36.400 to 36.405 degrees. An independent search with other code found the same two.
- Circular two-body orbits. Real planes drift apart and need a margin on top, Star and Delta alike.

To make the numbers again (half a minute): `walkersim certify baseline --output runs/walker_star.csv`. The smallest Stars in
it come from `data/reviewer_experiments/elevation_limits/`, made by `walkersim certify every-layout star --star FAMILY`.
That takes about 5 minutes for `half-stagger`, about an hour for `polar` and about 5 hours (three processes on a busy machine, half of it with slower code than today's) for `near-polar`. The formulas alone:
`walkersim synthesize analytical --plane-spacing linearised`.
