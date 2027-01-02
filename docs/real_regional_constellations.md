# The real constellations that are regional, or held in step

`docs/real_constellations.md` measured the big low constellations, which serve whole bands of latitudes. This page is the
other half: which real systems serve one region, and which keep satellites in step with the Earth, the Sun or each
other. They were found by rules in the catalogue of all payloads and not taken from a list (issue 74, decision D68 in
`PLAN.md`). A cold read and an independent referee went through the first version; what they found wrong is corrected here.

Two sets of data: **the year**, 28 April 2024 to 31 March 2025, with an orbit nearly every day for 12 732 payloads; and
**today**, 1 January 2027, with one orbit for each of 17 019 active satellites. Numbers are from the tables in
`data/real_regional/`, named in brackets. What a system is *for* is not in the data: such statements have a source, or are
marked *not sourced*.

Some words: a satellite's **track** is the line on the ground below it. It **repeats** if it closes after some whole number of turns and
days, and it is **held** if it then stays where it is for months. A satellite is **flown** if somebody works it, and **left alone** if it is dead.

## The short answer

1. **Two satellites do in the Arctic what takes 36 in a Walker constellation at 1000 km.** Norway's two ASBM satellites, on ellipses of 16 hours,
   always keep one at 20 degrees or higher from 65° N to the pole. The price is distance. In the middle of all places and times the satellite is 42 900 km
   away instead of 1500: 143 ms one way instead of 5, and 29 dB more loss. Where each is farthest, it is 156 ms against 7, and 27 dB.
2. **OneWeb keeps planes of different height and inclination in step, on a large scale.** Its twelve planes fly at twelve heights, 44 km from the lowest to the
   highest, and the lower a plane, the steeper it stands. By J2 that is what makes them turn alike: to 0.0009 degrees a day today, a third of a degree in a year. Only the *planes* are in step.
   The satellites of neighbouring heights slip past each other by 3.7 degrees a day.
3. **Of 8401 low satellites flown in the year to March 2025, 57 held their ground track by our rule, and none of them belongs to a large constellation.**
   Most of them watch the Earth, and half kept their track within 3.3 km. So a repeating track in a low orbit is routine for taking the same picture again. We found none that serves a region with it.
4. **Navigation systems repeat their tracks with little effort, except GPS.** No working satellite of GLONASS, BeiDou (medium height) or Galileo that was on its track changed
   height by a kilometre at once; 11 of 76 made one small step, of 130 to 460 m. Of GPS, 23 of 36 made steps of 1.3 to 8.3 km.

**For the picture that real constellations are zonal Walker shells:** the big low constellations do look like that (`docs/real_constellations.md`), and so
do the 17 low shells of today with less than 50 degrees of inclination: each serves a band, and all longitudes of it alike. **Against it:** a real shell need not have one
height and one inclination, as OneWeb shows. And every system that we found keeping a satellite over one *region* has left the low orbits: to 24 hours for one range of longitudes, or to ellipses for the far north.

## All systems

*Held* is the range of the working satellites in the year; *pushed* means steps of more than a kilometre in height. *Always served* is where the satellite that counts never stands
below 20 degrees during a whole repeat: the highest one, or for navigation the fourth highest. The regions are inferred from the orbits. (`held_systems.csv`, `service.csv`, `service_by_latitude.csv`, `members_today.csv`)

| System | Satellites today | Orbit | Turns in days | Held in the year within | Always served at 20° | In step with |
|---|---|---|---|---|---|---|
| Michibiki (Japan) | 6: 3 inclined, 3 near the equator | 24 h, e 0.075, 38 to 40° | 1 in 1 | 3.9 to 5.6°, pushed | 50 % of the Earth: at the equator 30° E to 115° W, at 60° N 75° E to 165° W | Earth; its own equatorial satellites |
| NavIC (India) | 4: 3 inclined, 1 near the equator | 24 h, round, 29 to 30° | 1 in 1 | 0.3°, pushed | 3.6 %, four at once: at the equator 70 to 110° E, at 20° N 75 to 90° E | Earth |
| BeiDou, 24-hour part (China) | 9: 5 inclined, 4 near the equator | 24 h, 54 to 61° | 1 in 1 | 3.7 to 4.7°, pushed | 20 %, four at once: at the equator 65 to 170° E, at 40° N 90 to 155° E | Earth; all of BeiDou every 7 days |
| Single ones of 24 h | Ludi Tance-4, SDO, Shiyan-9, Shiyan-29, AMC-14 | 15, 35, 16, 29, 24° | 1 in 1 | 0.2 to 0.8° (Shiyan-29 is newer) | not calculated | Earth, but AMC-14 drifts today |
| Geostationary | 484 flown in the year | 24 h, near the equator | 1 in 1 | half within 0.09° | one side of the Earth each | Earth |
| ASBM (Norway) | 2 | 16 h, 7500 × 44 100 km, 63° | 3 in 2 | too new to say | 6 %: all around from 65° N | each other: one track, 8 h apart |
| Arktika-M (Russia) | 2 | 12 h, 63.3° | 2 in 1 | 1.2 to 1.6°, pushed | 7 %: all around from 70° N, in parts from 45° | each other |
| Meridian (Russia) | 5 | 12 h, 63 to 65.5° | 2 in 1 | 2.1 to 3.7° | 37 %: all around from 40° N | Earth |
| EKS (Russia) | 4 near their track, 2 not | 12 h, 63° | 2 in 1 | 2.8 to 9.0°, pushed | 35 %: all around from 45° N | no longer |
| Shiyan-10 and TJS (China) | 4 | 12 h, 63 to 64° | 2 in 1 | 1.9 and 2.0° (two of them), pushed | 38 %: all around from 40° N | each other: two tracks, 10° apart |
| GPS (USA) | 33 | 20 200 km, 55° | 2 in 1 | 0.6 to 7.1°, pushed | everywhere, four at once | Earth |
| GLONASS (Russia) | 24 | 19 100 km, 65° | 17 in 8 | 0.02 to 1.5° | 69 %, four at once | Earth; each other, nearly on one track |
| Galileo (EU) | 29 | 23 200 km, 55 to 57° | 17 in 10 | 0.05 to 0.5° | everywhere, four at once | Earth |
| Galileo 5 and 6 | 2 | 16 800 × 26 400 km, 49° | 37 in 20 | 0.8 and 1.3° (see section 4) | not calculated | the other Galileos, every 20 days |
| BeiDou, medium (China) | 28 | 21 500 km, 54 to 57° | 13 in 7 | 1.9 to 3.5° | everywhere, four at once | Earth; the 24-hour part |
| Zhihui Tianwang-1 (China) | 2 | 20 200 km, 53° | 2 in 1 | 0.4 and 1.0° | not calculated | each other |
| O3b (SES) | 30 | 8070 km, equator | 4.98 turns a day | no track to hold | 68 %: 40° S to 40° N, all around | each other: one rate |
| XMM-Newton (ESA) | 1 | 48 h ellipse, 63 to 68° | 1 in 2 | 4.7°, pushed | a telescope *(not sourced)* | Earth |
| OneWeb | 636 in twelve planes | 1175 to 1219 km, 87.93 to 87.89° | no cycle | no | a band (`docs/real_constellations.md`) | each other: the planes |
| TeLEOS-2 (Singapore) | 1 | 584 km, 10° | 44 in 3 | 0.07° | passes over 10° S to 10° N | Earth |
| 56 other low satellites of the year | | 460 to 1340 km | 1 to 27 days | mostly 0.003 to 0.4° | bands (section 5) | Earth, and mostly the Sun |

### How much the longitudes differ

The mean number of satellites in view (10 degrees or higher) at the longitude that sees fewest, divided by that at the one that sees most. 1 is a service alike for the whole band,
0 means that some longitudes never see a satellite (`service_by_latitude.csv`, which has the south as well):

| System | 0° | 20° N | 40° N | 60° N | 70° N |
|---|---|---|---|---|---|
| Michibiki | 0 | 0 | 0 | 0 | 0.06 |
| NavIC | 0 | 0 | 0 | 0 | 0 |
| BeiDou, 24-hour part | 0 | 0 | 0 | 0.11 | 0.27 |
| BeiDou, all | 0.50 | 0.50 | 0.51 | 0.61 | 0.77 |
| Arktika-M, 12 h | 0 | 0.32 | 0.62 | 0.92 | 0.97 |
| Meridian, 12 h | 0 | 0.40 | 0.64 | 0.92 | 0.97 |
| EKS, 12 h | 0 | 0.51 | 0.65 | 0.93 | 0.97 |
| Shiyan-10 and TJS, 12 h | 0 | 0.40 | 0.63 | 0.93 | 0.97 |
| ASBM, 16 h | 0.49 | 0.56 | 0.92 | 0.99 | 0.99 |
| GPS | 0.94 | 0.97 | 0.97 | 0.98 | 0.99 |
| GLONASS, Galileo, BeiDou medium, O3b | 0.98 to 1 | 0.99 to 1 | 0.99 to 1 | 1 (O3b: none) | 1 (O3b: none) |

**The reason is one for all.** A track of N turns passes N longitudes alike, evenly spaced, however many days it takes. One turn (24 hours) favours one sector of the globe, two turns (12 hours)
two, three turns in two days (16 hours) three, and with 13 or 17 there is nothing left to favour. Towards the pole the sectors merge into a cap. So "regional" is a matter of degree and of latitude: the 24-hour systems
are regional everywhere, the ellipses only towards the equator, where they serve little.

### Beside a Walker constellation

The fewest satellites of a Walker constellation from 1000 km that serve the same latitudes at the same elevation. The counts are proven by this program's search (`beside_walker.csv`).

| Served all the time | Real | Walker, 1000 km | One way, middle (farthest) | More loss, middle (farthest) |
|---|---|---|---|---|
| 65° N to the pole, 20° | ASBM: 2 | 36 | 143 ms against 5 (156 against 7) | 29 dB (27) |
| 40° N to the pole, 20° | Meridian: 5 | 82 | 123 ms against 5 (140 against 7) | 28 dB (26) |
| equator to 40° N, 20° | O3b: 30 | 75 | 29 ms against 5 (35 against 7) | 16 dB (14) |
| 30 to 45° N, 125 to 150° E, 50° | Michibiki: 6 | 561 are enough; stopped after 6 minutes, so fewer may be | 129 ms (131) | |

"Middle" is the median over the places of the band and over time of the distance to the highest satellite; "farthest" is the worst place and moment. To be fair to the Walker constellations:

- They serve the same latitudes in the south as well, all around the Earth.
- 36, 82 and 75 are designs with one satellite in each plane, which is many launches. In few planes it takes 38 in 2, 95 in 5 and 80 in 8.
- The designs of 82 and 75 have only 0.04 degrees to spare. Real orbits swing by more than that, so a real constellation needs some more.
- From higher than 1000 km fewer are enough.

And the real systems were not designed to be the smallest. A satellite that reaches from 40 000 km is another machine than one at 1000 km.

## 1. What counts

The kinds of "in step" and the way to measure each were set first. **The limits were chosen after a first look at the data**, where they separate groups that lie apart; the rule for the chance was corrected after a reader had tested it.
What each limit decides is in `held_limits.csv`, and below.

- **Turns per day** count while the Earth turns once under the orbital plane. "N turns in D days" means that the track closes.
- **Where a track lies** is one angle: `turned × D / N - earth turned` (`track_hold.py`). It stands still if the cycle is kept.
- **Held**: over at least 150 days the angle stayed (for 96 % of the sets) within 10 degrees, and within a quarter of the distance to the next pass, and the chance is below 1 %.
- **The chance** is that of a satellite with any number of turns per day, which never changes, to seem to hold *some* cycle of up to 30 days as well as this one does. For one cycle of D days it is 2 × r × n: r is how far the turns per day may be off
  for the track to stay in the band, r = band / 360° / days seen × turns per day, and n is the number of cycles of up to D days between two whole numbers of turns. For all cycles together it is the share of all turns per day that lies within reach of
  any of them (`chance_of_any_cycle`). Of 2000 made-up satellites with random rates 1 % pass.
  **The first version of this page took the chance for one cycle alone, and then 88 low satellites passed instead of 57.** The true chance of that rule was about 3 %. Most of the 31 that are gone probably are held: among them are all three Gaofen-3, four Tianhui-2, and
  Pléiades with SPOT 6, which share a cycle and a track. But their cycles of 13 to 29 days are so many that for each alone it cannot be told from chance.
- **Flown.** Rocket bodies and debris go out by the kind that the catalogue gives (28 800 of 71 849 objects are payloads). A payload is *flown* if the catalogue says that it works, or if its height made a step within ten sets that only an engine makes: more than 5 km at 24 hours, 1 km
  between, 100 m in low orbits. That is more than 95 % of the dead make, except for the few inclined ones of 24 hours. In low orbits and on ellipses only steps upwards count, because air drag makes steps down. Or if it stands still (within a degree) over the equator away from
  75.1° E and 105.3° W: these are the two longitudes where the Earth's shape lets a satellite rest, and 3 degrees around them prove nothing. Satellites that are being raised count as flown too. All others are *left alone*.
- **Planes that turn alike**: to 0.003 degrees a day, about a degree a year, by J2. Only groups of five or more satellites with a common name are compared, in every pair except two that both follow the Sun. J2 alone is off by 0.009 degrees a day between 53 and 43 degrees of
  inclination, so for orbits that far apart the limit is finer than the method; for nearly equal ones most of the error cancels.
- **With the Sun**: the plane turns as the Sun seems to, within 0.02 degrees a day.
- **On one track**, for low satellites: closer than a twentieth of the distance to the next pass.

What the rules cannot find: **formations**, such as the Yaogan triplets, GRACE-FO or the four MMS satellites. They keep a distance to each other, and these rules look only at planes and tracks.

What was left (`held_counts.csv`):

| Kind of orbit | Payloads | Flown | of these held | Left alone | of these held |
|---|---|---|---|---|---|
| over the equator, 24 h | 1269 | 554 | 484 | 715 | 28 |
| inclined, 24 h | 43 | 22 | 22 | 21 | 3 |
| long ellipse | 285 | 94 | 13 | 191 | 5 |
| medium height, round | 349 | 157 | 116 | 192 | 92 |
| low, Sun-synchronous | 1353 | 1002 | 47 | 351 | 1 |
| low, other | 9433 | 7399 | 10 | 2034 | 6 |

"Over the equator" includes old satellites that the Sun and the Moon have tilted by up to 15 degrees.

**How good is the rule?** Where there is hardly any air, above 840 km, 7 of 1025 satellites that are left alone pass it: 0.7 %, as the chance says (`held_by_height.csv`). Below 840 km none of 1360 does, but that is no test, because drag moves them out of any cycle.
A *flown* satellite that keeps its height for another reason can pass by chance too. The weakest of the 57 that stand alone in their cycle are Formosat-5, Emisat and Kondor-FKA 1.

**What the limits decide.** With each limit halved or doubled, between 41 and 65 low satellites count as held. None of a large constellation is among them. One comes close: 115 Starlinks at 490 km and 43 degrees drifted
over 9.2 degrees in the eleven months, slowly and always one way (`docs/real_constellations.md`, section 6). That is 38 % of the distance between passes. They would pass if half of it were allowed *and* a chance of 3 %. Their tracks lie everywhere, so it is no service for a region.

**Only for the year.** Qianfan, Hulianwang (Guowang) and Kuiper had few satellites then or none. Of the large shells of today, Qianfan's, with 215 satellites, is within a hundred-thousandth of 175 turns in 13 days (`large_shells.csv`). With one orbit each it cannot be said
whether that is held; its tracks lie everywhere.

## 2. One range of longitudes: 24 hours

![Tracks of Michibiki, NavIC and the 24-hour part of BeiDou, and the lowest elevation that they keep](../data/real_regional/figures/real_24_hours.png)

- **Michibiki.** Three satellites on slightly flat orbits (e 0.075, perigee in the south) linger over Japan, and three stand near the equator. From 30 to 45° N and 125 to 150° E the highest satellite never stood below 51 degrees (63.7 at 35° N, 140° E; `service_map.csv`). Japan's Cabinet Office
  describes the figure of eight and [eight hours a day above 70 degrees near Tokyo](https://qzss.go.jp/en/technical/technology/orbit.html) for one satellite. The seventh satellite was launched in [August 2026](https://global.jaxa.jp/press/2026/08/20260811-1_e.html); the fifth was lost
  [in a failed launch](https://theregister.com/science/2026/08/11/japan-kind-of-completes-its-sovereign-satnav-constellation/5285838) in December 2025.
- **NavIC** has crossings at 55.0 and 111.8° E in the data, where [ISRO puts them](https://www.isro.gov.in/SatelliteNavigationServices.html). Its service area is India and 1500 km around it. **Only four of its satellites are fully operational in the catalogue today**, the least that gives a
  position. At 75° E all four together stand always above 24 degrees at 15° N, above 12 at 30° N, and above 8 at 35° N.
- **BeiDou** mixes three kinds of orbit, 24 hours over the equator, 24 hours inclined, and medium. They fit: the medium ones repeat after 7 days, the others after 1, so the whole system stands over the Earth as before every 7 days. Near the equator the best longitude sees twice as many satellites as
  the worst: **a global system with a regional half.**
- **Single satellites.** Ludi Tance-4 is a radar that [draws a figure of eight over 89.5° E](https://space.oscar.wmo.int/satellites/view/ludi_tance_4_01a) up to 16 degrees of latitude; 89.6° measured. SDO's orbit was tilted towards
  [the latitude of its ground station in New Mexico](https://ntrs.nasa.gov/api/citations/20070034886/downloads/20070034886.pdf), for contact without a break: **a regional orbit for one dish.** AMC-14, and USA 99 (a Milstar) over 90° W, passed the rule in the year.
  Shiyan-29 was launched in September 2025 and has one orbit here, at 29 degrees. What Shiyan-9 and 29, AMC-14 and USA 99 do there: *not sourced*.
- **How they are held.** The inclined ones of Japan and China let their track swing over 4 to 6 degrees and then push it back, by 11 to 17 km of height in one step. NavIC's smaller steps of 3 km keep 0.3 degrees. Half of the geostationary ones stay within 0.09 degrees.
- **The radio satellites for North America are gone.** The three Sirius satellites on 24-hour ellipses are listed as not operational; they were [moved away in 2016](https://en.wikipedia.org/wiki/List_of_SiriusXM_satellites). Of working satellites with published elements, none is on a Tundra orbit
  in the strict sense (24 hours at 63 degrees).

## 3. Long ellipses: a cap around the pole

![Five systems on long ellipses, seen from above the North Pole, with the lowest elevation that they keep](../data/real_regional/figures/real_ellipses.png)

**All 20 working ellipses with published elements that are within 2 % of 1.5 or 2 turns a day stand between 62.7 and 65.5 degrees** (`ellipses_today.csv`), around the 63.4 at which an ellipse does not turn within its plane. Their perigee moves by 6 degrees a year at most.
Just outside of the 2 % are Shijian-31, launched in 2026, at 1.92 turns and also 63.4 degrees, and the amateur satellite AO-10, at 2.05 turns and 26 degrees. Its perigee turns by 96 degrees a year: the exception that shows why.

- **ASBM.** In 16 hours each satellite has its highest point over three places, 120 degrees apart, and so the cap is nearly round: everywhere from 65° N at 20 degrees, from 55° N at 10. [Space Norway says](https://spacenorway.no/en/heosat/) "full coverage throughout the Arctic north of 65° N" with two
  satellites 8 hours apart: confirmed. Both orbits of today keep the cycle to about 2 parts in 100 000, and both lie on one track. They are missing in the year, so how well it is held is not known.
- **Arktika-M.** Two satellites at 12 hours have two highest points, 180 degrees apart. Their cap is a lens: down to 45° N over Canada and Russia, but only to 70° N across it. They are for [weather pictures of the Arctic](https://wmo.int/node/25282), for which two satellites were planned.
- **Meridian** carries [communications for the far north](https://space.skyrocket.de/doc_sdat/meridian.htm). In the year none of its four made a step of more than 300 m, and still they stayed within 3.7 degrees. A Molniya satellite of 1991 that nobody flies stayed within 4.1.
- **EKS.** An early-warning system, [by outside analysts](https://russianforces.org/blog/2026/01/russian_early-warning_satellit.shtml), who also report that most of it has failed. The orbits agree: Cosmos 2510 and 2518 had left their tracks in the year, and today the other four drift. Cosmos 2541 has its
  highest point 9 degrees from where it was.
- **Shiyan-10 and TJS.** In the year two satellites, with highest points at 177 and 186° E. Today there are four, in pairs: 176 and 176, 183 and 185. So new satellites were put on the tracks of the old ones. Their purpose is [not published](https://wikipedia.com/wiki/Shiyan_(satellite)).

## 4. Medium orbits: navigation in step with the Earth

![GLONASS with the track of one of its satellites, and O3b over the equator, with the lowest elevation that they keep](../data/real_regional/figures/real_bands.png)

![Where the tracks of navigation satellites lie between two passes](../data/real_regional/figures/real_track_places.png)

- **All four repeat, each in its own cycle**: 2 turns in 1 day, 17 in 8, 17 in 10, 13 in 7. That is known: [GLONASS](https://www.gpsworld.com/innovation-glonass-past-present-and-future), [Galileo](https://www.esa.int/Applications/Satellite_navigation/Sixth_Galileo_satellite_reaches_corrected_orbit),
  [BeiDou](https://en.wikipedia.org/wiki/List_of_BeiDou_satellites).
- **How often, and how hard, they are pushed.** Working satellites on station, by the steps of their height that are larger than 100 m (`navigation_steps.csv`):

| System | Satellites | with a step over 1 km | with a step over 100 m | largest step | seen together for |
|---|---|---|---|---|---|
| GPS, 2 turns in 1 day | 36 | 23 | 25 | 8.3 km | 33 years |
| BeiDou medium, 13 in 7 | 26 | 0 | 6 (one of them twice) | 456 m | 24 years |
| GLONASS, 17 in 8 | 25 | 0 | 4 | 380 m | 23 years |
| Galileo, 17 in 10 | 25 | 0 | 1 | 169 m | 23 years |

  "On station" means that the height stayed within 50 km all year. That leaves out BeiDou-3 M25 and M27 and Galileo 29 to 32, which were still on their way and made steps of over 100 km.
- **Why GPS.** An orbit of exactly two turns a day meets the same bumps of the Earth's gravity at every pass, and they add up. The literature finds [a strong resonance for GPS and no large drift for Galileo and GLONASS](https://link.springer.com/10.1007/s10291-024-01708-5). GPS is said to be kept
  [within 2 degrees of longitude](https://arxiv.org/pdf/2508.01660) to either side; for the middle satellite a band of 2.6 degrees was measured.
- **GLONASS: nearly one track for all.** Its published layout (three planes 120 degrees apart, eight satellites 45 degrees apart in each, [15 degrees more from plane to plane](https://www.gpsworld.com/innovation-glonass-past-present-and-future)) puts all 24 on one track exactly; a test calculates
  that. Measured, the 21 satellites that were operational in the year and still are lie within 5.6 degrees, a quarter of the 21.2 between two passes. Four that the catalogue calls backups lie at 4.9, 9.4, 12.2 and 16.9 degrees, where the others lie from 6.1 to 11.7. By the strict limit for low satellites, a twentieth, it is
  not one track. But it is no accident either: the 86 that were left alone and still repeat lie everywhere.
- **Galileo 5 and 6** were launched into a wrong orbit. ESA could not bring them to the right one, and chose [one that repeats every 20 days](https://www.esa.int/Applications/Satellite_navigation/Sixth_Galileo_satellite_reaches_corrected_orbit), twice the cycle of the others. Measured: 37 turns in 20 days, within
  0.8 and 1.3 degrees. Each alone could be chance (1.4 and 1.8 %, so they fail our rule); that it is not, ESA says. **This is the clearest case of orbits of different height, inclination and shape put in step on purpose.**
- **O3b** is regional in latitude only: everything within 40 degrees of the equator, every longitude alike. 20 satellites and 10 newer ones share one rate to 1 part in 100 000 (`members_today.csv`). [SES says](https://www.ses.com/networks/o3b-meo) 50 degrees to either side, which here is the limit at 10 degrees of
  elevation.
- **Unexpected: Yaogan-45 and 46**, at 7500 km and 20 degrees, launched in autumn 2025. Both make 5.2916 turns a day, equal to five digits, which is no short cycle. China calls the series remote sensing; [the purpose of these two is not known](https://www.china-in-space.com/p/third-beyond-low-earth-orbit-yaogan).
- **Zhihui Tianwang-1**, two satellites at GPS height on tracks 1.6 degrees apart, are the first of [a planned communications system](https://spacenews.com/?p=421848) of eight.

## 5. Low orbits

### The same picture again

![Low satellites that share a track, by the days between them](../data/real_regional/figures/real_followers.png)

The figure shows the tracks that are passed on three days or more of a cycle. CSK is COSMO-SkyMed, S is Sentinel and C is Cosmos.

![The tracks of TeLEOS-2 around the equator and of CSG-1 over Italy](../data/real_regional/figures/real_low_tracks.png)

- **Tightest**: Sentinel-1A, TerraSAR-X, the three RCM and a few Chinese satellites kept their track within 0.003 to 0.006 degrees, which is 300 to 700 m, for eleven months of a strong Sun.
- **Trains.** In the year, 12 tracks carried two satellites or more that held them (`same_track.csv`). On the largest, **five Italian satellites (COSMO-SkyMed and its successor CSG) and two Argentine SAOCOM** passed the same lines within 2 km, each a whole number of days after the other; the cycle has 16. They
  [work together for emergencies](https://directory.eoportal.org/satellite-missions/saocom). A third CSG has joined since, and the first COSMO-SkyMed is no longer there. Others: TerraSAR-X, TanDEM-X and the Spanish [PAZ](https://www.dlr.de/en/rb/research-operation/missions/earth-observation-science/paz); Landsat 8 and 9,
  [8 days apart](https://www.usgs.gov/faqs/what-landsat-satellite-constellation); the three Canadian RCM, 4 days apart. `same_track_today.csv` rests on one orbit each, and some that share a track there have nothing to do with each other.
- **Same plane, other track.** Sentinel-5P flies [a few minutes behind Suomi NPP](https://sentinel.esa.int/web/sentinel/missions/sentinel-5p/orbit), but its track lies a quarter of a pass beside, because the Earth turns in those minutes. (Both are among the 31 that the stricter rule leaves out.)
- **Not with the Sun.** Ten held a track on other orbits. Sentinel-6, Haiyang-2C and 2D and SWOT measure the height of the sea *(not sourced here)*. Cosmos 2554, 2565 and 2570 fly one track of 83 turns in 6 days at 904 km; they are
  [thought to be for signals intelligence](https://thespacereview.com/article/4154/1).
- **Near the equator** only TeLEOS-2 of [Singapore](https://www.stengg.com/en/newsroom/news-releases/st-engineering-launches-its-first-sar-satellite/) held a track, at 10 degrees.

### Is any low constellation made for a region?

**For a band, yes; for a range of longitudes, none was found.** Every low shell of five satellites or more with one name and less than 50 degrees of inclination was flown for 14 days (`low_bands.csv`): 17 shells. They serve up to a latitude of 34 to 67 degrees at 20 degrees of elevation: Formosat-7 (COSMIC-2) at 24 degrees
of inclination to 34, three Yaogan shells at 35 to 45, Starlink at 43 to 52. At the equator and at the edge of each band the longitude that sees fewest has 91 to 99.7 % of what the best one has, and what is left is the short time. So they choose latitudes, by their inclination, and never longitudes. Smaller groups, and the Starlinks at 30.5 degrees
that were still on their way at two heights, are not among the 17.

## 6. Planes in step

### With each other: OneWeb

![The inclination of OneWeb's planes against their height with the one that J2 asks for, and how far the planes turn apart in a year](../data/real_regional/figures/real_oneweb.png)

- **How alike they turn.** J2 turns a plane at a rate that goes with cos(i) / a^3.5. For the twelve heights of today the rates lie within 0.0009 degrees a day, a third of a degree in a year. With one inclination for all it would be 0.0041, or 1.5 degrees. In the year, measured from the nodes of every satellite, they lay within 0.0016 degrees a day
  (`planes_by_height.csv`; `docs/real_constellations.md`, section 4, found at most 0.52 degrees in 332 days).
- **The inclinations follow the heights.** From the lowest plane to the highest J2 asks for 0.043 degrees less. Flown are 0.045 less, and every plane is within 0.006 degrees of what is asked (within 0.01 in the year). That is hard to get by accident. Whether the operator chose it for this reason: *not sourced*; a search found
  only the heights and the inclination.
- **What is not in step.** The satellites. Each plane runs 3.7 to 3.8 degrees a day behind the one 4 km below, so every satellite of one plane passes every one of the next within a hundred days. Coverage has to hold for every position of the one against the other, as `docs/real_constellations.md` says of the Starlink pair.
- **Why it is cheap here.** Near the pole cos(i) is small, and a small change of i changes it by a large share. 44 km of height cost 0.04 degrees of inclination. At 53 degrees the pair of Starlink shells of 2024 paid 0.16 degrees for 7.5 km, more than twenty times as much for each kilometre. And there is less to gain: planes at 88 degrees hardly turn at all.
- **Two smaller cases at the same kind of inclination** (`planes_in_step.csv`): five Iridium satellites 30 km below the main shell and 0.05 degrees steeper turn with it to 0.0001 degrees a day, and nine Qianfan satellites 10 km above theirs to 0.0015.
- **Away from the poles nobody does it today.** The matched pair of Starlink shells of 2024 is gone, and the three large inclined shells of today turn against each other by 1 to 3 degrees a day.

### With the Sun

![Height and inclination of Sun-synchronous satellites, with the curve from J2, and their local times](../data/real_regional/figures/real_sun.png)

By far the most common way to match height and inclination: 1002 of the 8401 flown low satellites. The curve is J2 alone. Those that also hold their track keep their local time best: half of them moved by less than 0.1 minutes in the year, against 4.1 for the others (`sun_synchronous.csv`). The favourite times of the northward crossing are 21 to
23 h, 2 h, 6 and 18 h, and 10 h.

### All ways of being in step across different orbits

| Through | Who | What stays together |
|---|---|---|
| J2 | OneWeb's twelve heights; five Iridium and nine Qianfan satellites beside their shells | planes, not satellites |
| J2 and the Sun | 1002 Sun-synchronous satellites at all heights from 300 to 1200 km | each plane with the Sun, and so with all others |
| the Earth's turning | BeiDou's three kinds of orbit (7 days); Galileo 5 and 6 with the others (20 days); Michibiki and NavIC with their equatorial satellites (1 day) | everything, each time the common cycle ends |

## What this means for a design

- **For one region, the systems that we found go high.** At 1000 km a satellite is in view for minutes, wherever its track runs. `docs/regional_designs.md` finds the same from the other side: low regional designs save little. No low system that serves a range of longitudes was found.
- **Ellipses are the real competitor in the far north**: 2 satellites from 65° N and 5 from 40° N, against 36 and 82 at 1000 km, which serve the south as well. A fair comparison needs the link: 26 to 29 dB, and the antenna that makes up for it.
- **A shell need not have one height.** Near-polar planes can fly kilometres apart, which keeps satellites of different planes from meeting, and still stay in step for the price of hundredths of a degree. At 53 degrees the same costs far more.
- **Holding a track can be done**: single satellites and groups of up to seven did it, some within 700 m. No large constellation has shown it.
- **In high orbits, one and two turns a day need the largest pushes.** At 17 turns in 8 or 10 days small and rare ones are enough, and 86 dead GLONASS satellites kept within 2.6 degrees for eleven months. In low orbits every track needs pushes, because of the air.

## Limits

- **What the catalogue leaves out.** 746 payloads in Earth orbit have no published elements, 710 of them American (counted in `satcat.csv` of that day; not in a table here). Military satellites on ellipses would be among them *(not sourced)*, so "all" here means all that are published.
- **The year ends in March 2025.** Satellites launched later have one orbit here, and nothing is said about whether they hold it.
- **Whether a satellite works** is CelesTrak's word of today, not of the year. A satellite that failed in between counts as flown if its orbit shows a step or its track is held against drift, and else as left alone.
- **Steps** are seen from about 130 m upwards in medium orbits; the largest that a satellite on station made without one is 91 m. On ellipses and at 24 hours the Sun and the Moon move the height by hundreds of metres to kilometres, and smaller pushes cannot be told from that.
- **The systems of the tables** were named after the rules had found them (`systems.py`), so that their satellites of today could be put together.
- **Positions.** SGP4 with the Sun and the Moon, as the public `sgp4` package gives them to 5 cm (`tests/orbit_history/test_service.py`). Against the element set of the next day, the middle error is 0.2 to 1.2 km, and 9 km for XMM-Newton, from nine pairs (`position_checks.csv`). After a week it is up to 9 km (81 for XMM-Newton, 27 for
  Landsat 8), which changes no elevation here by a tenth of a degree. Engines are not foreseen: they shift a track by up to some degrees within weeks. The sets of BeiDou-2 IGSO-7 and IRNSS-1B were 17 and 29 days old.
- **The lowest elevation** is that of a grid of 5 degrees and of steps of 5 minutes (10 for cycles of a week or more). On a finer grid the referee found it lower by 0.05 to 0.25 degrees. It is a calculation, not a proof, unlike the Walker counts beside it.

## Making it again

```
python3 tools/fetch_orbit_history.py catalogue runs/orbit_history
python3 tools/fetch_orbit_history.py series runs/orbit_history
walkersim real-constellations runs/orbit_history --only regional --output data/real_regional      # 6 to 10 minutes
for name in 24-hours ellipses bands track-places followers low-tracks oneweb sun; do
    walkersim figure real-$name --output data/real_regional/figures
done
```

The tables change with the day on which the catalogue is read. Web pages were read on 1 January 2027, through a search engine's summaries; they were not checked line by line.
