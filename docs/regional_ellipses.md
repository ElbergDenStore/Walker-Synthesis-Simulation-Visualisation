# What is possible for a region when the orbit may be an ellipse or geosynchronous

All kinds of design for a region, side by side: [`regional.md`](regional.md).

The website and the paper use low circular orbits, and `docs/regional_designs.md` found that a region gains little there over
its whole band of latitudes. Real regional systems do something else: a few satellites far away, on orbits that linger over
the region. This page reports how few are enough, and what one gives up for it (issue 75, decision D68). It is a study to
look at; nothing of it is in the website or the paper.

## The answer

**Two satellites are enough for the whole Nordic region up to the Pole**, where the smallest Walker constellation at 1000 km
has 56 (minimum elevation 20°). At 40° it is still two, against 200. They fly on 24-hour ellipses, 12 hours apart, and one of
them always stands at 52.5° or higher at every place of the region. But they are up to 71 500 km away, which costs 31 dB and
half a second up and down. **These are different things, not a better Walker constellation:** three satellites at 40 000 km
are not three satellites at 1000 km.

Some words first:

- **Ellipse, apogee stays.** The apogee is the highest point of an ellipse. A satellite is slow there, so it lingers. The
  flattened Earth turns an ellipse within its plane, but not at an inclination of 63.43 or 116.57 degrees: there the apogee
  stays over its latitude. These are the columns "24 h ellipse" to "8 h ellipse", by the time of one turn.
- **Ellipse, apogee held.** Any other inclination. The satellites have to work against the turning of the apogee.
- **Circle.** Any inclination. **GEO**: geostationary, the circle of 24 hours above the equator.
- **Corrected orbits.** All numbers are for satellites that repeat their ground track, and whose engines keep them on it.
  What happens without that is further down ("If nobody corrects the orbits").
- **Regular pattern.** The satellites are spread evenly, as in a Walker constellation, and all have the same shape of orbit,
  the same inclination and the same direction of the perigee. All ways to do that were searched. Constellations that mix
  shapes or directions were not, and nothing is shown about them.

The regions are boxes of latitude and longitude. "Nordic" reaches from Greenland to Svalbard and the Pole, with the sea
between and a part of Canada. "The paper's region" is the box of the paper on Walker constellations, nearly the same but
without the last six degrees to the Pole.

| Region | Latitudes | Longitudes |
|---|---|---|
| Greenland | 59.8° N to 83.6° N | 72.9° W to 11.3° W |
| Nordic countries to the Pole | 54.6° N to 90.0° N | 72.9° W to 33.7° E |
| The paper's region | 54.6° N to 83.7° N | 73.2° W to 33.5° E |
| New Zealand | 52.6° S to 34.4° S | 165.9° E to 178.6° E |
| Denmark | 54.6° N to 57.8° N | 8.0° E to 15.2° E |
| One place at 55° north | 55.0° N | 10.0° E |
| One place at 35° north | 35.0° N | 10.0° E |
| One place on the equator | 0.0° N | 10.0° E |

The fewest satellites that always keep at least one above the minimum elevation for every place of the region:

| Region | GEO | 24 h circle | 12 h circle | 6 h circle | 24 h ellipse | 16 h ellipse | 12 h ellipse | 8 h ellipse | 24 h ellipse, apogee held | 12 h ellipse, apogee held | Walker 1200 km | Walker 1000 km | Walker 550 km |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **Elevation 20°** |  |  |  |  |  |  |  |  |  |  |  |  |  |
| Greenland | – | 3 | 4 | 5 | 2 | 2 | 2 | 3 | 2 | 2 | 33 | 45 | 118 |
| Nordic countries to the Pole | – | 3 | 4 | 5 | 2 | 2 | 3 | 3 | 2 | 2 | 44 | 56 | 140 |
| The paper's region | – | 3 | 4 | 5 | 2 | 2 | 3 | 3 | 2 | 2 | 42 | 56 | 140 |
| New Zealand | 1 | 1ᴳ | 5 | 8 | 2 | 3 | 3 | 3† | 1ᴳ | 2 | 43 | 55 | 133 |
| Denmark | 1 | 1ᴳ | 4 | 5 | 2 | 2 | 2 | 3 | 1ᴳ | 2 | 30 | 35 | 71 |
| One place at 55° north | 1 | 1ᴳ | 4 | 5 | 2 | 2 | 2 | 3 | 1ᴳ | 2 | 29 | 34 | 65 |
| One place at 35° north | 1 | 1ᴳ | 4 | 5 | 2 | 3 | 3 | 3† | 1ᴳ | 2 | 30 | 37 | 68 |
| One place on the equator | 1 | 1ᴳ | 3 | 4 | 2 | 4 | 3 | 4 | 1ᴳ | 3 | 11 | 12 | 18 |
| **Elevation 25°** |  |  |  |  |  |  |  |  |  |  |  |  |  |
| Greenland | – | 3 | 4 | 6 | 2 | 2 | 2‡ | 3 | 2 | 2 | 48 | 64 | 172 |
| Nordic countries to the Pole | – | 4 | 5 | 7 | 2 | 3 | 3 | 3 | 2 | 2 | 62 | 82 | 200 |
| The paper's region | – | 3 | 5 | 7 | 2 | 3 | 3 | 3 | 2 | 2 | 62 | 78 | 200 |
| New Zealand | 1 | 1ᴳ | 5 | 9 | 2 | 3† | 3 | 4 | 1ᴳ | 3* | 59 | 80 | 198 |
| Denmark | – | 3* | 5 | 6 | 2 | 2‡ | 2‡ | 3 | 2* | 2 | 38 | 46 | 91 |
| One place at 55° north | 1 | 1ᴳ | 5 | 6 | 2 | 2‡ | 2‡ | 3 | 1ᴳ | 2 | 35 | 44 | 85 |
| One place at 35° north | 1 | 1ᴳ | 5 | 6 | 2 | 3 | 3 | 4 | 1ᴳ | 3* | 38 | 45 | 89 |
| One place on the equator | 1 | 1ᴳ | 4 | 5 | 2‡ | 5 | 3 | 5 | 1ᴳ | 3 | 12 | 14 | 22 |
| **Elevation 40°** |  |  |  |  |  |  |  |  |  |  |  |  |  |
| Greenland | – | 4 | 7 | 10 | 2 | 3 | 3 | 4 | 2 | 2 | 131 | 172 | 307 to 468 |
| Nordic countries to the Pole | – | 5 | 9 | 13 | 2 | 4 | 3 | 5 | 2 | 2 | 154 | 200 | 374 to 546 |
| The paper's region | – | 5 | 9 | 13 | 2 | 4 | 3 | 5 | 2 | 2 | 154 | 200 | 359 to 546 |
| New Zealand | – | 3 | 7 | 14 | 2 | 4 | 3 | 4 | 2 | 3 | 143 | 198 | 339 to 779 |
| Denmark | – | 3 | 6 | 11 | 2 | 3† | 3 | 4 | 2 | 2 | 74 | 91 | 212 |
| One place at 55° north | – | 3 | 6 | 11 | 2 | 3 | 3 | 4 | 2 | 2 | 69 | 85 | 178 |
| One place at 35° north | 1 | 1ᴳ | 6 | 11 | 2 | 4 | 3 | 4 | 1ᴳ | 3 | 71 | 88 | 183 |
| One place on the equator | 1 | 1ᴳ | 5 | 6 | 3 | >6 | 4 | 5 | 1ᴳ | 3 | 19 | 22 | 35 |
| **Elevation 60°** |  |  |  |  |  |  |  |  |  |  |  |  |  |
| Greenland | – | 7 | 16 | >19 | 3 | >6 | 6 | >6 | 2 | 4* | 322 to 492 | 429 to 658 | 1137 or more |
| Nordic countries to the Pole | – | 8 | >16 | >22 | 4 | >6 | >6 | >6 | 3* | >6 | 392 to 559 | 524 to 752 | 1364 or more |
| The paper's region | – | 8 | >16 | >23 | 3 | >6 | >6 | >6 | 3* | >6 | 377 to 559 | 503 to 752 | 1321 or more |
| New Zealand | – | 4 | 12 | >17 | 4 | >6 | 5 | >6 | 2 | 3 | 351 to 798 | 473 to 1078 | 1272 or more |
| Denmark | – | 4 | 11 | >17 | 2 | 4 | 3 | 5 | 2 | 3 | 220 | 197 to 752 | 484 or more |
| One place at 55° north | – | 4 | 11 | >16 | 2 | 4 | 3 | 5 | 2 | 3 | 183 | 184 to 750 | 378 or more |
| One place at 35° north | – | 3 | 10 | >16 | 4 | >6 | 4† | 6 | 2 | 3 | 188 | 189 to 1078 | 389 or more |
| One place on the equator | 1 | 1ᴳ | 8 | 10 | 4† | >6 | >6 | >6 | 1ᴳ | 3 | 36 | 39 to 42 | 64 to 70 |

- **Every design behind a number is proven to serve**, at all places and all moments, on corrected orbits.
- **A plain number is also proven to be the smallest** of its kind, among regular patterns. For ellipses this has a limit:
  the perigee, the lowest point, is not below about 500 km (see "How it was decided"). Plain Walker numbers are proven for
  the whole band of latitudes.
- **A single satellite is never enough where the table has a plain 2**, and one satellite has no other arrangement. So two
  cannot be beaten there.
- **ᴳ** The best orbit of this kind lies above the equator, so these are geostationary satellites. A 1ᴳ is the same satellite
  as in the column GEO. Larger numbers (in the table of widths further down) can be higher than the one under GEO: a regular
  pattern spreads its satellites evenly over the whole circle, also where the region never sees them, while those counted
  under GEO stand where the region needs them.
- **\*** A smaller pattern was too close to call. The best orbit that the search found for it falls short by 0.5 to 2.5° in
  this table (`undecided` in `fewest.csv`). A second search of these cases, begun from orbits that an independent referee had
  found, came to 0.4 to 2.1°; its orbits are in `test_stored_tables.py`. Better ones may exist, so these cases may still be
  decided either way.
- **†** Satellites in irregular places need fewer than any regular pattern. They are proven to serve, but not to be the
  fewest. This was a trial, so other numbers above 2 may be beaten too.
- **‡** The same, and proven to be the fewest: two satellites serve, and one never does.
- **–** is impossible. **>6** is not a proof of anything: with up to 6 satellites nothing was found. For circles, **>16** and
  the like mean that so many were searched or are proven not to be enough; one pattern of 16 for the paper's region stayed
  open.
- **"307 to 468"** are two proven limits for a Walker constellation, where the search would take hours: fewer never cover,
  and so many do.

Could a *low* constellation built for the region alone do better than the Walker one? Hardly: on a low track that repeats, a
design of its own saves nothing for the wide boxes, 2 of 37 satellites for Denmark at 25°, and at most 13 % for a single
place ([`regional_designs.md`](regional_designs.md)).

![Satellites by region: a handful on orbits that linger, tens to hundreds for a Walker constellation](../data/regional_ellipses/figures/ellipses_against_walker.png)

The bars go from 1200 km (fewest) to 550 km (most). Where they turn pale, only the two limits are known. Regular patterns
only; circles that are geostationary are shown as that.

## See it

In each map the thick line is where a satellite is the highest one for *some* place of the region. Below is the place of the
region that is served worst, over one repetition of the track. The eccentricity says how long an ellipse is: 0 is a circle,
and close to 1 it is very long. In full, it and the angles are in the JSON file beside each picture.

![Two satellites on 24-hour ellipses over the Nordic region](../data/regional_ellipses/figures/ellipse_24h.png)

**24 h ellipse, apogee stays.** Two satellites in two planes follow each other on one ground track, 12 hours apart. Each is
over the north for most of the day. *Flown by:* Sirius, until 2016 (see "Known systems").

![Two satellites on 16-hour ellipses](../data/regional_ellipses/figures/ellipse_16h.png)

**16 h ellipse, apogee stays.** Each track has three apogees, 120 degrees of longitude apart, and repeats after two days. The
two satellites fly on two tracks, so the map shows six. That suits a region around the Pole, and less a country farther
south. *Flown by:* the two satellites of the Arctic Satellite Broadband Mission, on one track.

![Three satellites on 12-hour ellipses](../data/regional_ellipses/figures/ellipse_12h.png)

**12 h ellipse, apogee stays.** Three satellites, never below 46.4°. The track has two apogees, one near Iceland and one half
the Earth away in the far east of Russia, from where the satellite still serves across the Pole.

![Two satellites on 24-hour ellipses over New Zealand](../data/regional_ellipses/figures/held_ellipse_24h.png)

**24 h ellipse, apogee held.** At 58.4 degrees of inclination two satellites keep above 61° over all of New Zealand. The
flattening would turn the apogee by 1.4 degrees a year, and the Sun and the Moon add to it. Left alone for a year, no gap was
seen in this design.

![Three satellites on inclined geosynchronous circles](../data/regional_ellipses/figures/circle_24h.png)

**24 h circle.** Three satellites for 40° over New Zealand, on a figure of eight and at nearly the same distance all day.
Japan's Michibiki flies a slightly stretched one.

![Four satellites on 12-hour circles](../data/regional_ellipses/figures/circle_12h.png)

**12 h circle**, as navigation satellites fly. Four for the whole Nordic region at 20°. They pass over the Pole, which the
map draws as its upper edge.

Any other case of the table: `uv run walkersim figure ellipse-24h --region Denmark --min-elevation-deg 60`.

## What it costs

"Highest" is the design that keeps its satellites highest in the sky. "Roundest" is the roundest ellipse found with as many
satellites. "In use" is the part of its time in which a satellite stands highest over some place of the region, "in view" the
part in which the place that sees it least has it above the minimum elevation. The last two columns are about satellites that
nobody corrects, for one year, by two calculations: an integration of the forces, and SGP4, the usual model for predicting
satellites. The notes below say how to read them.

| Region, elevation | Orbit | Satellites | Heights (km) | Always above | Distance up to (km) | There and back (ms) | More loss than from 1000 km (dB) | Across the sky up to (°/min) | In use | In view | Left alone: first gap | the same with SGP4 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Nordic, 20° | 24 h ellipse, highest | 2 | 886 to 70,677 | 52.55° | 71,538 | 477 | 30.6 | 0.34 | 86 % | 81 % | none in a year | none in a year |
| Nordic, 20° | 24 h ellipse, roundest | 2 | 23,520 to 48,051 | 20.45° | 48,946 | 326 | 27.3 | 0.28 | 58 % | 51 % | day 105 | day 195 |
| Nordic, 20° | 16 h ellipse, roundest | 2 | 1,294 to 50,315 | 20.18° | 54,011 | 360 | 28.1 | 1.35 | 76 % | 68 % | day 40 | not tested |
| Nordic, 20° | 12 h ellipse, highest | 3 | 499 to 39,853 | 46.44° | 41,178 | 275 | 25.8 | 0.30 | 52 % | 52 % | day 345, a satellite is lost | none in a year |
| Nordic, 20° | 24 h circle | 3 | 35,786 | 21.95° | 39,372 | 263 | 25.4 | 0.39 | 45 % | 34 % | day 270 | day 290 |
| Nordic, 20° | 12 h circle | 4 | 20,183 | 22.38° | 23,482 | 157 | 20.9 | 0.69 | 38 % | 29 % | day 210 | not tested |
| Nordic, 20° | 6 h circle | 5 | 10,353 | 20.34° | 13,422 | 90 | 16.0 | 1.64 | 32 % | 24 % | none in a year | not tested |
| Denmark, 20° | Geostationary | 1 | 35,787 | 24.22° | 39,136 | 261 | 25.3 | 0.00 | 100 % | 100 % | day 190 | day 190 |
| Denmark, 40° | 24 h ellipse, roundest | 2 | 29,558 to 42,013 | 40.13° | 42,128 | 281 | 29.4 | 0.28 | 50 % | 50 % | day 60 | day 45 |
| Denmark, 40° | 24 h circle | 3 | 35,785 | 51.77° | 36,957 | 247 | 28.3 | 0.32 | 35 % | 41 % | day 325 | day 335 |
| Denmark, 60° | 24 h ellipse, highest | 2 | 10,875 to 60,695 | 64.71° | 60,796 | 406 | 34.6 | 0.15 | 52 % | 54 % | none in a year | none in a year |
| New Zealand, 40° | 24 h ellipse, apogee held | 2 | 17,528 to 54,042 | 61.25° | 54,692 | 365 | 31.7 | 0.22 | 57 % | 64 % | none in a year | none in a year |
| New Zealand, 40° | 24 h circle | 3 | 35,786 | 55.69° | 36,739 | 245 | 28.2 | 0.29 | 42 % | 44 % | none in a year | none in a year |
| New Zealand, 40° | 12 h circle | 7 | 20,182 | 43.63° | 21,753 | 145 | 23.7 | 0.49 | 17 % | 15 % | none in a year | not tested |

- **Delay** is for the way to the satellite and back to the ground. Going through a satellite at 1000 km at 20° elevation
  takes 14 ms.
- **Loss** is free-space loss at the longest distance, against a satellite at 1000 km that stands *at the minimum elevation*.
  So the same design loses more against the nearer satellite at 40° than at 20°. 30 dB are a factor of 1000 in power, or an
  antenna with 32 times the diameter on one of the two sides. One can also read it as area: the same satellite antenna lights
  up an area a thousand times as large.
- **Across the sky.** The 24-hour orbits of this table move by at most 0.39 degrees a minute. A satellite passing overhead at
  1000 km moves 25 degrees a minute. Hand-overs are rare: in the figures above, the worst place changes its satellite twice a
  day on the 24-hour ellipse and eight times on the 12-hour circle.
- **If one of two fails**, the other is in view for the part of the day that the table gives. For the highest Nordic design
  that is 81 %, so the worst place is without service for about 5 hours a day. For the roundest it is 51 %, and half of the
  day is lost.
- **The round ellipse.** If 20° are enough, the Nordic region can have two satellites between 23 500 and 48 100 km in place
  of 890 and 70 700 km. They are nearer, and they stay away from the air and from much of the radiation belts. But they just
  reach 20°, and so they need correcting sooner.
- **Left alone.** The day of the first gap, which is the first look at which some place had no satellite above the minimum
  elevation. The satellites are looked at every 5 days, at 60 places and 1500 moments chosen at random. So "none in a year"
  means that no gap was *seen*; a short one can be missed. "A satellite is lost" if it comes below 120 km above the
  equatorial radius. "Not tested": SGP4 leaves out what matters most on this orbit. More under "If nobody corrects the
  orbits".
- **Radiation.** The long ellipses pass the radiation belts twice in every turn. Trichtchenko, Nikitina, Trishchenko and
  Garand (Advances in Space Research 54, 2014, 2398) calculated the dose for such orbits with turns of 6 to 24 hours, and
  call those of 14 hours and longer good candidates. Only the abstract was read here, through a search engine. Nothing about
  radiation was calculated.

### Why so few

Two things make the numbers small, and the table separates them. All at 20°:

| Region | Walker 1000 km | In use | At work at once | 24 h ellipse | In use | At work at once |
|---|---|---|---|---|---|---|
| Greenland | 45 | 8 % | 3.7 | 2 | 72 % | 1.4 |
| Nordic countries to the Pole | 56 | 13 % | 7.5 | 2 | 86 % | 1.7 |
| The paper's region | 56 | 12 % | 6.9 | 2 | 86 % | 1.7 |
| New Zealand | 55 | 4 % | 2.2 | 2 | 59 % | 1.2 |
| Denmark | 35 | 4 % | 1.3 | 2 | 52 % | 1.0 |
| One place at 55° north | 34 | 3 % | 1.0 | 2 | 50 % | 1.0 |
| One place at 35° north | 37 | 3 % | 1.0 | 2 | 50 % | 1.0 |
| One place on the equator | 12 | 8 % | 1.0 | 2 | 50 % | 1.0 |

- **A low satellite is elsewhere for most of its time.** It serves the Nordic region for 13 % of its time and Denmark for 4
  %. The 24-hour ellipses are in use for more than half of theirs. For a small region this is the whole difference: about one
  satellite is at work at a time, whether 35 fly or 2.
- **From far away one satellite sees the whole region.** At 20° of elevation a satellite sees 1.9 % of the Earth from 1000
  km, 17 % from the 6-hour circle, 23 % from the 12-hour circle and 26 % from the geostationary height. So for the Nordic
  region 7.5 low satellites have to be at work at once, and 1.7 of the far ones. The circle of 6 hours lingers nowhere, and
  needs only 5 satellites for this reason alone.

## Where a handful is enough, and where not

- **High latitudes: clearly.** From about 62 degrees on, a geostationary satellite stands below 20°, and the Walker
  constellation has to cover a whole polar cap. Two satellites on a 24-hour ellipse serve Greenland, the Nordic region and
  the paper's region at 20, 25 and 40°.
- **Middle latitudes: one geostationary satellite is often enough.** It stands at 24.2° or higher over all of Denmark and at
  29.6° over New Zealand. Ellipses gain something only if the satellite has to stand higher: two keep 64.7° over Denmark. One
  satellite never does that on any of the kinds of orbit that were searched.
- **High minimum elevations are where 24-hour orbits are strongest.** From 20 to 60° the number for Denmark goes from 1 to 2,
  and that of the Walker constellation at 1200 km from 30 to 220. With shorter turns this ends: at 60°, nothing was found for
  the wide northern regions with up to 6 satellites on ellipses of 16 hours and less, but for Greenland on 12 hours.
- **The equator: no.** An ellipse lingers in the north or in the south. For a place on the equator one geostationary
  satellite stands in the zenith for ever, and even the Walker constellation is small (one ring of 12 at 1000 km).
- **Wide regions cost more, but slowly** (next section). Two satellites on 24-hour ellipses still serve half the Earth's
  longitudes between 55 and 70° north.
- **Many users: no.** Nothing here counts capacity. A few satellites far away give each user very little.

## What the width of a region costs

Satellites for 20° / 40° of minimum elevation, for boxes of 15 degrees of latitude:

| Latitudes | Width | GEO | 24 h circle | 24 h ellipse | 16 h ellipse | 12 h ellipse |
|---|---|---|---|---|---|---|
| 35 to 50° north | 0° | 1 / – | 1ᴳ / 3 | 2 / 2 | 3 / 4 | 3 / 3 |
| 35 to 50° north | 30° | 1 / – | 1ᴳ / 3 | 2 / 2 | 3 / 4 | 3 / 3 |
| 35 to 50° north | 60° | 1 / – | 1ᴳ / 3 | 2 / 2 | 3 / 4 | 3 / 3 |
| 35 to 50° north | 90° | 2 / – | 3 / 4 | 2 / 2 | 3 / 5 | 3 / 3 |
| 35 to 50° north | 120° | 2 / – | 3 / 6 | 2 / 3 | 3 / 5 | 3 / 5 |
| 35 to 50° north | 180° | 3 / – | 5ᴳ / 8 | 2 / 3 | 3 / 5 | 4* / 5 |
| 55 to 70° north | 0° | – / – | 3 / 3 | 2 / 2 | 2 / 3 | 2 / 3 |
| 55 to 70° north | 30° | – / – | 3 / 4 | 2 / 2 | 2 / 4 | 2 / 3 |
| 55 to 70° north | 60° | – / – | 3 / 4 | 2 / 2 | 2 / 4 | 3 / 3 |
| 55 to 70° north | 90° | – / – | 3 / 4 | 2 / 2 | 2 / 4 | 3 / 3 |
| 55 to 70° north | 120° | – / – | 3 / 5 | 2 / 2 | 2 / 4 | 3 / 3 |
| 55 to 70° north | 180° | – / – | 4 / 6 | 2 / 2 | 2 / 4 | 3 / 4 |

![Satellites against the width of a region](../data/regional_ellipses/figures/ellipses_by_width.png)

The figure is for 40°, where a geostationary satellite stands too low for both bands.

In low orbits the width stops mattering after 24 to 30 degrees, because neighbouring tracks are that far apart. From high up
it is the other way round: up to 60 degrees of longitude cost next to nothing, and the numbers grow beyond that. Near the
Pole the longitudes come together, and the width matters less. All longitudes at once were not searched.

## If nobody corrects the orbits

All designs of `fewest.csv` and `gentlest.csv` were flown for a year from 1 January 2027 without any correction, and looked
at every 5 days. Two calculations were used (`left_alone.csv`):

- **An integration** of the motion with the gravity of the Earth to degree and order 4, the Sun and the Moon; no drag and no
  pressure of sunlight. It matters that the gravity is uneven: a satellite that repeats its track meets the same bumps in
  every turn, and their small pushes add up (resonance). The field is EGM96; the places of the Sun and the Moon come from the
  short formulas of the Astronomical Almanac.
- **SGP4**, the usual model for predicting satellites. It has this resonance only for orbits of 24 hours, and for long
  ellipses of 12 hours. For all others its year would say nothing, and the table says "not tested".

**The start is trimmed for the integration, and not for SGP4.** The designs are given by mean elements, without the small
waves that the flattening makes within each turn. The integration takes its first places from SGP4, and then changes the
speed of each satellite a little, until it keeps the time of the design over the first 10 days. An operator would do the
same, and without it a satellite runs away because its first height is off by a hundred metres or so, not because something
pushes it. SGP4 starts from mean elements itself and was left as it is. It matters by weeks: untrimmed, the Nordic circles of
12 hours have their first gap on day 230, and not on day 210.

Each look is at 60 places and 1500 moments of one repetition of the track, at random, so a gap can be missed: on corrected
orbits such samples stood up to 2.7° above the true lowest elevation. Heights are looked at only in the first turn of each
look. A satellite that comes below 120 km above the equatorial radius is counted as lost, and with it the constellation. The
table has every kind of orbit that was searched, also those that the table of the answer leaves out. A case is one region and
elevation; a design that serves several elevations is several cases.

| Orbit | Cases | With 0.3° to spare | Of these, serve after a month | No gap in a year | First gap after (days) | Of all cases, a satellite lost in a year | SGP4: no gap in a year | SGP4: lost |
|---|---|---|---|---|---|---|---|---|
| Geostationary | 12 | 12 | 12 | 0 | 170 to 305 | 0 | 0 of 12 | 0 |
| 24 h circle | 32 | 31 | 31 | 8 | 100 to 360 | 0 | 8 of 31 | 0 |
| 12 h circle | 30 | 28 | 28 | 19 | 185 to 315 | 0 | not tested | not tested |
| 8 h circle | 28 | 25 | 25 | 6 | 35 to 315 | 0 | not tested | not tested |
| 6 h circle | 25 | 21 | 21 | 20 | 245 | 0 | not tested | not tested |
| 4 h circle | 18 | 17 | 17 | 13 | 80 to 355 | 0 | not tested | not tested |
| 3 h circle | 12 | 9 | 9 | 9 | – | 0 | not tested | not tested |
| 24 h ellipse, apogee stays | 32 | 31 | 31 | 22 | 135 to 320 | 6 | 23 of 31 | 6 |
| 16 h ellipse, apogee stays | 25 | 23 | 23 | 2 | 70 to 305 | 9 | not tested | not tested |
| 12 h ellipse, apogee stays | 29 | 29 | 29 | 0 | 45 to 350 | 23 | 4 of 29 | 14 |
| 8 h ellipse, apogee stays | 27 | 26 | 26 | 4 | 90 to 230 | 0 | not tested | not tested |
| 6 h ellipse, apogee stays | 22 | 22 | 22 | 9 | 100 to 315 | 0 | not tested | not tested |
| 24 h ellipse, apogee held | 32 | 32 | 32 | 15 | 150 to 340 | 2 | 15 of 32 | 2 |
| 16 h ellipse, apogee held | 31 | 30 | 28 | 3 | 20 to 350 | 20 | not tested | not tested |
| 12 h ellipse, apogee held | 30 | 30 | 24 | 0 | 20 to 245 | 16 | 0 of 26 | 13 |
| 8 h ellipse, apogee held | 29 | 29 | 27 | 0 | 15 to 175 | 0 | not tested | not tested |
| **Together** | 414 | 395 | 385 | 130 |  | 76 |  |  |

Cases with less than 0.3° to spare are left out of the middle columns, because they fail from the first day on for want of
room, not by drifting. Designs whose apogee has to be held are not held here either.

How rough these days are: for Greenland's two satellites on 24-hour ellipses at 20°, one comes down on day 175 in the
integration and on day 200 with SGP4; an independent referee got 195 and 243. Where both calculations have the resonance and
nothing is lost, half of the first gaps are at most 5 days apart, and the farthest 165. For the designs of `fewest.csv` alone
it is 5 and 115, for the rounder ones of `gentlest.csv`, which begin with little to spare, 15 and 165: the round Nordic
ellipse in the table of costs has day 105 and day 195. Another starting date was not tried.

What has to be corrected, from this:

- **The track**, that is the time of one turn. A geostationary satellite left alone is drawn towards 75° east or 105° west
  and leaves its region after 6 to 10 months. Circles of 12 hours look quiet with SGP4, which lacks their resonance; with it,
  9 of the 28 cases have a gap within the year, the first after 185 days. Real satellites say the same: of 36 GPS satellites
  on such orbits, 23 changed their height with their engines by 1.3 to 8.3 km at a time within eleven months, while other
  navigation systems, whose tracks repeat only after 8 to 10 days, needed little
  ([`real_regional_constellations.md`](real_regional_constellations.md)).
- **The perigee.** The Sun and the Moon raise and lower it. In 76 of the 414 cases a satellite comes below 120 km within the
  year and is lost. All of these are ellipses that begin with a perigee below 1000 km, and there are 179 such cases. So a
  perigee of 500 km is a limit of the search and not a good orbit. None of the rounder ellipses of `gentlest.csv` is lost,
  but they have gaps sooner, because they begin with little to spare.
- **The apogee**, at any inclination other than 63.43 or 116.57 degrees. The flattening turns it by 1 to 12 degrees a year on
  24-hour orbits, and by far more on shorter ones: with turns of 12 hours and less, no design whose apogee has to be held
  serves for a year, and some fail within weeks.
- **The planes against each other.** Satellites in different planes feel the Moon differently. That is slow: 22 of the 31
  cases on 24-hour ellipses whose apogee stays have no gap in a year. Of the nine others, five fail because a satellite is
  lost, four of them over Greenland.

## Known systems

Do real systems have as many satellites as the search finds for their regions? The table compares how high each system always
keeps a satellite over a region of our choice, and the fewest satellites with which the search reaches the same whole degree,
on an orbit of the same period.

| System | Region here | As it flies | Always above | The search needs | Its highest design | Always above |
|---|---|---|---|---|---|---|
| ASBM | North of 65° north | 2 satellites, 7,500 to 44,094 km, 63° | 22.16° | **2** for 22° | 503 to 51,108 km, 116.57° | 31.35° |
| Michibiki | Tokyo | 3 satellites, 32,623 to 38,947 km, 38.35° | 73.98° | **3** for 73° | 28,993 to 42,578 km, 43.1° | 80.1° |
| Sirius | The 48 states of the US | 3 satellites, 24,457 to 47,114 km, 63.3° | 41.11° | **2** for 41° | 16,154 to 55,417 km, 63.43° | 42.17° |

- **Two of the three are found again.** The Cabinet Office of Japan says that near Tokyo one of the three always stands at
  70° or more; here it is 73.98°.
- **Sirius is not.** Two satellites on a longer ellipse reach 41° over the same box. But with three, Sirius had at least two
  in view at all times, against fading of the signal (spatial diversity; [Electronic Design, "Satellite radio gets
  serious"](https://www.electronicdesign.com/technologies/embedded/digital-ics/article/21759064/satellite-radio-gets-serious)).
  The search asks for one. The 41° also hang on the longitude of its apogee, which is not in the sources read here: 96° west
  is assumed, the middle of the box. At 90° it would be 38.9°, at 100° 39.6°.
- **The real ones fly rounder ellipses than the search's highest design.** The search asks only for elevation; the perigee of
  7500 km of the Arctic satellites is far above that of its design.
- *Sources.* The orbits of the first two: the catalogue of 1 January 2027, as measured in `data/real_regional/`. That the two
  Arctic satellites are 8 hours apart: [Store norske leksikon](https://snl.no/Arctic_Satellite_Broadband_Mission).
  Michibiki's three satellites and the 70°: [qzss.go.jp](https://qzss.go.jp/en/technical/technology/orbit.html). Sirius'
  orbit: [Spaceflight Now, August 2000](https://spaceflightnow.com/news/n0008/13sirius1/); three satellites a third of a turn
  apart, and the years: [Wikipedia, "Tundra orbit"](https://en.wikipedia.org/wiki/Tundra_orbit). All these pages were read
  through a search engine, not opened.

## How it was decided

**The orbits.** An ellipse that goes around R times while the Earth turns D times under its plane. The flattening turns that
plane, and this is in the condition (`geometry/repeating_ellipse.py`).

**That a design serves: proven.** The check for circles (`docs/certificate.md`) does not hold for ellipses, so there is a new
one (`exact_coverage/ellipse_check.py`). On a repeating track, "every place, always" is a box of latitude, longitude and
phase. It is cut into small boxes. Within one, a place moves by at most so much and a satellite by at most so much, so the
direction between them turns by at most arcsin(movement / distance), and the elevation changes by no more than that and the
turn of the vertical. This needs neither a circle nor equal heights. It is simpler and coarser than the bound for circles. No
moments are sampled, so none can be missed.

**That fewer never serve: proven for regular patterns, and within a limit.** The open numbers of a pattern (eccentricity,
inclination, argument of perigee, longitude) are cut into boxes in the same way. A box is ruled out by one place and phase at
which every satellite stays too low for every orbit of the box (`synthesis/regional_ellipses/none_covers.py`). Of the 414
designs of `fewest.csv`, 25 have a smaller pattern that stayed open (by kind in the table under "What was searched and
checked").

The limit is the eccentricity. Search and proof use the same one: that at which the perigee would be at 500 km if the Earth
were round. The flattening moves it, depending on the inclination: to 498 to 502 km with one turn a day, 496 to 504 with two,
493 to 507 with three and 490 to 510 with four. So some orbits that run westward (inclination above 90 degrees) with a
perigee just above 500 km were not searched. The stored designs go down to 495 km. The first proof, that a design serves,
needs no such limit.

**What was searched and checked**

| Orbit | Cases with a design | Different designs | A smaller pattern is open |
|---|---|---|---|
| Geostationary | 12 | 5 | 0 |
| 24 h circle | 32 | 22 | 1 |
| 12 h circle | 30 | 28 | 0 |
| 8 h circle | 28 | 26 | 2 |
| 6 h circle | 25 | 25 | 0 |
| 4 h circle | 18 | 17 | 0 |
| 3 h circle | 12 | 11 | 2 |
| 24 h ellipse, apogee stays | 32 | 15 | 0 |
| 16 h ellipse, apogee stays | 25 | 20 | 1 |
| 12 h ellipse, apogee stays | 29 | 15 | 0 |
| 8 h ellipse, apogee stays | 27 | 17 | 0 |
| 6 h ellipse, apogee stays | 22 | 17 | 0 |
| 24 h ellipse, apogee held | 32 | 14 | 3 |
| 16 h ellipse, apogee held | 31 | 16 | 6 |
| 12 h ellipse, apogee held | 30 | 13 | 3 |
| 8 h ellipse, apogee held | 29 | 18 | 7 |
| **Together** | 414 | 279 | 25 |

A case is one region and minimum elevation. One design can serve several, so the 414 cases are 279 different designs.

- An independent referee derived both proofs again and attacked them with code of its own, 4000 and 6000 random attacks: no
  fault found. All stored designs kept the stated elevation, and 29 of the unmarked numbers were not beaten.
- 40 random constellations and regions against 20 000 samples each, with another formula for the elevation: none lower than
  proven. 100 random movements against the limit of a satellite's movement, 200 boxes of orbits against the limit of the
  second proof.
- Circles against the two existing proofs: the lowest elevation agrees with `region_check.py` on 12 constellations, and the
  smallest numbers for Greenland on 12 and 6 hours with the search of `docs/regional_designs.md`.
- An optimiser tried to beat the second proof, for 70 random cases of `fewest.csv` with one satellite fewer: 332 searches,
  and the nearest miss was 0.6°. The script of that is not in the repository. `test_none_covers.py` does the same for 6
  cases.
- The gravity of the Earth term by term against another field (JGM-3) written out in another way, and the drift of 12-hour
  circles over 40 days against theory: within 3 %. The two terms (3,2) and (4,4) of the field do all of it
  (`test_gravity.py`, `test_integrated.py`).
- SGP4 in this package against the public Python package `sgp4`, for four orbits of 12 to 24 hours over a year: equal to 1 mm
  (`test_flown.py`). (`walkersim simulate` takes no ellipses, and the package's Kepler propagator flies circles only. Nothing
  of them was changed: the class `Sgp4Cpu` takes ellipses as it is.)
- The 605 cases of `fewest.csv` and `widths.csv` were proven again as they are stored.
- All 414 cases on the first days with SGP4, at 60 places and 1500 random moments: the lowest elevation seen is never more
  than 0.3° below the proven one. It is up to 2.7° above it, because random samples miss the worst moment: the ideal orbits
  at the same places and moments give the same to 0.35°.

## What was not searched

- **Irregular places** other than as a trial: on ellipses whose apogee stays, one shape for all satellites, for the numbers
  from 3 to 5 in `fewest.csv`. It beat 13 of 98 (`irregular.csv`); in six of these two satellites are left, which is proven
  to be the fewest. So it is the first place to look for more. Circles were not tried, although irregular places win there
  too: for the widest box at 35 to 50° north, 3 geostationary satellites do what takes 5 in a regular pattern.

| Orbit | Numbers tried | Beaten |
|---|---|---|
| 24 h ellipse, apogee stays | 8 | 2 |
| 16 h ellipse, apogee stays | 19 | 4 |
| 12 h ellipse, apogee stays | 25 | 4 |
| 8 h ellipse, apogee stays | 26 | 2 |
| 6 h ellipse, apogee stays | 20 | 1 |
| **Together** | 98 | 13 |

- **Mixed systems**, for example geostationary satellites for the south of a region and ellipses for the north.
- **Other periods**, such as 18 hours or 48, and orbits that do not repeat. Six kinds were searched but are only in
  `fewest.csv`: ellipses of 6 hours, ellipses of 16 and 8 hours whose apogee is held, circles of 8, 4 and 3.
- **Two satellites in view at once**, failures and spares.
- **The outline of a region.** Every region is a box of latitudes and longitudes.
- **Launch, fuel, radiation and capacity.** Only distance, delay and loss are calculated.

## The tables

`data/regional_ellipses/README.md` describes them. To make all of them from nothing takes seven to eight hours on two
processors of a busy machine, **and needs an empty output folder**. Answers that are in the folder already are not calculated
again: a run that was stopped goes on where it was, and the command on the stored folder leaves `fewest`, `widths`, `walker`,
`gentlest` and `irregular` as they are. A table that is continued names the commits of its earlier rows too. The figures are
drawn from the stored folder.

```bash
uv run walkersim synthesize ellipses --output runs/ellipses            # everything, if the folder is empty or new
uv run walkersim synthesize ellipses --table fewest --region Denmark --output runs/denmark     # one region
for name in ellipses-against-walker ellipses-by-width ellipse-24h ellipse-16h ellipse-12h held-ellipse-24h circle-24h circle-12h; do
    uv run walkersim figure $name --output data/regional_ellipses/figures
done
```
