# What is possible for one region?

Most low constellations serve a whole band of latitudes, all around the Earth. This page shows what one gets by
designing for one region instead. It sums up four studies, and it is not part of the website or the paper.

## Words

- **Band**: all longitudes between two latitudes. **Nordic region**: a box from Greenland to Svalbard and the Pole.
- **Minimum elevation**: how high above the horizon a satellite must stand to serve, for example 20°. The task is always
  to keep one satellite that high, at every place and at all times.
- **Plane**: satellites on one orbit, one behind the other. **Shell**: planes of one height and inclination. **Track**:
  the line on the ground below a satellite.
- **Regular**, or **Walker constellation**: satellites spread evenly. In a **Walker Delta** the planes are spread over
  the full circle. All others are **irregular**.
- **Ellipse**: an orbit with a highest point, the **apogee**, where the satellite lingers. At one inclination the apogee
  stays in place; at others **engines must hold it**. The **highest** design keeps its satellites highest in the sky.
  The **roundest** is the one nearest to a circle.
- **SGP4**: the usual model of how real satellites move. It tests a design on some days and proves nothing.

## The answer

1. **Low orbits: the Nordic region gains nothing.** It spans the distance between neighbouring ground tracks. So one low
   shell for it alone needs as many satellites as one for its band.
2. **Some small targets gain, at the same height.** New Zealand with its small islands far in the south: 198 satellites
   for 237 (16 %), but a band without those islands takes 192. Its main islands: 46 satellites for 52 (12 %). Denmark:
   81 satellites for 84 (4 %). One place at 55° north: 81 satellites for 93 (13 %). One place at 35° north: 21
   satellites for 24 (13 %), with an irregular pattern; an older trial has 52 for 60, without a flight with SGP4. New
   Zealand is helped by being in the south: seven of its 13 designs would have a gap in the north, the largest saving
   among them. Most other designs for a region save nothing or have gaps with SGP4.
3. **These savings cost planes, and more height does the same.** At 55° north the 81 satellites need 81 planes, where 96
   in 4 planes serve the band. And the band needs as few satellites from 14 to 129 km higher.
4. **Two low shells are no way out so far.** Two Walker shells whose planes and satellites slip past each other cost at
   least 6 to 89 % more than one, by region and height; that is proven. The cheapest pairs met cost 10 to 91 % more. If
   the planes turn alike, the shells can help each other; the best such pair was not searched.
5. **High orbits change the numbers, and the price is distance.** This is for the Nordic region. Two satellites on
   ellipses always keep one at 20° or higher, if engines hold their orbits; the smallest Walker constellation at 1000 km
   has 56. At 40° it is still two, against 200. They cost 22.7 to 30.6 dB more loss than a satellite at 1000 km, and 193
   to 477 ms up and down in place of 14. The near end is an ellipse of 8 hours, up to 28,886 km away; engines must hold
   its apogee, and left alone its first gap was seen on day 65. The far end is the ellipse of 24 hours that stands
   highest in the sky, up to 71,538 km away; left alone: none seen in a year. Such days are rough by weeks to months,
   and only one starting date was tried.
6. **Further south one geostationary satellite can do.** It stands at 24.2° or higher over all of Denmark. So it is
   enough for 20°, and not for 25°.
7. **Real systems for one region fly high too.** Norway's two ASBM satellites keep one at 20° or higher from 65° north
   to the Pole. They are up to 46,857 km away, for 27 dB more loss. A Walker constellation at 1000 km takes 36, or 38 in
   2 planes, which serve the far south as well. All systems that we found *always* keeping a satellite over one region
   have left the low orbits. How many users so few satellites can serve was not calculated.

![Satellites against the farthest distance, for the kinds of design that serve the Nordic region, with real systems](../data/regional_overview/figures/regional_overview.png)

Filled marks serve the Nordic region at 20°; each orange one has as many satellites as the band needs at its own height.
**Open marks are real systems for other regions**, so they are not better or worse than a filled mark beside them.
Michibiki is shown for 50°, and O3b serves a band about the equator. For low orbits, and for OneWeb, the distance is
calculated for a satellite at 20°. Left out because they would lie on other marks: the roundest ellipse of 24 hours,
ellipses of 16 and 24 hours with the apogee held, and ellipses of 6 hours.

## The Nordic region at 20°

| Kind of design | Satellites | Farthest (km) | Up and down (ms) | More loss (dB) | First gap if left alone |
|---|---|---|---|---|---|
| Walker for the band, 550 km | 140 | 1,294 | 9 | -4.3 | not calculated |
| Walker for the band, 1000 km | 56 | 2,121 | 14 | 0.0 | not calculated |
| Walker for the band, 1200 km | 44 | 2,456 | 16 | 1.3 | not calculated |
| Circle of 6 hours | 5 | 13,422 | 90 | 16.0 | none seen in a year |
| Circle of 12 hours | 4 | 23,482 | 157 | 20.9 | day 210 |
| Circle of 24 hours, inclined | 3 | 39,372 | 263 | 25.4 | day 270 or day 290 |
| Ellipse of 12 hours | 3 | 41,178 | 275 | 25.8 | day 345 or none seen in a year; one comes down |
| Ellipse of 16 hours | 2 | 54,774 | 365 | 28.2 | day 70; one comes down |
| Ellipse of 24 hours, highest | 2 | 71,538 | 477 | 30.6 | none seen in a year |
| Ellipse of 24 hours, roundest | 2 | 48,946 | 326 | 27.3 | day 105 or day 195 |
| Ellipse of 8 hours, apogee held | 2 | 28,886 | 193 | 22.7 | day 65 |
| Ellipse of 12 hours, apogee held | 2 | 41,311 | 276 | 25.8 | day 80; one comes down |
| Ellipse of 24 hours, apogee held | 2 | 65,999 | 440 | 29.9 | none seen in a year |

- Every design is proven to serve while its orbits are held. All but the roundest are proven smallest among regular
  patterns, with the lowest point of an ellipse not below about 500 km. Ellipses are the highest of their kind if they
  are not called roundest.
- **More loss**: free-space loss at the farthest distance, against a satellite at 1000 km and 20°. **First gap**: nobody
  corrects the orbits for a year; two days are those of two calculations. "None seen" is no proof. **Comes down**: into
  the air, within that year.
- Without a row: geostationary (impossible so far north), a low design for the region alone (as many as the band),
  irregular low designs (not searched here), two low shells (only their cost is known).

## Three regions, by minimum elevation

| Kind of design | Nordic, 20° | Nordic, 40° | Denmark, 20° | Denmark, 40° | One place at 55° north, 20° | One place at 55° north, 40° |
|---|---|---|---|---|---|---|
| Walker for the band, 1000 km | 56 | 200 | 35 | 91 | 34 | 85 |
| Geostationary | – | – | 1 | – | 1 | – |
| Circle of 24 hours | 3 | 5 | 1ᴳ | 3 | 1ᴳ | 3 |
| Ellipse of 12 hours | 3 | 3 | 2 | 3 | 2 | 3 |
| Ellipse of 24 hours | 2 | 2 | 2 | 2 | 2 | 2 |

– is impossible. ᴳ is a geostationary satellite. Every number is proven smallest as above. More regions, elevations and
orbits: [the study](regional_ellipses.md).

## Low designs that save satellites

| Region | Elevation, height | For the region | Band, same height | Band, 5 km higher | Band needs as few from | Could fewer do on this track? |
|---|---|---|---|---|---|---|
| New Zealand | 25°, 497 km | **198** | 237 | 235 | 46 km higher | no Walker Delta |
| New Zealand's main islands | 25°, 1200 km | **46** | 52 | 52 | 71 km higher | no Walker Delta |
| Denmark | 25°, 600 km | **81** | 84 | 84 | 14 km higher | no Walker Delta |
| One place at 55° north | 25°, 506 km | **81** | 93 | 92 | 61 km higher | open for 80 |
| One place at 35° north | 20°, 1625 km | **21** (irregular) | 24 | 24 | 129 km higher | open; fewer than 19 cannot |

- These are 5 of the 60 savings that were found: for each target the largest one, against the band 5 km higher, that
  showed no gap with SGP4. Countries are taken by the outline of their land. Compare within a row only.
- Each of these designs has as many planes as satellites. All are proven to serve on perfect circles.
- We know of no flight of the band's own constellations with SGP4. They may have gaps as well.

## What real systems do

| System | Satellites today | Orbit | Where one always stands at 20° or higher |
|---|---|---|---|
| ASBM (Norway) | 2 | ellipses of 16 hours | everywhere from 65° N |
| Meridian (Russia) | 5 | ellipses of 12 hours | everywhere from 40° N |
| Michibiki (Japan) | 6 | 24 hours, some inclined, some over the equator | 50 % of the Earth, around Japan's longitudes |
| Yaogan-50 (China) | 5, each in its own plane | 955 km, 142°, one track of 14 turns a day | nowhere |
| OneWeb | 636 in 12 planes | 1175 to 1219 km, planes held in step | not calculated; built for a band |

- Calculated from the orbits of 1 January 2027, on a grid: no proof. How well tracks were held in the year to March 2025
  is in the study. It was measured on fewer satellites than the table counts for Meridian and Michibiki, and its limits
  for "held" were chosen after a first look at the data.
- Our rule finds 17 low shells of today within 50° of the equator. In 16 of them the longitude that sees fewest
  satellites has 98 to 99.8 % of what the best one has. The last one is Yaogan-50. Why it flies one track is not known.
- What a system is for comes from web pages that were read through a search engine only.

## What one may say

These sentences the numbers carry:

> For a region that spans the distance between neighbouring ground tracks (24 to 30 degrees of longitude) at all of its
> latitudes, no constellation of one low circular shell needs fewer satellites than for the whole band, also if the
> ground track repeats. In a search of Walker Deltas on six repeating tracks for eight regions by the outline of their
> land, 13 of 96 cases gave a design that needs fewer than the band 5 km higher and showed no gap when flown with SGP4.
> For New Zealand it saved up to 37 (16 %), and up to 6 (12 %) without its islands in the far south; for Denmark 3 (4
> %); and nothing for Greenland, the Nordic countries, Uganda and Indonesia.

> Two satellites on ellipses always keep one at 20° or higher over the Nordic countries up to the Pole, if engines hold
> their orbits. The smallest Walker constellation at 1000 km has 56. The two cost 22.7 dB more free-space loss than a
> satellite at 1000 km, if engines also hold the apogee of their orbits, and up to 30.6 dB for the design that stands
> highest.

These they do **not** carry:

- "A regional design never needs fewer satellites", nor "a narrow country saves a tenth".
- "Two satellites replace a Walker constellation." Loss, delay and capacity are another matter.
- "Two shells never pay." Shells whose planes turn alike are open.
- "Real constellations show that regional low orbits are useless." We found none that always serves one region. That is
  all.

## What nobody looked at

- Irregular low designs for wide northern regions and for the outline of a country; the best pair of shells whose planes
  turn alike.
- Irregular patterns on ellipses and high circles in earnest: in a trial they beat 13 of 98 numbers for ellipses.
- Mixed systems, such as a geostationary satellite for the south of a region and ellipses for its north.
- Two satellites in view at once, failures, capacity, launch, fuel and radiation.

**Pictures and everything else:** [low designs and outlines](regional_designs.md), [two shells and irregular
designs](regional_beyond_walker.md), [ellipses and high circles](regional_ellipses.md), [real
systems](real_regional_constellations.md).
