# What real constellations show about shells, drift and drag

The paper and the website design for a band of latitudes with one shell: all orbital planes at one height and one
inclination. The argument for that was theory. This page tests it against what real satellites did, mostly over the
eleven months from 1 May 2024 to 30 March 2025, which include the strongest geomagnetic storm in twenty years. The seven
questions were written down before the data was read (issue 69, decision D65 in `PLAN.md`).

## What this means for "why zonal"

**The data supports the design for one shell and a band of latitudes, but not for the reason that synchronising is
impossible or that the Sun is unpredictable.**

- **Supported.** Within a shell the pattern stays: after eleven months the middle satellite of a Starlink shell was 0.02
  to 0.05 degrees from its place, and the planes had moved against each other by less than 0.03 degrees. Between shells
  of clearly different inclination the planes turned against each other by up to 7 degrees a day, as J2 predicts to
  better than 1 %. Over 28 days a user of a full shell saw the same number of satellites at every longitude, to 0.7 %,
  while the number changed by a factor of four with latitude.
- **Against it.** Planes of different height *and* inclination do not have to drift. Two Starlink shells, at 540.0 km
  and 53.22° and at 547.4 km and 53.05°, have exactly the pair of heights at which both turn alike. Their planes stood
  interleaved half-way and moved by 0.01 degrees in 332 days. OneWeb flies each of its twelve planes at a height of its
  own, about 4 km from the next.
- **The Sun is not the reason.** Satellites left alone fall unevenly and lose their places, also when they are all
  alike. Satellites that are pushed kept theirs through the storm to half a degree. What no push can change is
  arithmetic: a satellite 7.5 km lower goes around faster, and runs ahead by 8.8 degrees every day, storm or not.
- **A repeating ground track is not impossible either.** Two Starlink shells nearly had one. Most shells do not, and
  then the band is what the Earth's turning makes of every orbit.

A sentence that the numbers below carry: *"Within a shell, the planes and satellites of operating constellations hold
their relative positions to hundredths of a degree for months, while satellites of shells a few kilometres apart in
height slip past each other by degrees per day. Because the Earth turns under them, a shell covers all longitudes of a
latitude alike."* A sentence that they do **not** carry: "shells of different height or inclination always drift apart".

## 1. What are real constellations?

**Shells of one inclination, and nearly always one height; OneWeb is the exception.** Supports the argument, with an
exception that matters.

On 1 January 2027 (`shells_today.csv`), counting a satellite as in a shell if it is within 1 km and 0.05 degrees:

| Constellation | Satellites | Shells |
|---|---|---|
| Starlink | 10 494 | 463 km 53.16° (3332), 485 km 43° (3140), 462.5 km 97.28° (1291), 472.5 km 70° (600); smaller groups at 354, 355.5 and 471 km (829); 1302 elsewhere |
| OneWeb | 651 | twelve, from 1175 to 1219 km, 87.9°, one orbital plane each (637); 14 elsewhere |
| Kuiper, being built | 391 | 630 km 51.9° (385) |
| Iridium | 80 | 774.6 km 86.4° (67: six planes of 11 and one spare); 13 elsewhere |
| Qianfan, being built | 238 | 1065.5 km 89° (198) |
| Hulianwang, being built | 177 | 1150 km 50° (117), 1165 km 86.5° (60) |

- **One height** means tens of metres: 90 % of the satellites of each large shell are within 65 m of its height.
- **Never all satellites.** An eighth of Starlink is not in any shell: being raised, lowered, moved, or spare. The
  groups at 354 and 355.5 km are probably on their way too; one day of data cannot tell.
- **Planes.** On 2 May 2024 the 72 planes at 547.4 km were 4.998 to 5.003 degrees apart, and those at 540.0 km 4.86 to
  5.14. Iridium's are 31.5 to 31.6 degrees apart, and 22 degrees where the first and the last plane meet head-on, as a
  Walker Star has it. The new large Starlink shells are not even: at 463 km the planes are 1.6 to 6.6 degrees apart.
- **Shells change.** Of the six Starlink shells of 2024, none is at its height today. In the year measured here the
  shell at 547.4 km went from 1095 to 855 satellites on station.
- **OneWeb** keeps neighbouring heights 4 km apart, and inclinations between 87.89 and 87.93 degrees.

## 2. Within a shell, do the planes keep their distances?

**Yes: to better than 0.03 degrees in every Starlink shell, also through the storms.** Supports the argument.

Change of the distance between neighbouring planes from 2 May 2024 to 30 March 2025 (`shells_year.csv`):

| Shell | Stayed on station | Planes | Middle change | Largest change on any day | Turning rate, measured | From J2 |
|---|---|---|---|---|---|---|
| Starlink 540.0 km, 53.22° | 1413 | 72 | 0.001° | 0.005° | -4.4892°/day | -4.4893 |
| Starlink 547.4 km, 53.05° | 848 | 72 | 0.001° | 0.006° | -4.4892 | -4.4894 |
| Starlink 561.0 km, 43° | 1259 | 28 | 0.002° | 0.007° | -5.4338 | -5.4251 |
| Starlink 570.0 km, 70° | 286 | 21 | 0.001° | 0.006° | -2.5214 | -2.5257 |
| Starlink 560.0 km, 97.66° | 172 | 5 | 0.003° | 0.018° | 0.9857 | 0.9887 |
| Starlink 490.0 km, 43° | 119 | 7 | 0.009° | 0.026° | -5.6331 | -5.6242 |
| Iridium 774.6 km, 86.4° | 67 | 6 | 0.047° | 0.145° | -0.4179 | -0.4192 |

"Stayed" are the satellites on station on at least 90 % of the days; the other columns use every satellite on the days
on which it was. Between 3 and 20 May 2024 no distance in any of these shells had changed by more than 0.011 degrees, so
the storm left no mark on the planes.

Iridium's distances change steadily, and five times as much as any of Starlink's. The Moon and the Sun pull planes that
stand differently in different ways; whether that is the reason was not examined.

## 3. Within a plane, do the satellites keep their places?

**Yes, to a few hundredths of a degree, because they are pushed.** In the storm the middle satellite was off by up to
0.15 degrees, and 95 % of them stayed within 0.5. Supports the argument, with the condition at the end of this section.

![How far satellites moved along their orbits against the others of their shell or group, from May 2024 to March 2025, on a logarithmic scale](../data/real_constellations/figures/real_places.png)

| Shell | Usual middle | Usual 95 % | Worst middle, 11 to 15 May | Worst 95 %, 11 to 15 May | Moved over 2° by the end |
|---|---|---|---|---|---|
| Starlink 540.0 km | 0.023° | 0.10° | 0.084° | 0.46° | 1.2 % |
| Starlink 547.4 km | 0.039° | 0.13° | 0.056° | 0.21° | 0.8 % |
| Starlink 561.0 km | 0.023° | 0.12° | 0.072° | 0.25° | 4.4 % |
| Starlink 570.0 km | 0.021° | 0.15° | 0.075° | 0.31° | 8.2 % |
| Starlink 560.0 km | 0.017° | 0.11° | 0.053° | 0.16° | 1.6 % |
| Starlink 490.0 km | 0.048° | 0.16° | 0.152° | 0.44° | 2.6 % |
| Iridium 774.6 km | 0.020° | 0.08° | 0.036° | 0.14° | none |

All are distances from the place on 2 May 2024, against the middle satellite of the shell ("usual" is the middle of the
days from June 2024). 0.02 degrees are 2.4 km, which is also the error of these orbits, so the satellites may be better
in place than this. In step for eleven months means that the average heights of the satellites were equal to about 10
cm: a satellite 1 km higher falls 1.18 degrees behind per day.

- **Operators do move satellites.** The last column are satellites that were given another place. In four of OneWeb's
  twelve planes about half of the satellites or more moved by over 2 degrees.
- **Without pushes it fails.** 28 Flock satellites, all alike, without an engine and released together, were 19 degrees
  from their places after 30 days (the middle one), 65 after three months, and more than a whole turn after eleven. Most
  of that comes from heights that differed by 2.4 km from the start, not from the Sun.

So "satellites of one shell do not drift out of phase" is true of satellites that are held. It is not a property of the
orbit alone.

## 4. Between shells, do the planes drift against each other?

**They do, as fast as J2 predicts, unless height and inclination are chosen as a pair. One pair of Starlink shells
was.** This goes against the argument as it was stated.

![How far the planes of three Starlink shells turned against those of a fourth, measured and predicted](../data/real_constellations/figures/real_planes.png)

Seen from the shell at 540.0 km and 53.22° (`shell_pairs.csv` has all pairs):

| Second shell | Planes turn, measured | Predicted from J2 | In 332 days | Satellites run ahead along the orbit |
|---|---|---|---|---|
| 547.4 km, 53.05° | 0.00003°/day | -0.0001 | **0.01°** | -8.75°/day |
| 561.0 km, 43° | -0.9445 | -0.9358 | -314° | -19.4 |
| 570.0 km, 70° | 1.9679 | 1.9636 | 653° | -42.3 |
| 560.0 km, 97.66° | 5.4749 | 5.4780 | 1818° | -33.6 |
| 490.0 km, 43° | -1.1439 | -1.1349 | -380° | 64.9 |

- **The matched pair.** A plane of 53.22° turns as fast as one of 53.05° at 547.4 km if it is at 539.9 km. The
  satellites flew at 540.0 km. Both shells have 72 planes, and those of the one stood in the middle between those of the
  other: 2.545 degrees east of them at the start, 2.550 at the end, of 5. That is how one would do it on purpose. What
  the operator intended is not in this data.
- **OneWeb's planes** moved against each other by at most 0.52° in 332 days, though the lowest and the highest are 44 km
  apart. With equal inclinations those two would drift by 1.5° a year. Near the poles J2 turns planes so slowly that the
  height hardly matters.
- **Places are another matter.** In every pair the satellites of one shell run ahead of the other's by degrees per
  day: 8.75 between the matched Starlink shells, 3.7 between OneWeb planes of neighbouring heights. So two matched
  shells keep the picture of their planes, but not that of their satellites. Coverage that needs both has to hold for
  every position of the one against the other.

## 5. Drag and the Sun: how much is common to a shell?

**Alike satellites at one height fall mostly together, but not exactly; and those of a held shell show the Sun only as a
few days of disorder.** Supports the argument in part.

![Solar activity, the height of a held Starlink shell, and the daily loss of height of satellites without an engine, May 2024](../data/real_constellations/figures/real_storm.png)

Drag cannot be seen in a shell that is pushed all the time. It shows in satellites that nobody pushes
(`left_alone_days.csv`):

| | 28 Flock, 505 km, no engine | 21 Starlink, 511 to 545 km, not pushed |
|---|---|---|
| Loss per day, middle of 3 to 9 May 2024 | 65 m | 169 m |
| On 11 May (Ap 271) | **261 m** (90 %: 204 to 321) | **628 m** (90 %: 163 to 1026) |
| On 12 August (Ap 127, F10.7 272) | 210 m, at 498 km | 380 m, at 514 km (16 satellites) |
| Day-to-day change explained by the common loss | 90 % | 34 % |
| Total loss in 90 days, against the middle one | 0.83 to 1.19 times | 0.40 to 1.67 times |

- **The Sun.** Over 333 days the loss of the Flock group grew by 1.56 times per 100 units of F10.7, 1.78 times per 100
  of Ap, and 1.24 times per 10 km of lost height. The three explain 66 % of its variation. The Ap of a day is not known
  days ahead, which is the unpredictable part.
- **Common, but not equal.** Even among Flock satellites the total differed by up to a fifth. Part of that may be on
  purpose: their operator can turn them to change their drag. Starlink satellites that are not pushed differ by a factor
  of four, probably because they tumble or hold their panels differently. So drag is alike for satellites of a shell
  only as far as they fly alike.
- **Held shells in the storm.** Around 11 and 12 May the satellites at 540 km spread over 450 m in height, in place of
  the usual 77 (90 % of them), and on 13 May the middle one was 107 m *above* the shell. That fits how a lost place is
  won back: whoever has run ahead has to fly higher for a while. By 22 May the spread was usual again.
- **Cadence of pushes.** The height rose by over 20 m within a day, which drag cannot do, every 3 to 6 days per Starlink
  satellite, every 48 days for Iridium and every 29 to 67 for OneWeb. Smaller pushes are not seen, so the true cadence
  is higher.

## 6. Is the coverage of a real shell zonal?

**Yes. At one latitude every longitude sees the same, in all shells but one to 4 %.** Supports the argument; two
Starlink shells come close to an exception.

![Mean number of satellites of one Starlink shell in view, against longitude at six latitudes, and against latitude](../data/real_constellations/figures/real_zonal.png)

Mean number of satellites in view over 28 days from 1 May 2024, calculated from the real orbits of every day
(`seen.csv`): the difference between the best and the worst longitude, at the worst of the latitudes looked at.

| Shell | Turns per day | After a day, a track is next to an old one by | Widest gap between crossings after 28 days | Longitudes differ, 1 day | 28 days |
|---|---|---|---|---|---|
| Starlink 540.0 km | 14.870 | 3.1° | 1.4° | 1.6 % | 0.2 % |
| Starlink 561.0 km | 14.779 | 5.4° | 2.3° | 2.8 % | 0.3 % |
| Starlink 547.4 km | 14.847 | 3.7° | 1.8° | 3.9 % | 0.3 % |
| Starlink 570.0 km | 14.835 | 4.0° | 3.5° | 5.8 % | 0.7 % |
| Starlink 560.0 km, 97.66° | **15.003** | 0.08° | 22° | 6.7 % | 3.6 % |
| Starlink 490.0 km, 43° | **15.001** | 0.03° | 23° | 14 % | 11 % |
| Iridium 774.6 km | 14.277 | 7.0° | 1.5° | 2.3 % | 0.6 % |

"Turns per day" counts while the Earth turns once under the plane. A whole number would mean that the track repeats.

- **Most tracks sweep.** After 28 days no stretch of the equator wider than 1.4 to 3.5 degrees is left without a
  crossing of each satellite. OneWeb makes 13.05 to 13.17 turns, its widest gaps are 1.1 to 4.2 degrees.
- **Two nearly repeat every day.** At 490 km the tracks came back 0.03 degrees beside those of the day before, which
  adds up to 9 degrees in the eleven months, of the 24 between tracks. By chance a shell comes as near as 0.08 degrees
  in 1 of 150 cases, and two of six did. That suggests a choice, but the heights may have another reason, and the tracks
  were not held in place.
- **Even so, no region had the shell to itself.** The satellites at 490 km were spread over many tracks, and the
  longitudes still differ by 11 % at most at the equator, and by 4 % at the middle latitude.

Not shown: whether a design *on* a repeating track could serve one region with fewer satellites than a band needs. The
data has no constellation that was built for that. It is a question for a search.

## 7. What would synchronising take?

**For planes, a pair of height and inclination. For places, the same height, to metres. For a ground track, one certain
height, to tens of metres. Operators already hold heights better than that.** So the last does not support "impossible".

Calculated for the shell at 547.4 km and 53.05° (`synchronising.csv`), next to what was measured:

| Holding | to | needs | Measured |
|---|---|---|---|
| planes of 53.22° beside those of 53.05° | for good | a height of 539.9 km | flown, at 540.0 km |
| planes of 43° | for good | 947 km | not flown: 561 and 490 km, -0.94 and -1.14° per day |
| planes of 70° or 97.66° | for good | no such height (inside the Earth; turns the other way) | +1.97 and +5.47° per day |
| planes of two matched shells | 1° in a year | mean height right to 1.2 km, inclination to 0.026° | 90 % of the satellites within 90 m |
| satellites beside others 7.5 km higher | | impossible: 8.80° per day | 8.75° per day |
| satellites at their places | 0.1° in 30 days | mean height right to 2.8 m | 0.02 to 0.05° after 332 days, so about 0.1 m |
| a repeating ground track | 1° in 30 days, or in a year | mean height right to 440 m, or 36 m | not held by any shell here |
| alike satellites that lose 60 m per day, to a plan | 1° | a push within 5 days | a rise over 20 m every 3 to 6 days |
| the same, 10 % unlike, to each other | 1° | a push within 17 days | |

The height at a moment scatters by tens of metres, and by hundreds in a storm. What counts for a place or a track is the
average over weeks, and that is far better, because every satellite is steered back to its place. The same steering,
towards a fixed plan and not only towards each other, would hold a repeating track.

## How it was measured

- **Element sets.** A public orbit ("two-line element set") is a fit to observations, averaged over the variation within
  each turn. Its mean motion is converted to a height as SGP4 does it. Only such mean heights are compared here, never
  positions; the real radius varies by some 10 km within a turn.
- **Same moment.** Every satellite is brought to each midnight UTC from its sets before and after.
- **On station**: within 1 km and 0.05 degrees of the shell, on that day and on every known day from a week before to a
  week after. Everybody else is left out. This makes shells look better than constellations: a satellite that fails and
  sinks leaves the count.
- **Place**: the angle along the orbit, less what the middle satellite of the shell moved. It shows whether the parts
  stay together, not whether the whole runs ahead of a plan.
- **Shells of the year**: those of 2 May 2024 in which at least 100 (Starlink) or 40 satellites stayed on station on 90
  % of the days. Shells that were filled later are not in the tables of the year.
- **Not pushed**: lower after every seven days, by no more than 1 km per day; for Starlink only while above 500 km. That
  they have no push is concluded from this. That their loss is drag shows in its rising with the storm; a small steady
  thrust cannot be excluded.
- **Pushes were not removed.** Heights and places are as flown, steps included.
- The measures were tested on made-up shells flown with SGP4 and drag, with known drifts, pushes, and missing satellites
  (`tests/orbit_history/`). The limits above (1 km, a week, 20 m) were chosen after a first look at the heights in the
  data, the questions before it.

## What it cannot say

- **No causes or intentions**, only motion.
- **Little about single days.** Most satellites have one set per day, and during the storm the fits themselves were
  probably worse. Peaks of 11 to 13 May are uncertain by more than usual; how much was not determined.
- **Sets in the public catalogue may come from the operator's own predictions**, in part. That would make held
  satellites look a little better than they were observed to be. The dataset does not say which ones.
- **Views are calculated for round orbits** from each day's mean orbits, for minimum elevations of 25° (Starlink) and
  10° (Iridium). Whether a satellite was switched on is not known.
- **One solar cycle's peak.** In quiet years drag is much weaker, and everything about pushes would look easier.

## The data

| Source | What was used |
|---|---|
| CelesTrak, `gp.php?GROUP=...`, read on 1 January 2027 | the orbits of six constellations, 3 MB |
| CelesTrak, `SW-All.csv`, read on 1 January 2027 | observed F10.7 and daily mean Ap, 1 May 2024 to 29 March 2025 |
| "SpaceTrack-TimeSeries", Figshare 29067764 (arXiv 2506.13034) | 336 files with element sets, 0.6 of its 10.5 GB |

The Figshare archive has one file per day from 28 April 2024 to 31 March 2025, with one element set for nearly every
object in the catalogue, more than its description says. So OneWeb, Iridium and Flock could be measured too. Nine days
are missing (14 and 29 July, 24, 30 and 31 August, 1 and 27 September, 17 and 25 October 2024), and some files are a
third smaller than others. Predictions for later days, which are in the files too, were left out. The other 9.9 GB are
positions of Starlink satellites every few minutes, which were not read.

Neither the archive nor Space-Track, where its sets come from, allows passing the sets on, so they are not in the
repository. To measure again:

```bash
python3 tools/fetch_orbit_history.py all runs/orbit_history     # downloads 0.6 GB, 1.6 GB on disk
uv run walkersim real-constellations runs/orbit_history --output data/real_constellations     # two minutes
for name in storm places planes zonal; do
    uv run walkersim figure real-$name --output data/real_constellations/figures
done
```

Today's orbits change by the day, so `shells_today.csv` will differ. `data/real_constellations/README.md` describes the
tables.
