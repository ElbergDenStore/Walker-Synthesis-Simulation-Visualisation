# What is possible for a region when the orbit may be an ellipse or geosynchronous

The website and the paper use low circular orbits, and `docs/regional_designs.md` found that a region gains little there over
its whole band of latitudes. Real regional systems do something else: a few satellites far away, on orbits that linger over
the region. This page reports how few are enough, and what one gives up for it (issue 75, decision D68). It is a study to
look at; nothing of it is in the website or the paper.

## The answer

**Two satellites are enough for the whole Nordic region up to the Pole**, where the smallest Walker constellation at 1000 km
has 56 (minimum elevation 20°). At 40° it is still two, against 200. They fly on 24-hour ellipses, half a day apart, and
never stand lower than 52.5° at any place of the region. But they are up to 71 500 km away, which costs 31 dB and half a
second up and down. **These are different things, not a better Walker constellation:** three satellites at 40 000 km are not
three satellites at 1000 km.

The fewest satellites that always keep at least one above the minimum elevation for every place of the region:

| Region | GEO | 24 h circle | 24 h | 16 h | 12 h | 8 h | 24 h held | 12 h held | 12 h circle | 6 h circle | Walker 1200 km | 1000 km | 550 km | Region only, 1200 km |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **Elevation 20°** | | | | | | | | | | | | | | |
| Greenland | – | 3 | 2 | 2 | 2 | 3 | 2 | 2 | 4 | 5 | 33 | 45 | 118 | 33 |
| Nordic countries to the Pole | – | 3 | 2 | 2 | 3 | 3 | 2 | 2 | 4 | 5 | 44 | 56 | 140 | 41 |
| The paper's region | – | 3 | 2 | 2 | 3 | 3 | 2 | 2 | 4 | 5 | 42 | 56 | 140 | 37 |
| New Zealand | 1 | 1 | 2 | 3 | 3 | 3† | 1 | 2 | 5 | 8 | 43 | 55 | 133 | 43 |
| Denmark | 1 | 1 | 2 | 2 | 2 | 3 | 1 | 2 | 4 | 5 | 30 | 35 | 71 | 30 |
| One place at 55° north | 1 | 1 | 2 | 2 | 2 | 3 | 1 | 2 | 4 | 5 | 29 | 34 | 65 | 29 |
| One place at 35° north | 1 | 1 | 2 | 3 | 3 | 3† | 1 | 2 | 4 | 5 | 30 | 37 | 68 | 27 |
| One place on the equator | 1 | 1 | 2 | 4 | 3 | 4 | 1 | 3 | 3 | 4 | 11 | 12 | 18 |  |
| **Elevation 25°** | | | | | | | | | | | | | | |
| Greenland | – | 3 | 2 | 2 | 2† | 3 | 2 | 2 | 4 | 6 | 48 | 64 | 172 | 45 |
| Nordic countries to the Pole | – | 4 | 2 | 3 | 3 | 3 | 2 | 2 | 5 | 7 | 62 | 82 | 200 | 56 |
| The paper's region | – | 3 | 2 | 3 | 3 | 3 | 2 | 2 | 5 | 7 | 62 | 78 | 200 | 56 |
| New Zealand | 1 | 1 | 2 | 3† | 3 | 4 | 1 | 3* | 5 | 9 | 59 | 80 | 198 | 59 |
| Denmark | – | 3* | 2 | 2† | 2† | 3 | 2* | 2 | 5 | 6 | 38 | 46 | 91 | 35 |
| One place at 55° north | 1 | 1 | 2 | 2† | 2† | 3 | 1 | 2 | 5 | 6 | 35 | 44 | 85 | 32 |
| One place at 35° north | 1 | 1 | 2 | 3 | 3 | 4 | 1 | 3* | 5 | 6 | 38 | 45 | 89 | 38 |
| One place on the equator | 1 | 1 | 2† | 5 | 3 | 5 | 1 | 3 | 4 | 5 | 12 | 14 | 22 |  |
| **Elevation 40°** | | | | | | | | | | | | | | |
| Greenland | – | 4 | 2 | 3 | 3 | 4 | 2 | 2 | 7 | 10 | 131 | 172 | 307 to 468 |  |
| Nordic countries to the Pole | – | 5 | 2 | 4 | 3 | 5 | 2 | 2 | 9 | 13 | 154 | 200 | 374 to 546 |  |
| The paper's region | – | 5 | 2 | 4 | 3 | 5 | 2 | 2 | 9 | 13 | 154 | 200 | 359 to 546 |  |
| New Zealand | – | 3 | 2 | 4 | 3 | 4 | 2 | 3 | 7 | 14 | 143 | 198 | 339 to 779 |  |
| Denmark | – | 3 | 2 | 3† | 3 | 4 | 2 | 2 | 6 | 11 | 74 | 91 | 212 |  |
| One place at 55° north | – | 3 | 2 | 3 | 3 | 4 | 2 | 2 | 6 | 11 | 69 | 85 | 178 |  |
| One place at 35° north | 1 | 1 | 2 | 4 | 3 | 4 | 1 | 3 | 6 | 11 | 71 | 88 | 183 |  |
| One place on the equator | 1 | 1 | 3 | >6 | 4 | 5 | 1 | 3 | 5 | 6 | 19 | 22 | 35 |  |
| **Elevation 60°** | | | | | | | | | | | | | | |
| Greenland | – | 7 | 3 | >6 | 6 | >6 | 2 | 4* | 16 | >19 | 322 to 492 | 429 to 658 | 1137 or more |  |
| Nordic countries to the Pole | – | 8 | 4 | >6 | >6 | >6 | 3* | >6 | >16 | >22 | 392 to 559 | 524 to 752 | 1364 or more |  |
| The paper's region | – | 8 | 3 | >6 | >6 | >6 | 3* | >6 | >16 | >23 | 377 to 559 | 503 to 752 | 1321 or more |  |
| New Zealand | – | 4 | 4 | >6 | 5 | >6 | 2 | 3 | 12 | >17 | 351 to 798 | 473 to 1078 | 1272 or more |  |
| Denmark | – | 4 | 2 | 4 | 3 | 5 | 2 | 3 | 11 | >17 | 220 | 197 to 752 | 484 or more |  |
| One place at 55° north | – | 4 | 2 | 4 | 3 | 5 | 2 | 3 | 11 | >16 | 183 | 184 to 750 | 378 or more |  |
| One place at 35° north | – | 3 | 4 | >6 | 4† | 6 | 2 | 3 | 10 | >16 | 188 | 189 to 1078 | 389 or more |  |
| One place on the equator | 1 | 1 | 4† | >6 | >6 | >6 | 1 | 3 | 8 | 10 | 36 | 39 to 42 | 64 to 70 |  |

- **How to read it.** GEO is geostationary. "24 h", "16 h", "12 h" and "8 h" are ellipses at 63.43 or 116.57 degrees of
  inclination, where the apogee (the highest point) stays over its latitude. "Held" are ellipses at any inclination, where
  the satellites have to work against the turning of the apogee. Circles may have any inclination. "–" is impossible. ">6"
  means that up to 6 satellites none was found, and ">19" for circles that 19 are proven not to be enough or were searched.
  Walker is the smallest constellation for the whole band of latitudes; "307 to 468" are two proven limits where the search
  would take hours. The last column is the smallest Walker constellation built for the region alone on a track that repeats
  daily near 1200 km (`docs/regional_designs.md`).
- **Every design behind a number is proven to serve**, for all places and all moments, on orbits that are held. SGP4, which
  shares no code with the proof and has the Sun and the Moon, saw each of them within 0.3° of what is proven, on the first
  days.
- **A number without a mark is also proven to be the smallest** of its kind: among regular patterns (every Walker pattern
  T/P/F on the ellipse), with the perigee at 500 km or higher, and with any shape, orientation and place over the Earth.
- **Two satellites cannot be beaten.** Where the table has 2 without a star, a single satellite is proven not to be enough,
  and one satellite has no other arrangement.
- **\*** A smaller pattern was too close to call; the best orbit found for it falls short by 0.5 to 2.5° (column `undecided`
  of `fewest.csv`).
- **†** Satellites in irregular places do with fewer than any regular pattern. They are proven to serve, but not proven to be
  the fewest. They were looked for only on the ellipses in the columns 24 h to 8 h, and for up to 5 satellites. So other
  numbers above 2 may be beaten too.

![Satellites by region: a handful on orbits that linger, tens to hundreds for a Walker constellation](../data/regional_ellipses/figures/ellipses_against_walker.png)

## See it

![Two satellites on 24-hour ellipses over the Nordic region](../data/regional_ellipses/figures/ellipse_24h.png)

**24-hour ellipse.** The satellite is over the north for most of the day, because it is slow near its apogee. The thick line
is where one of the two is the highest satellite for some place of the region. Two in different planes follow each other on
the same ground track, 12 hours apart. *Flown by:* Sirius, until 2016 (see "Known systems").

![Two satellites on 16-hour ellipses](../data/regional_ellipses/figures/ellipse_16h.png)

**16-hour ellipse.** Three apogees, 120 degrees of longitude apart, in two days. That suits a region around the Pole, which
sees all three, and less a country farther south. *Flown by:* the two satellites of the Arctic Satellite Broadband Mission.

![Three satellites on 12-hour ellipses](../data/regional_ellipses/figures/ellipse_12h.png)

**12-hour ellipse.** Two apogees, half the Earth apart. Nearer than the others, and the one that drifts away first.

![Two satellites on 24-hour ellipses over New Zealand](../data/regional_ellipses/figures/held_ellipse_24h.png)

**24 hours, apogee held.** At 58.4 degrees of inclination two satellites keep above 61° over all of New Zealand. The apogee
would turn by 1.4 degrees a year from the flattening, and the Sun and the Moon add to it. Left alone for a year, this design
still serves.

![Three satellites on inclined geosynchronous circles](../data/regional_ellipses/figures/circle_24h.png)

**Inclined geosynchronous circle.** The figure of eight. Three satellites for 40°, at a constant distance. Japan's Michibiki
flies a slightly stretched one.

![Four satellites on 12-hour circles](../data/regional_ellipses/figures/circle_12h.png)

**Circle of 12 hours**, as navigation satellites fly. Four for the whole Nordic region at 20°. This is the cheapest of these
orbits to hold: nothing has to be corrected for a year.

Any other case of the table: `uv run walkersim figure ellipse-24h --region Denmark --min-elevation-deg 60`.

## What it costs

| Region, elevation | Orbit | Satellites | Heights (km) | Always above | Distance up to (km) | There and back (ms) | More loss than at 1000 km (dB) | Across the sky (°/min) | In use | Left alone, first gap after |
|---|---|---|---|---|---|---|---|---|---|---|
| Nordic, 20° | 24 h ellipse, highest | 2 | 886 to 70,677 | 52.55° | 71,538 | 477 | 30.6 | 0.34 | 86 % | none in a year |
| Nordic, 20° | 24 h ellipse, roundest | 2 | 23,520 to 48,051 | 20.45° | 49,144 | 328 | 27.3 | 0.28 | 58 % | 185 days |
| Nordic, 20° | 16 h ellipse, roundest | 2 | 1,294 to 50,315 | 20.18° | 54,011 | 360 | 28.1 | 1.35 | 76 % | none in a year |
| Nordic, 20° | 12 h ellipse | 3 | 499 to 39,853 | 46.44° | 41,178 | 275 | 25.8 | 0.30 | 52 % | none in a year |
| Nordic, 20° | 24 h circle | 3 | 35,786 | 21.95° | 39,372 | 263 | 25.4 | 0.39 | 45 % | 290 days |
| Nordic, 20° | 12 h circle | 4 | 20,183 | 22.38° | 23,482 | 157 | 20.9 | 0.69 | 38 % | none in a year |
| Nordic, 20° | 6 h circle | 5 | 10,353 | 20.34° | 13,422 | 90 | 16.0 | 1.64 | 32 % | none in a year |
| Denmark, 20° | Geostationary | 1 | 35,787 | 24.22° | 39,136 | 261 | 25.3 | 0.00 | 100 % | 190 days |
| Denmark, 40° | 24 h ellipse, roundest | 2 | 29,558 to 42,013 | 40.13° | 42,128 | 281 | 29.4 | 0.28 | 50 % | 45 days |
| Denmark, 40° | 24 h circle | 3 | 35,785 | 51.77° | 36,957 | 247 | 28.3 | 0.32 | 35 % | 335 days |
| Denmark, 60° | 24 h ellipse, highest | 2 | 10,875 to 60,695 | 64.71° | 60,796 | 406 | 34.6 | 0.15 | 52 % | none in a year |
| New Zealand, 40° | 24 h held, 58.4° | 2 | 17,528 to 54,042 | 61.25° | 54,692 | 365 | 31.7 | 0.22 | 57 % | none in a year |
| New Zealand, 40° | 24 h circle | 3 | 35,786 | 55.69° | 36,739 | 245 | 28.2 | 0.29 | 42 % | none in a year |
| New Zealand, 40° | 12 h circle | 7 | 20,182 | 43.63° | 21,753 | 145 | 23.7 | 0.49 | 17 % | none in a year |

- **Delay** is for the way to the satellite and back to the ground. Going through a satellite at 1000 km at 20° elevation
  takes 14 ms.
- **Loss** is free-space loss at the longest distance, against a satellite at 1000 km that stands at the minimum elevation.
  30 dB are a factor of 1000 in power, or an antenna with 32 times the diameter on one of the two sides. One can also read it
  as area: the same satellite antenna lights up an area a thousand times as large.
- **Across the sky.** At most 0.4 degrees a minute on the 24-hour orbits. A satellite passing overhead at 1000 km moves 25
  degrees a minute. The antenna on the ground hardly has to turn, and a hand-over happens two to six times a day, not every
  few minutes.
- **In use** is the part of its time in which a satellite stands highest over some place of the region. Of the smallest
  Walker constellations near 850 km for 20°, a satellite serves the Nordic region for 12 % of its time (71 satellites) and
  Denmark for 3 % (44); the rest it serves others, or nobody. This is the real reason for the small numbers.
- **One satellite is half of the system.** If one of two fails, the region is without service for about half of the day. If
  one of 56 fails, there is a small gap that moves.
- **The gentle ellipse.** The table's designs are those that keep the satellites *highest*. If 20° are enough, the Nordic
  region can have two satellites on a much rounder 24-hour ellipse: 23 500 to 48 100 km in place of 890 to 70 700 km
  (`gentlest.csv`). It is nearer, and it stays out of the worst of what follows.
- **Radiation.** The long ellipses pass the radiation belts twice in every turn. Trichtchenko, Nikitina, Trishchenko and
  Garand (Advances in Space Research 54, 2014, 2398) calculated the dose for such orbits with turns of 6 to 24 hours, and
  call those of 14 hours and longer good candidates; I have only read the abstract. Nothing about radiation was calculated
  here.

## Where a handful is enough, and where not

- **High latitudes: clearly.** Above about 60 degrees a geostationary satellite stands too low, and the Walker constellation
  has to cover a whole polar cap. Two satellites on a 24-hour ellipse serve Greenland, the Nordic region and the paper's
  region at 20, 25 and 40°.
- **Middle latitudes: one geostationary satellite is often enough.** It stands at 24.2° or higher over all of Denmark and at
  29.6° over New Zealand. Ellipses gain something only if the satellite has to stand higher: two keep 64.7° over Denmark,
  where one satellite can never do it.
- **High minimum elevations are where these orbits are strongest.** From 20 to 60° the number for Denmark goes from 1 to 2,
  and that of the Walker constellation at 1200 km from 30 to 220.
- **The equator: no.** An ellipse lingers in the north or in the south. For a place on the equator one geostationary
  satellite stands in the zenith for ever, and even the Walker constellation is small (one ring of 12 at 1000 km).
- **Wide regions cost more, but slowly** (next section). Two satellites on 24-hour ellipses still serve half the Earth's
  longitudes between 55 and 70° north.
- **Much traffic: not.** Nothing here counts capacity. A few satellites far away give each user very little.

## What the width of a region costs

Satellites for 20° / 40° of minimum elevation, for boxes of 15 degrees of latitude:

| Latitudes | Width | GEO | 24 h circle | 24 h ellipse | 16 h | 12 h |
|---|---|---|---|---|---|---|
| 35 to 50° north | 0° | 1 / – | 1 / 3 | 2 / 2 | 3 / 4 | 3 / 3 |
| 35 to 50° north | 30° | 1 / – | 1 / 3 | 2 / 2 | 3 / 4 | 3 / 3 |
| 35 to 50° north | 60° | 1 / – | 1 / 3 | 2 / 2 | 3 / 4 | 3 / 3 |
| 35 to 50° north | 90° | 2 / – | 3 / 4 | 2 / 2 | 3 / 5 | 3 / 3 |
| 35 to 50° north | 120° | 2 / – | 3 / 6 | 2 / 3 | 3 / 5 | 3 / 5 |
| 35 to 50° north | 180° | 3 / – | 5 / 8 | 2 / 3 | 3 / 5 | 4* / 5 |
| 55 to 70° north | 0° | – / – | 3 / 3 | 2 / 2 | 2 / 3 | 2 / 3 |
| 55 to 70° north | 30° | – / – | 3 / 4 | 2 / 2 | 2 / 4 | 2 / 3 |
| 55 to 70° north | 60° | – / – | 3 / 4 | 2 / 2 | 2 / 4 | 3 / 3 |
| 55 to 70° north | 90° | – / – | 3 / 4 | 2 / 2 | 2 / 4 | 3 / 3 |
| 55 to 70° north | 120° | – / – | 3 / 5 | 2 / 2 | 2 / 4 | 3 / 3 |
| 55 to 70° north | 180° | – / – | 4 / 6 | 2 / 2 | 2 / 4 | 3 / 4 |

![Satellites against the width of a region](../data/regional_ellipses/figures/ellipses_by_width.png)

In low orbits the width stops to matter after 24 to 30 degrees, because neighbouring tracks are that far apart. From high up
it is the other way round: up to 60 degrees of longitude cost next to nothing, and the numbers grow beyond that. Near the
Pole the longitudes come together, and the width matters less. All longitudes at once were not searched.

## If nobody corrects the orbits

All designs were flown with SGP4 from 1 January 2027 for a year without any correction, and looked at every 5 days. Another
starting date gives other times, because the planes then stand differently against the Sun and the Moon.

| Orbit | Designs | Still serve after a month | No gap in a year | First gap after (days) | A satellite lost in a year |
|---|---|---|---|---|---|
| Geostationary | 12 | 12 | 0 | 175 to 305 | 0 |
| Circle of 24 hours | 31 | 31 | 8 | 115 to 360 | 0 |
| Circle of 12 hours | 28 | 28 | 28 | – | 0 |
| Ellipse of 24 hours | 31 | 31 | 23 | 215 to 310 | 5 |
| Ellipse of 16 hours | 23 | 23 | 21 | 265 to 345 | 2 |
| Ellipse of 12 hours | 29 | 29 | 7 | 40 to 235 | 0 |
| 24 hours, apogee not held | 32 | 32 | 15 | 170 to 320 | 2 |
| 12 hours, apogee not held | 30 | 24 | 0 | 20 to 250 | 0 |

Designs with less than 0.3° to spare are left out, because they fail from the first day on for want of room, not by drifting.

What has to be held, from this:

- **The track**, that is the time of one turn. On orbits of 12 and 24 hours the uneven gravity field of the Earth pulls a
  satellite always the same way (resonance). A geostationary satellite left alone drifts away and leaves its region after 6
  to 10 months; 12-hour ellipses have gaps after 1 to 8.
- **The perigee.** The Sun and the Moon raise and lower it. Of the designs with a perigee below 1000 km, 19 of 179 come down
  and hit the ground within a year in this calculation. So a perigee of 500 km is a limit of the search and not a good orbit.
  None of the rounder ellipses of `gentlest.csv` is lost, but they have gaps sooner, because they begin with nothing to
  spare.
- **The apogee**, at any inclination other than 63.43 or 116.57 degrees. The flattening turns it by 1 to 12 degrees a year on
  24-hour orbits, and by far more on shorter ones: with turns of 12 hours and less, many of the held designs fail within
  weeks.
- **The planes against each other.** Satellites in different planes feel the Moon differently. That is slow: 23 of the 31
  designs on 24-hour ellipses have no gap in a year.

## Known systems

Do real systems have as many satellites as the search finds for their regions? The table compares how high each system always
keeps a satellite over a region of our choice, and the fewest satellites with which the search reaches the same whole degree,
on an orbit of the same period.

| System | Region here | As it flies | Always above | The search needs | Its best |
|---|---|---|---|---|---|
| Arctic Satellite Broadband Mission | north of 65° N | 2 satellites, 16 h, 7500 to 44 100 km, 63.0° | 22.1° | **2** for 22° | 31.2° |
| Michibiki, the three satellites on a figure of eight | Tokyo | 3 satellites, 24 h, 32 600 to 38 900 km, 38.4° | 73.9° | **3** for 73° | 80.2° |
| Sirius (2000 to 2016) | the 48 states of the US | 3 satellites, 24 h, 24 500 to 47 100 km, 63.3° | 41.1° | **2** for 41° | 42.1° |

- **Two of the three are found again.** The Cabinet Office of Japan says that near Tokyo one of the three always stands at
  70° or more; here it is 73.9°.
- **Sirius is not.** Two satellites on a longer ellipse (16 000 to 55 500 km) reach 41° over the same box. Why three were
  built is not in the sources read here. With three, one can fail, and the apogee is 8000 km nearer.
- **The real ones fly rounder ellipses than the search's best.** The search asks only for elevation; the perigee of 7500 km
  of the Arctic satellites is far above that of its best design.
- *Sources.* The orbits of the first two: the catalogue of 1 January 2027 as measured for issue 74 (`data/real_regional/`,
  not yet on this branch when this was written; `walkersim synthesize ellipses --table known` reads it there). That the two
  Arctic satellites are 8 hours apart: [Store norske leksikon](https://snl.no/Arctic_Satellite_Broadband_Mission).
  Michibiki's three satellites and the 70°: [qzss.go.jp](https://qzss.go.jp/en/technical/technology/orbit.html). Sirius'
  orbit: [Spaceflight Now, August 2000](https://spaceflightnow.com/news/n0008/13sirius1/); three satellites a third of a turn
  apart, and the years: [Wikipedia, "Tundra orbit"](https://en.wikipedia.org/wiki/Tundra_orbit). These pages were read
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

**That fewer never serve: proven for regular patterns.** The open numbers of a pattern (eccentricity, inclination, argument
of perigee, longitude) are cut into boxes in the same way. A box is ruled out by one place and phase at which every satellite
stays too low for every orbit of the box (`synthesis/regional_ellipses/none_covers.py`). Of 414 answers with a design, 25
have a smaller pattern that stayed open.

**What was checked**

- 40 random constellations and regions against 20 000 samples each, with another formula for the elevation: none lower than
  proven. 100 random movements against the limit of a satellite's movement, 200 boxes of orbits against the limit of the
  second proof.
- Circles against the two existing proofs: the lowest elevation agrees with `region_check.py` on 12 constellations, and the
  smallest numbers for Greenland on 12 and 6 hours with the search of `docs/regional_designs.md`.
- An optimiser tried to beat the second proof: for 70 random numbers of the table, 332 searches with one satellite fewer. The
  nearest miss was 0.6°.
- SGP4 in this package against the public Python package `sgp4`, for four orbits of 12 to 24 hours over a year: equal to 0.1
  mm. (`walkersim simulate` takes no ellipses, and the package's Kepler propagator flies circles only. Nothing of them was
  changed: the class `Sgp4Cpu` takes ellipses as it is.)
- All 414 designs on the first days with SGP4, at 60 places and 1500 random moments: the lowest elevation seen is at most
  0.3° below the proven one.

**What has not been checked:** nobody but the author has read the two proofs. Results of this kind in this repository have
had a referee before they were relied on.

## What was not searched

- **Irregular places** other than as a trial: on the five kinds of ellipses at 63.43 and 116.57 degrees, up to 5 satellites,
  one shape for all. That trial found smaller numbers in 13 of 98 cases, so it is the first place to look for more.
- **Mixed systems**, for example geostationary satellites for the south of a region and ellipses for the north.
- **Other periods**, such as 18 hours or 48, and orbits that do not repeat.
- **Two satellites in view at once**, failures and spares.
- **The outline of a region.** Every region is a box of latitudes and longitudes.
- **Launch, fuel, radiation and capacity.** Only distance, delay and loss are calculated.

## The tables

`data/regional_ellipses/README.md` describes them. To make them again, about five hours on two processors of a busy machine;
a run that was stopped goes on where it was:

```bash
uv run walkersim synthesize ellipses                                   # everything
uv run walkersim synthesize ellipses --table fewest --region Denmark --output runs/ellipses     # one region
for name in ellipses-against-walker ellipses-by-width ellipse-24h ellipse-16h ellipse-12h held-ellipse-24h circle-24h circle-12h; do
    uv run walkersim figure $name --output data/regional_ellipses/figures
done
```
