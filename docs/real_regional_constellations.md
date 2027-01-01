# The real constellations that are regional, or held in step

`docs/real_constellations.md` measured the big low constellations, which serve whole bands of latitudes. This page is the
other half: which real systems are made for one region, and which keep satellites in step with the Earth, the Sun or each
other. They were found by a rule in the catalogue of all payloads and not taken from a list (issue 74, decision D68 in
`PLAN.md`).

Two sets of data: **the year**, 28 April 2024 to 31 March 2025, with an orbit nearly every day for 12 732 payloads; and
**today**, 1 January 2027, with one orbit for each of 17 019 active satellites. Numbers are from the tables in
`data/real_regional/`, named in brackets. What a system is *for* is not in the data: such statements have a source, or are marked
*not sourced*.

## The short answer

1. **Two satellites do in the Arctic what takes 36 from 1000 km.** Norway's two ASBM satellites, on ellipses of 16 hours, always keep
   one at 20 degrees or higher from 65° N to the pole. The smallest Walker constellation from 1000 km for that has 36. The price is
   distance: 43 000 km, so 143 ms one way and 33 dB more loss than over 1000 km.
2. **Of 8401 low satellites that were flown, 88 held their ground track, and none of them belongs to a large constellation.** Nearly all
   watch the Earth. They hold it tightly: half of them within 8 km at the equator, for months. So a repeating track in a low
   orbit is a daily routine, but for taking the same picture again, not for serving a region.
3. **Three navigation systems keep their tracks without a push that can be seen.** GLONASS, Galileo and BeiDou's medium satellites stayed within
   0.4, 0.2 and 2.5 degrees for eleven months (the middle satellite of each), and made no step that only an engine makes. GPS, which
   goes around exactly twice a day, was pushed: 24 of 37 satellites moved by more than a kilometre in height at once. All 21 working GLONASS
   satellites of that year fly **the same track**; 92 dead ones still repeat theirs, but spread over all longitudes.

**For the picture that real constellations are zonal Walker shells:** the big low constellations do look
like that (`docs/real_constellations.md`), and no two groups of low satellites of different inclination turn their planes alike today. **Against it:** every system that
keeps a satellite over one *region* has left the low orbits. What serves some longitudes and leaves out others goes around once in 24 hours. What serves the
far north uses ellipses at about 63 degrees: a cap with all longitudes near the pole, and a service that depends on the longitude further south.

## All systems

*Regional* says whether the longitudes differ: at the latitudes that a system serves, the mean number of satellites in view at the longitude
that sees fewest, divided by that at the one that sees most. 1 is a band; **below 0.5 it is called regional** here, and at 0 some longitudes
never see a satellite. By that number four systems in the table are regional only in part: three on 12-hour ellipses (0.3 to 0.4), and BeiDou as a whole (0.49). *Served* is where the satellite that counts never stands below 20 degrees during a whole repeat, on a grid of 5 degrees; it is
the highest one, or for navigation the fourth highest. The regions are inferred from the orbits. (`service.csv`, `held_systems.csv`)

| System | Satellites today | Orbit | Track repeats | Held in the year, within | Fewest / most | Served at 20° or higher | In step with |
|---|---|---|---|---|---|---|---|
| Michibiki (Japan) | 6: 3 inclined, 3 near the equator | 24 h, e 0.075, 38 to 40° | 1 turn in 1 day | 3.9 to 5.6°, pushed | 0 | **East Asia, Oceania**: 65° S to 75° N, 30° E to 115° W | Earth; its own equatorial satellites |
| NavIC (India) | 4: 3 inclined, 1 near the equator | 24 h, round, 29 to 30° | 1 in 1 | 0.3 to 0.5°, pushed | 0 | **India, Indian Ocean**: 25° S to 25° N, 70 to 110° E, four at once | Earth |
| BeiDou, 24-hour part (China) | 9: 5 inclined, 4 near the equator | 24 h, 54 to 61° | 1 in 1 | 3.7 to 6.7°, pushed | 0 | **East Asia, Australia**: 55° S to 55° N, 65 to 170° E, four at once | Earth; all of BeiDou returns after 7 days |
| Ludi Tance-4 (China) | 1 | 24 h, 15.6° | 1 in 1 | 0.4° | | over 90° E | Earth |
| SDO (USA) | 1 | 24 h, 33 to 35° | 1 in 1 | 0.7° | | over 102° W | Earth, for one ground station |
| Shiyan-9 (China) | 1 | 24 h, 16 to 18° | 1 in 1 | 0.8° | | over 146° E | Earth |
| Geostationary | 484 in the year | 24 h, equator | 1 in 1 | half within 0.09° | | one side of the Earth each | Earth |
| ASBM (Norway) | 2 | 16 h, 7500 × 44 100 km, 63° | 3 in 2 | too new to say | 0.55 | cap from 65° N | each other: one track, 8 h apart |
| Arktika-M (Russia) | 2 | 12 h, 63.3° | 2 in 1 | 1.2 to 1.6°, pushed | 0.32 | cap from 70° N; in parts from 45° | each other |
| Meridian (Russia) | 5 | 12 h, 63 to 65.5° | 2 in 1 | 2.1 to 3.7°, no large step | 0.40 | cap from 40° N | Earth |
| EKS (Russia) | 4 still near their track, 2 not | 12 h, 63° | 2 in 1 | 2.8 to 9.0° | 0.51 | cap from 45° N | no longer |
| Shiyan-10 and TJS (China) | 4 | 12 h, 63 to 64° | 2 in 1 | 1.9 and 2.0° (the two of the year) | 0.40 | cap from 40° N | each other: two tracks, 10° apart |
| GPS (USA) | 33 | 20 200 km, 55° | 2 in 1 | 0.6 to 7.1°, pushed | 0.94 | everywhere, four at once | Earth; each has its own track |
| GLONASS (Russia) | 24 | 19 100 km, 65° | 17 in 8 | 0.02 to 2.2°, not pushed | 0.96 | 69 % of the Earth, four at once; 10° everywhere | Earth and each other: **one track** |
| Galileo (EU) | 29 | 23 200 km, 55 to 57° | 17 in 10 | 0.05 to 0.5°, not pushed | 0.99 | everywhere, four at once | Earth |
| Galileo 5 and 6 | 2 | 17 200 × 26 000 km, 49° | 37 in 20 | 0.8 and 1.3°, not pushed | | not calculated | the other Galileos, every 20 days |
| BeiDou, medium (China) | 28 | 21 500 km, 54 to 57° | 13 in 7 | 1.9 to 3.5°, not pushed | 0.98 | everywhere, four at once | Earth; the 24-hour part |
| Zhihui Tianwang-1 (China) | 2 | 20 200 km, 53° | 2 in 1 | 0.4 and 1.0° | | not calculated | each other |
| O3b (SES) | 30 | 8070 km, equator | passes each place 4 times a day | | 1.00 | band 40° S to 40° N | each other: one rate |
| XMM-Newton (ESA) | 1 | 48 h ellipse, 63 to 68° | 1 in 2 | 4.7° | | astronomy *(not sourced)* | Earth |
| TeLEOS-2 (Singapore) | 1 | 584 km, 10° | 44 in 3 | 0.07° | | passes over 10° S to 10° N | Earth |
| 87 other low satellites of the year | | 460 to 1505 km | 1 to 29 days | mostly 0.003 to 0.4° | | bands (section 5) | Earth, and mostly the Sun |

Real systems beside the fewest satellites of a Walker constellation from 1000 km (`beside_walker.csv`; the counts are
proven by this program's search):

| Served all the time | Real | Walker, 1000 km |
|---|---|---|
| 65° N to the pole, 20° | ASBM: 2 | 36 |
| 40° N to the pole, 20° | Meridian: 5 | 82 |
| equator to 40°, 20° | O3b: 30 | 75 |
| 30 to 45° N, 125 to 150° E, 50° | Michibiki: 6 | 561 are enough all around the Earth; whether fewer are was not decided in 6 minutes |

This compares numbers of satellites and nothing else. Real systems were not designed to be the smallest, and a satellite that reaches from 40 000 km
is another machine than one at 1000 km. The distance costs 31 to 33 dB and about 125 to 143 ms one way, for O3b 19 dB and 29 ms; over 1000 km it is 3 ms.

## 1. What counts

The kinds of "in step" and the way to measure each were set first. **Their limits were not**: 10 degrees, a quarter of a pass, 0.003 degrees a day,
2 minutes, the steps of an engine and the 0.5 for "regional" were chosen after a first look at the data, where they separate groups that lie far apart. What was left alone is the
control.

- **Turns per day** count while the Earth turns once under the orbital plane. "N turns in D days" means that the track closes.
- **Held track.** One angle says where the track lies: `turned D / N - earth turned` (`track_hold.py`). It stands still if the cycle is kept. A
  track counts as held if over at least 150 days it stayed within 10 degrees, and within a quarter of the distance to the next pass, and
  a satellite with any odd number of turns would do so by chance in fewer than 1 % of cases. Cycles of up to 30 days were tried; longer ones
  cannot be told from chance.
- **Flown or left alone.** Rocket bodies and debris go out by the kind that the catalogue gives (28 800 of 71 849 objects are payloads). Of
  the payloads, one is *flown* if the catalogue says it works, or if it made a step in height within ten days that is larger than what 95 % of
  the dead make on that kind of orbit (5 km at 24 hours, 1 km between, 100 m in low orbits; in low orbits and on ellipses only upwards, because air drag makes steps down), or if it stands still over the equator where nothing but
  an engine holds it. The others are *left alone*, and are used as the control.
- **Planes that turn alike**: to 0.003 degrees a day, about a degree a year.
- **With the Sun**: the plane turns as the Sun seems to, within 0.02 degrees a day. Its local time is *kept* if it moved by less than 2 minutes
  between the first and the last ten orbits of the year.
- **On one track**: two tracks closer than a twentieth of the distance to the next pass.

What was left after that (`held_counts.csv`):

| Kind of orbit | Payloads | Flown | of these held | Left alone | of these held |
|---|---|---|---|---|---|
| over the equator, 24 h | 1269 | 554 | 484 | 715 | 28 |
| inclined, 24 h | 43 | 22 | 22 | 21 | 3 |
| long ellipse | 285 | 94 | 15 | 191 | 6 |
| medium height, round | 349 | 157 | 116 | 192 | 101 |
| low, Sun-synchronous | 1353 | 1002 | 76 | 351 | 1 |
| low, other | 9433 | 7399 | 12 | 2034 | 24 |

**How good is the rule?** In low orbits nothing holds a dead satellite, and 25 of 2385 passed: 1.0 %. All are at 840 km or higher, where
there is hardly any air, and near a cycle by chance. Among the flown, Cosmos 2390 at 1485 km is probably such a case. Below 840 km
no satellite passed that is left alone.

## 2. Regional in longitude: 24 hours

![Tracks of Michibiki, NavIC and the 24-hour part of BeiDou, and the lowest elevation that they keep](../data/real_regional/figures/real_24_hours.png)

Of everything that was calculated, only satellites of 24 hours leave part of a latitude without any satellite (fewest / most = 0). That is no surprise:
a satellite that goes around N times in D days passes N longitudes alike, and only for one turn in one day is that a single one.

- **Michibiki.** Three satellites on slightly flat orbits (e 0.075, perigee in the south) linger over Japan, and three stand near the equator. Over
  Japan the highest satellite never stood below 52 degrees on the grid (63.7 at 35° N, 140° E; `service_map.csv`). Japan's Cabinet Office describes the
  figure of eight and [eight hours a day above 70 degrees near Tokyo](https://qzss.go.jp/en/technical/technology/orbit.html) for one satellite. The seventh satellite was
  launched in [August 2026](https://global.jaxa.jp/press/2026/08/20260811-1_e.html); the fifth was lost [in a failed launch](https://theregister.com/science/2026/08/11/japan-kind-of-completes-its-sovereign-satnav-constellation/5285838) in December 2025.
- **NavIC** has crossings at 55.0 and 111.8° E in the data, where [ISRO puts them](https://www.isro.gov.in/SatelliteNavigationServices.html). Its service area is India and 1500 km
  around it. **Of its satellites only four are fully operational in the catalogue today**, the least that gives a position. All four at once are above
  10 degrees over most of India, but not in the north: 24 degrees at Bangalore's latitude (15° N), 12 at 30° N, 8 at 35° N.
- **BeiDou** mixes three kinds of orbit, 24 hours over the equator, 24 hours inclined and medium. They fit: the medium ones repeat after 7 days, the others
  after 1, so the whole system returns to its picture over the Earth every 7 days. With it, half of the world sees twice as many
  satellites as the other (fewest / most 0.49): **a global system with a regional half.**
- **Single satellites.** Ludi Tance-4 is a radar that [draws a figure of eight over 89.5° E](https://space.oscar.wmo.int/satellites/view/ludi_tance_4_01a) up to 16 degrees of latitude; 89.6° measured. SDO's orbit was
  tilted towards [the latitude of its ground station in New Mexico](https://ntrs.nasa.gov/api/citations/20070034886/downloads/20070034886.pdf), for contact without a break: **a regional orbit for one dish.** What Shiyan-9 is for: not sourced.
- **How they are held.** The inclined ones let their track swing over 4 to 7 degrees and then push it back, by 11 to 17 km of height in one step. NavIC's smaller steps of
  3 to 5.5 km keep half a degree. Half of the geostationary ones stay within 0.09 degrees.
- **The radio satellites for North America are gone.** The three Sirius satellites on 24-hour ellipses are listed as not operational; they were [moved away in
  2016](https://en.wikipedia.org/wiki/List_of_SiriusXM_satellites). Of Tundra orbits in the strict sense (24 hours at 63 degrees) the catalogue shows none that works.

## 3. Long ellipses: a cap around the pole

![Five systems on long ellipses, seen from above the North Pole, with the lowest elevation that they keep](../data/real_regional/figures/real_ellipses.png)

**All 20 working ellipses of 12 or 16 hours stand between 62.7 and 65.5 degrees** (`ellipses_today.csv`), around the 63.4 at which an ellipse does
not turn within its plane. Their perigee moves by 6 degrees a year at most. Ellipses elsewhere turn: AO-10, at 26 degrees, by 96.

- **ASBM.** At 16 hours, each satellite has its highest point over three places, 120 degrees apart, and so the cap is nearly round: everywhere
  from 65° N at 20 degrees, from 55° N at 10. [Space Norway says](https://spacenorway.no/en/heosat/) "full coverage throughout the Arctic north of 65° N" with two satellites 8 hours
  apart: confirmed. In both today's orbits the cycle is kept to 1 part in 100 000, and both are on one track. They are missing in the year, so how well it is held is not known.
- **Arktika-M.** Two at 12 hours have two highest points, 180 degrees apart. Their cap is a lens: down to 45° N over Canada and Russia, but only to 70° N across it. They are
  for [weather pictures of the Arctic](https://wmo.int/node/25282), for which two satellites were planned.
- **Meridian** carries [communications for the far north](https://space.skyrocket.de/doc_sdat/meridian.htm). In the year none of the working four made a large step, and still they stayed
  within 3.7 degrees. A Molniya satellite of 1991 that nobody flies stayed within 4.1.
- **EKS.** An early-warning system, [by outside analysts](https://russianforces.org/blog/2026/01/russian_early-warning_satellit.shtml), who also report that most of it has failed. The orbits agree: Cosmos 2510 and 2518 had left their
  tracks in the year, and today the other four drift. Cosmos 2541 has its highest point 9 degrees from where it was.
- **Shiyan-10 and TJS.** In the year two satellites, with highest points at 177 and 186° E. Today there are four, in pairs: 176 and 176, 183 and 185. So new
  satellites were put on the tracks of the old ones. Their purpose is [not published](https://wikipedia.com/wiki/Shiyan_(satellite)).
- **Regional or not?** Both: near the pole (70° N) all longitudes are served alike to 3 %. At 40° N the best longitude has 1.5 to 1.6 times as many satellites of a 12-hour system
  in view as the worst, and 1.1 times as many of ASBM (`service_map.csv`). Further south the difference grows, which gives the numbers in the table.

## 4. Medium orbits: navigation in step with the Earth

![GLONASS with the one track of its satellites, and O3b over the equator, with the lowest elevation that they keep](../data/real_regional/figures/real_bands.png)

![Where the tracks of navigation satellites lie between two passes](../data/real_regional/figures/real_track_places.png)

- **All four repeat, each in its own cycle**: 2 turns in 1 day, 17 in 8, 17 in 10, 13 in 7. That is known: [GLONASS](https://www.gpsworld.com/innovation-glonass-past-present-and-future), [Galileo](https://www.esa.int/Applications/Satellite_navigation/Sixth_Galileo_satellite_reaches_corrected_orbit), [BeiDou](https://en.wikipedia.org/wiki/List_of_BeiDou_satellites).
- **Only GPS has to work for it.** An orbit of exactly two turns a day meets the same bumps of the Earth's gravity at every pass, and they add up. The literature finds [a strong resonance for GPS and no large drift
  for Galileo and GLONASS](https://link.springer.com/10.1007/s10291-024-01708-5). The data shows what follows: steps of 1.3 to 8 km in 24 of 37 satellites, and no working satellite of the other three made one of a kilometre. GPS is
  kept [within about 222 km at the equator](https://www.kristinelarson.net/wp-content/uploads/2015/10/ig0806_gnss-solutions.pdf), 2 degrees to either side; a band of 2.6 degrees was measured for the middle satellite.
- **GLONASS: one track for all.** The 21 satellites that worked in the year and still do crossed the equator within 5.6 degrees of each other, of the 21.2 between two passes. The 92 dead ones lie everywhere. So the 24 satellites,
  in three planes, follow each other over the same places. It is the largest constellation with one common track in the data.
- **Galileo 5 and 6** were launched into a wrong orbit. ESA could not bring them to the right one, and chose [one that repeats every 20 days](https://www.esa.int/Applications/Satellite_navigation/Sixth_Galileo_satellite_reaches_corrected_orbit), twice the cycle of the
  others. Measured: 37 turns in 20 days, held within 1.3 degrees. **This is the clearest case of orbits of different height, inclination and shape put in step on purpose.**
- **O3b** is regional in latitude only: everything within 40 degrees of the equator, every longitude alike. 20 satellites and 10 newer ones share one rate to 1 part in 100 000. [SES says](https://www.ses.com/networks/o3b-meo) 50 degrees to either side, which here
  is the limit at 10 degrees of elevation.
- **Unexpected: Yaogan-45 and 46**, at 7500 km and 20 degrees, launched in autumn 2025. Both make 5.2916 turns a day to five digits, which is no short cycle. An inclination of 20 degrees limits them to the low latitudes. China calls the series
  remote sensing; [the purpose of these two is not known](https://www.china-in-space.com/p/third-beyond-low-earth-orbit-yaogan).
- **Zhihui Tianwang-1**, two satellites at GPS height on tracks 1.6 degrees apart, are the first of [a planned communications system](https://spacenews.com/?p=421848) of eight.

## 5. Low orbits: the same picture again

In the first figure, CSK is COSMO-SkyMed, S is Sentinel, TH is Tianhui and C is Cosmos.

![Low satellites that follow each other on one track, by the days between them](../data/real_regional/figures/real_followers.png)

![The tracks of TeLEOS-2 around the equator and of CSG-1 over Italy](../data/real_regional/figures/real_low_tracks.png)

- **Tightest**: Sentinel-1A, TerraSAR-X, the three RCM and a few Chinese satellites kept their track within 0.003 to 0.006 degrees, which is 300 to 700 m, for eleven months of a strong Sun.
- **Trains.** In the year, 17 tracks carried two satellites or more (`same_track.csv`). The largest, of two nations: **five Italian satellites (COSMO-SkyMed and its successor CSG) and two Argentine SAOCOM** pass the same
  lines within 1.5 km, on whole days of a cycle of 16. They [work together for emergencies](https://directory.eoportal.org/satellite-missions/saocom). A third CSG has joined since, and the first COSMO-SkyMed is no longer there. Others: TerraSAR-X, TanDEM-X and the
  Spanish [PAZ](https://www.dlr.de/en/rb/research-operation/missions/earth-observation-science/paz); Landsat 8 and 9, [8 days apart](https://www.usgs.gov/faqs/what-landsat-satellite-constellation); the three Canadian RCM, 4 days apart.
- **Same plane, other track.** Sentinel-5P flies [a few minutes behind Suomi NPP](https://sentinel.esa.int/web/sentinel/missions/sentinel-5p/orbit) in the same cycle, but its track lies a quarter of a pass beside, because the Earth turns in those minutes.
- **Not with the Sun.** 12 held a track on other orbits. Sentinel-6, Haiyang-2C and 2D and SWOT measure the height of the sea *(not sourced here)*. Cosmos 2554, 2565 and 2570 fly one track of 83 turns in 6 days at
  904 km; they are [thought to be for signals intelligence](https://thespacereview.com/article/4154/1).
- **The only one of the 88 that stays near the equator is TeLEOS-2** of [Singapore, near the equator](https://www.stengg.com/en/newsroom/news-releases/st-engineering-launches-its-first-sar-satellite/). Its tilt of 10 degrees keeps it over a narrow band, where it passes at every turn, and its track repeats every 3 days. Even so it serves
  every longitude of that band alike.

## 6. In step with the Sun, and with each other

![Height and inclination of Sun-synchronous satellites, with the curve from J2, and their local times](../data/real_regional/figures/real_sun.png)

- **With the Sun** is by far the most common way to match height and inclination: 1002 of the 8401 flown low satellites. The curve is J2 alone. Those that also hold their track keep their local time best: half of them moved by less
  than 0.2 minutes in the year, against 4.4 for the others (`sun_synchronous.csv`). The favourite times of the northward crossing are 21 to 23 h, 2 h, 6 and 18 h, and 10 h.
- **With each other.** Of all groups of 8 satellites or more with one name today (Starlink: 1 % of it), no pair of different inclination turns alike (`planes_in_step.csv`). The nearest are two groups of the American SDA at 941 and 950 km, 0.18 degrees apart: their planes drift by
  0.016 degrees a day, 6 a year. **The matched pair of Starlink shells of 2024 is gone**, and nothing has replaced it: the three inclined shells of today turn against each other by 1 to 3 degrees a day.
- **So what is in step across different orbits?** Four cases, all through the Earth and none through J2: BeiDou's three kinds of orbit (7 days), Galileo 5 and 6 with the others (20 days), Michibiki's and NavIC's inclined satellites with their equatorial ones (1 day). No low constellation does it.

## What this means for a design

- **For one region, real systems go high.** At 1000 km a satellite is in view for minutes, wherever its track runs. `docs/regional_designs.md` finds the same from the other side: low regional designs save little. None was found in the data.
- **Ellipses are the real competitor in the far north**: 2 to 5 satellites against 36 to 82. A fair comparison needs the link: 31 to 33 dB, and the antenna that makes up for it.
- **Holding a track is not the obstacle.** 88 low satellites do it, and some within 700 m.
- **If a track is to repeat, stay away from one and two turns a day**, or plan to push. Seventeen turns in 8 or 10 days keep themselves.

## Limits

- **What the catalogue leaves out.** 746 payloads in Earth orbit have no published elements, 710 of them American (counted in `satcat.csv` of that day; not in a table here). Military satellites on ellipses would be among them *(not sourced)*, so "all" here means all that are published.
- **The year ends in March 2025.** Satellites launched later have one orbit here, and nothing is said about whether they hold it.
- **Whether a satellite works** is CelesTrak's word of today, not of the year. A satellite that failed in between counts as flown if its orbit shows a step or its track is held against drift, and else as left alone.
- **"Not pushed"** means no step above 1 km in height within ten days. Smaller pushes cannot be told from the Moon's pull.
- **Positions.** SGP4 with the Sun and the Moon, as the public `sgp4` package gives them to 5 cm (`tests/orbit_history/test_service.py`). Against the element set of the next day, the middle error is 0.2 to 1.2 km, and 9 km for XMM-Newton (`position_checks.csv`). After a week it is up to 9 km (81 for
  XMM-Newton, 27 for Landsat 8), which changes no elevation here by a tenth of a degree. Engines are not foreseen: they shift a track by up to some degrees within weeks. The sets of Beidou-2 IGSO-7, IRNSS-1A and 1B were 15 to 29 days old.
- **The lowest elevation** is that of a grid of 5 degrees and of steps of 5 minutes (10 for cycles of a week or more). Between them it can be lower, by a degree or so. It is a calculation, not a proof, unlike the Walker counts beside it.
- **The chance of 1 %** holds for one satellite. Among some thousand, some will pass by chance; the control says how many.

## Making it again

```
python3 tools/fetch_orbit_history.py catalogue runs/orbit_history
python3 tools/fetch_orbit_history.py series runs/orbit_history
walkersim real-constellations runs/orbit_history --only regional --output data/real_regional      # 2 to 4 minutes
for name in 24-hours ellipses bands track-places followers low-tracks sun; do
    walkersim figure real-$name --output data/real_regional/figures
done
```

The tables change with the day on which the catalogue is read. Web pages were read on 1 January 2027, through a search engine's summaries; they were not checked line by line.
