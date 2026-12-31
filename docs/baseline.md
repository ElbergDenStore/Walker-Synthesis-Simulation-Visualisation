# Which Walker Star should the paper compare with?

For the author. The paper's region (54°35' to 83°40' N), minimum elevation 20 degrees, polar Stars, 500 to 1200 km.

**Answer.** Reviewer 1 is right: the published formula asks for too many satellites at 14 of 71 heights, and 48 cover at
1200 km. But the exact formula is not the minimum either. At 32 heights a still smaller Star covers, because its seam
may be wider than any street-of-coverage formula allows. The published baseline therefore flatters the Delta.

What the Delta saves depends on two families, so each number needs both names:

- **Half-stagger Star:** the smallest Star with polar orbits, equal distances between the co-rotating planes and
  neighbours shifted by half a satellite spacing, at *any* distance between the planes. Proven.
- **Grid Delta:** the smallest Delta of the paper's grid, up to 25 planes and 70 to 80° in steps of 0.09°. Proven.
- **Any Delta:** the smallest Delta of any number of planes and any inclination, often with one satellite per plane.
  Proven.

| Stars from | Grid Delta saves | mean | saves nothing at | Any Delta saves | mean | nothing at |
|---|---|---|---|---|---|---|
| the published formula | -5.0 to 19.2 % (published: "3 % more to 19 % fewer") | 6.1 % | 20 of 71 heights | 0.0 to 21.4 % | 9.6 % | 2 |
| the exact formula (`ellipsoidal`, now the default) | -5.9 to 19.2 % | 5.1 % | 23 | 0.0 to 19.2 % | 8.7 % | 2 |
| **half-stagger Star** (recommended) | **-8.3 to 12.5 %** | **2.8 %** | **32** | 0.0 to 16.1 % | 6.5 % | 7 |

The last row is the fairest of the three, because both sides come from a proven search. It still favours the Delta,
which may choose its phasing and inclination, while the Star has one of each. With the shift between the planes free
(at 1050 km also the inclination, 90.25°), two smaller Stars are known: 56 satellites instead of 60 at 1050 and 1060 km.
Both are 4 x 14: planes 44.994° apart shifted by 0.3418 of a satellite spacing at 1060 km (margin 0.088°), and
44.87965° and 0.34853 at 1050 km (0.008°). An independent agent found them, and the exact check confirms that they cover.
Whether still smaller ones exist is not known. So the savings against the half-stagger Star are upper limits of those against all Stars.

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
degrees.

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
> latitudes only. We therefore now compare with the smallest polar Walker Star with equally spaced co-rotating planes
> and a stagger of half a satellite spacing, over all plane spacings. The Walker Delta of up to 25 planes then needs
> between 8 % more and 13 % fewer satellites.

The sentence in section III-E that "any constellation with fewer satellites will have coverage gaps" is wrong and
should go. Whoever quotes 48 at 1200 km should know that it leaves 2 km to spare.

## What this rests on

- **Polar means over the Earth's pole**, as everywhere in this program (`equator_of_date`). MATLAB's toolbox takes orbits
  in the axes of the year 2000 (`iau_2006`), from which the Earth's axis has moved 0.142 degrees by June 2025. There the
  `ellipsoidal` designs at 690, 740, 820, 1030, 1130 and 1200 km leave gaps of 0.003 to 0.019 degrees. Designing for a
  latitude 0.142 degrees lower closes all of them, for 1 to 6 satellites more.
- *Min* assumes equal spacing of the co-rotating planes, polar orbits and a stagger of half a satellite spacing. Within
  that, no plane spacing from 0.01 degrees up is left out (`src/walkersim/certification/every_layout.py`). At 570 km
  (133 satellites, margin 0.0007 degrees) and 720 km (95, 0.0004) it covers only for spacings from 26.619 to 26.624 and
  from 36.400 to 36.405 degrees. An independent search with other code found the same two.
- Circular two-body orbits. Real planes drift apart and need a margin on top, Star and Delta alike.

To make the numbers again (half a minute): `walkersim certify baseline --output data/baseline/walker_star.csv`. The
half-stagger Stars in it come from `data/reviewer_experiments/elevation_limits/smallest_star_20deg.csv`, made by
`walkersim certify every-layout star` (about 6 minutes). The formulas alone: `walkersim synthesize analytical --plane-spacing linearised`.
