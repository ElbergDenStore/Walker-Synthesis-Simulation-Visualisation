# What is possible for one region?

Most low constellations serve a whole band of latitudes, all around the Earth. This page shows what one gets by
designing for a region instead. It sums up four studies and adds no search; it is not part of the website or the paper
(D68).

![Satellites against the farthest distance, for each kind of design that serves the Nordic region, with real systems](../data/regional_overview/figures/regional_overview.png)

Filled marks serve the Nordic region at 20°. Open marks are real systems, and each serves **another** region, so compare
them only by where they stand. For low orbits the distance is that at 20°. Left out: ellipses whose apogee must be held
and ellipses of 6 hours. No marks: geostationary (impossible here), irregular designs (not searched here), two shells
(only a cost is known).

## The answer

1. **Low orbits: a band is mostly enough.** For the Nordic region, a Walker constellation of its own saves nothing.
2. **A single place can save up to an eighth.** At 55° north 81 satellites do for 93 at the same height (92 from 5 km
   higher), at 25° and 506 km.
3. **Irregular patterns save a little for some small targets.** For one place at 35° north 21 do for 24 at 20° and 1625
   km, also against the band 5 km higher. Denmark's 72 for 77 (510 km) have gaps when flown with SGP4.
4. **Two low shells are no way out so far:** two that slip past each other cost 6 to 89 % more than one at the heights
   and for the bands looked at. If their planes turn alike they can help each other, but the best such pair was not
   searched.
5. **High orbits change the numbers.** Two satellites on ellipses of 24 hours serve all of the Nordic region up to the
   Pole. The smallest Walker constellation at 1000 km has 56 for 20° and 200 for 40°.
6. **The price is distance.** They are up to 71,538 km away. That costs 30.6 dB more loss than from 1000 km, and 477 ms
   up and down in place of 14.
7. **Further south one geostationary satellite can do.** It stands at 24.2° or higher over all of Denmark.
8. **High orbits need engines too.** The first gap of Denmark's geostationary satellite was seen on day 190, and that of
   the roundest Nordic ellipses on day 105 by one calculation and day 195 by another. These days are rough by weeks.
9. **Real systems do the same.** Norway's two ASBM satellites keep one above 20° from 65° north to the Pole, where a
   Walker constellation at 1000 km takes 36. All systems that we found *always* keeping a satellite over one region have
   left the low orbits.
10. **A few far satellites are not a better Walker constellation.** Nobody counted here how many users they can serve.

## Words

- **Band**: all longitudes between two latitudes. **Nordic region**: a box from Greenland to Svalbard and the Pole.
- **Minimum elevation**: how high above the horizon a satellite must stand to serve. Angles such as 20° below are this,
  if nothing else is said. One satellite is always in view.
- **Walker constellation**: satellites spread evenly over planes of one height and inclination. **Irregular**: any other
  pattern in one shell.
- **Track**: the line on the ground below a satellite. It repeats if it closes after whole turns and days.
- **Ellipse**: an orbit with a highest point, the **apogee**, where the satellite lingers, and a lowest, the
  **perigee**.
- **SGP4**: the usual model of how real satellites move. "No gap found" with it is a test on some days, and no proof.

## Every kind of design, for the Nordic region at 20°

| Kind of design | Satellites | Farthest (km) | There and back (ms) | More loss (dB) | To be held | Left alone: first gap | How sure | Flown by |
|---|---|---|---|---|---|---|---|---|
| Walker for the band, 550 km | 140 | 1,294 | 9 | -4.3 | height, places; no track | not calculated | smallest | – |
| Walker for the band, 1000 km | 56 | 2,121 | 14 | 0.0 | height, places; no track | not calculated | smallest | – |
| Walker for the band, 1200 km | 44 | 2,456 | 16 | 1.3 | height, places; no track | not calculated | smallest | OneWeb's height, with many more |
| Low, repeating track, for the region alone | as many as the band | as the band | as the band | as the band | track too | not calculated | no Walker Delta saves | Yaogan-50: the track, not the service |
| Low, irregular | not searched | – | – | – | – | – | – | – |
| Two low shells that slip past each other | cost 1.06 or more | – | – | – | height, places | not calculated | dearer than one shell | – |
| Geostationary | impossible | – | – | – | – | – | – | – |
| Circle of 6 hours | 5 | 13,422 | 90 | 16.0 | track | none seen in a year | smallest | – |
| Circle of 12 hours | 4 | 23,482 | 157 | 20.9 | track | day 210 | smallest | GPS, for navigation |
| Circle of 24 hours, inclined | 3 | 39,372 | 263 | 25.4 | track | day 270 | smallest | Michibiki (slightly stretched), NavIC |
| Ellipse of 12 hours | 3 | 41,178 | 275 | 25.8 | track, perigee | day 345; one is lost on day 345 | smallest | Meridian, Arktika-M |
| Ellipse of 16 hours | 2 | 54,774 | 365 | 28.2 | track, perigee | day 70; one is lost on day 230 | smallest | ASBM, rounder |
| Ellipse of 24 hours, highest | 2 | 71,538 | 477 | 30.6 | track, perigee | none seen in a year | smallest | none found today |
| Ellipse of 24 hours, roundest | 2 | 48,946 | 326 | 27.3 | track | day 105 | serves; roundest found | none found today (Sirius until 2016) |
| Ellipse of 12 hours, apogee held | 2 | 41,311 | 276 | 25.8 | track, perigee, apogee | day 80; one is lost on day 275 | smallest | – |
| Ellipse of 24 hours, apogee held | 2 | 65,999 | 440 | 29.9 | track, perigee, apogee | none seen in a year | smallest | – |

- **Smallest** is proven, and only among regular patterns. For ellipses it also needs a perigee of about 500 km or more.
  Every design here is proven to serve while its orbit is held. Low designs are proven on perfect circles.
- **Farthest** is for the satellite that stands highest; for low orbits it is the distance at 20°, calculated with a
  formula. **More loss** is free-space loss against 1000 km at 20°.
- **Left alone** is one year without engines, calculated by integrating the forces, from one starting date, looked at
  every 5 days. "None seen" is no proof.
- **Cost** of two shells: 1 is the price of one shell. The number is for two shells at 500 km.
- **To be held** is what the engines are for. An ellipse whose apogee "is held" has an inclination at which the apogee
  would wander.
- **Flown by** names the kind of orbit. None of these systems was built for this region and this elevation.
- The region is a box of latitudes and longitudes. Only the low design for the region alone is for the outline of its
  land.

## Three regions, by minimum elevation

| Kind of design | Nordic, 20° | Nordic, 40° | Denmark, 20° | Denmark, 40° | One place at 55° north, 20° | One place at 55° north, 40° |
|---|---|---|---|---|---|---|
| Walker for the band, 550 km | 140 | 374 to 546 | 71 | 212 | 65 | 178 |
| Walker for the band, 1000 km | 56 | 200 | 35 | 91 | 34 | 85 |
| Walker for the band, 1200 km | 44 | 154 | 30 | 74 | 29 | 69 |
| Geostationary | – | – | 1 | – | 1 | – |
| Circle of 6 hours | 5 | 13 | 5 | 11 | 5 | 11 |
| Circle of 12 hours | 4 | 9 | 4 | 6 | 4 | 6 |
| Circle of 24 hours | 3 | 5 | 1ᴳ | 3 | 1ᴳ | 3 |
| Ellipse of 12 hours | 3 | 3 | 2 | 3 | 2 | 3 |
| Ellipse of 16 hours | 2 | 4 | 2 | 3† | 2 | 3 |
| Ellipse of 24 hours | 2 | 2 | 2 | 2 | 2 | 2 |

"374 to 546" are two proven limits. – is impossible. ᴳ is a geostationary satellite. † is an irregular pattern: proven
to serve, not to be the fewest. The Walker rows are for the band, at three heights: fewer satellites from a greater
height are no saving.

## Low designs for a small region

These save satellites on perfect circles. The two columns for the band show whether the saving is still there a little
higher, and the last whether the design still serves when flown with SGP4.

| Region | Elevation | Height | Band, same height | Band, 5 km higher | For the region: satellites in planes | Pattern | Flown with SGP4 |
|---|---|---|---|---|---|---|---|
| Denmark, outline | 25° | 600 km | 84 | 84 | **81** in 81 | regular | no gap found |
| Denmark, outline | 25° | 1281 km | 35 | 35 | **32** in 32 | regular | has gaps |
| Denmark, box | 20° | 510 km | 77 | 77 | **72** in 72 | irregular | has gaps |
| One place at 55° north | 25° | 506 km | 93 | 92 | **81** in 81 | regular | no gap found |
| One place at 55° north | 20° | 1223 km | 29 | 29 | **27** in 27 | irregular | has gaps |
| One place at 35° north | 20° | 485 km | 78 | 77 | **72** in 72 | irregular | no gap found |
| One place at 35° north | 20° | 1625 km | 24 | 24 | **21** in 21 | irregular | no gap found |
| New Zealand, outline | 25° | 497 km | 237 | 235 | **198** in 198 | regular | no gap found |
| New Zealand's main islands, outline | 25° | 1200 km | 52 | 52 | **46** in 46 | regular | no gap found |
| Greenland, outline | 20° | 574 km | 111 | 106 | **105** in 35 | regular | has gaps |

- The rows have different regions, elevations and heights. Compare within a row only.
- New Zealand's 198 for 237 need its small islands far in the south: a band without them takes 192. Greenland's 105 for
  111 are 105 for 106 from 1 km higher.
- Regular designs are proven to serve, irregular ones too, but irregular ones are not proven to be the smallest.
- "Box" and "outline" are two ways to take a country. Irregular designs were not searched for outlines.

## What real systems do

| System | Satellites | Orbit | Keeps a satellite above 20° | Held, or in step |
|---|---|---|---|---|
| ASBM (Norway) | 2 | ellipses of 16 hours | all around from 65° N | too new to say how well the track is held |
| Arktika-M (Russia) | 2 | ellipses of 12 hours | all around from 70° N | track held within 1.6° in eleven months |
| Meridian (Russia) | 5 | ellipses of 12 hours | all around from 40° N | track held within 3.7° in eleven months |
| Michibiki (Japan) | 6 | 24 hours, some inclined | over 50 % of the Earth | track held within 5.6° in eleven months |
| NavIC (India) | 4 | 24 hours, some inclined | over 4 % of the Earth, four at once | track held within 0.3° in eleven months |
| BeiDou, its 24-hour part (China) | 9 | 24 hours, some inclined | over 20 % of the Earth, four at once | track held within 4.7° in eleven months |
| Yaogan-50 (China) | 5 in 5 planes | 955 km, 142°, 14 turns a day | never one always in view | one track today; not known if it is held, or why it was chosen |
| Korsat-1, 2 and 4 (South Korea) | 3 in 3 planes | 572 km, 45°, 59 turns in 4 days | never one always in view | reported to be made for Korea by its inclination (one news page, read through a search engine) |
| OneWeb | 636 in 12 planes | 1175 to 1219 km | a band, not a region; not calculated here | the planes with each other, not the satellites |

- The service is calculated from the orbits of 1 January 2027, on a grid, and is no proof. "Four at once" is what
  navigation needs.
- "Eleven months" ended in March 2025. What a system is for, and the year 2016 for Sirius, come from web pages that were
  read through a search engine only.
- Of 17 low shells of today within 50° of the equator, 16 serve all longitudes alike. The other is Yaogan-50, which
  favours 14 longitudes and not one region.

## What one may say

These sentences the numbers carry:

> For a region that spans the distance between neighbouring ground tracks (24 to 30 degrees of longitude) at all of its
> latitudes, no constellation of one circular shell needs fewer satellites than for the whole band, also if the ground
> track repeats. In a search of Walker Deltas on six repeating tracks for eight regions by the outline of their land, 13
> of 96 cases gave a design that needs fewer than the band 5 km higher and showed no gap when flown with SGP4. For New
> Zealand it saved up to 37 (16 %), and up to 6 (12 %) without its islands in the far south; for Denmark 3 (4 %); and
> nothing for Greenland, the Nordic countries, Uganda and Indonesia.

> Two satellites on 24-hour ellipses always keep one at 20° or higher over the Nordic countries up to the Pole, if
> engines hold their orbits. The smallest Walker constellation at 1000 km has 56. The two are up to 71,538 km away,
> which costs up to 30.6 dB more free-space loss than from 1000 km at 20°.

These they do **not** carry:

- "A regional design never needs fewer satellites." Some do, for a place or a narrow country.
- "A narrow country saves a tenth." Uganda saves nothing, and Denmark's largest savings have gaps with SGP4.
- "Two satellites replace a Walker constellation." They keep one in view. Loss, delay and capacity are another matter.
- "Irregular designs save because of the region." That was tested only for few satellites high up.
- "Two shells never pay." It is proven only for Walker shells that slip in planes and in satellites, at the heights
  looked at.
- "Real constellations show that regional low orbits are useless." We found none that always serves one region. That is
  all.

## A picture of each kind

There is none for two shells.

**Low, for the outline of a country.** The band's minimum falls in steps, and a design can stand just below one.

![The band's minimum about the height of two designs, and the designs](../data/regional_designs/figures/regional_outlines.png)

**Irregular**, for one place at 35° north.

![Ground tracks and satellites in view of an irregular design for one place](../data/beyond_walker/figures/irregular_place.png)

**Circle of 12 hours**, Nordic region.

![Satellites on 12-hour circles](../data/regional_ellipses/figures/circle_12h.png)

**Circle of 24 hours**, here for New Zealand at 40°.

![Satellites on inclined 24-hour circles](../data/regional_ellipses/figures/circle_24h.png)

**Ellipses of 12, 16 and 24 hours**, Nordic region.

![Three satellites on 12-hour ellipses](../data/regional_ellipses/figures/ellipse_12h.png)

![Two satellites on 16-hour ellipses](../data/regional_ellipses/figures/ellipse_16h.png)

![Two satellites on 24-hour ellipses](../data/regional_ellipses/figures/ellipse_24h.png)

**Real: one range of longitudes, and the far north.**

![Michibiki, NavIC and the 24-hour part of BeiDou](../data/real_regional/figures/real_24_hours.png)

![Five real systems on long ellipses, seen from above the North Pole](../data/real_regional/figures/real_ellipses.png)

**Real: one low track for five planes, and planes of different height in step.**

![The track that the five Yaogan-50 share](../data/real_regional/figures/real_one_track.png)

![OneWeb's planes: inclination against height](../data/real_regional/figures/real_oneweb.png)

## What nobody looked at

- Irregular low designs for the wide northern regions, and for the outline of any country.
- The best pair of low shells whose planes turn alike, and three shells.
- Mixed systems, such as a geostationary satellite for the south of a region and ellipses for its north.
- Irregular patterns on high circles, and on ellipses more than a trial.
- Two satellites in view at once, failures and spares.
- Service for a part of the day only.
- Capacity, launch, fuel and radiation.
- Whether the newest real systems hold their tracks: there is one orbit for each.

## Where the rest is

| Page | What it holds |
|---|---|
| [`regional_designs.md`](regional_designs.md) | one low shell on a repeating track: proofs, outlines, all savings |
| [`regional_beyond_walker.md`](regional_beyond_walker.md) | two shells and irregular designs |
| [`regional_ellipses.md`](regional_ellipses.md) | ellipses and high circles, their costs, a year without engines |
| [`real_regional_constellations.md`](real_regional_constellations.md) | the real systems, and how they were found |

`walkersim figure regional-overview --output data/regional_overview/figures` makes the first figure again.
