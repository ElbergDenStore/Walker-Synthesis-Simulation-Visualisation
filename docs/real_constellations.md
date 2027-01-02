# What real constellations show about shells, drift and drag

The paper and the website design for a band of latitudes with one shell: all orbital planes at one height and one
inclination. The argument for that was theory. This page tests it against what real satellites did, mostly over the
eleven months from 1 May 2024 to 30 March 2025, which include the strongest geomagnetic storm in twenty years. The first
seven questions were written down before the data was read (issue 69, decision D65 in `PLAN.md`). An independent referee
then recomputed the headline numbers with code of its own; they held, and what it found overstated is corrected here
(issue 71). Section 8 is a calculation that was added afterwards.

## What this means for "why zonal"

**The data supports the design for one shell and a band of latitudes, but not for the reason that synchronising is
impossible or that the Sun is unpredictable.** A reason that does hold is arithmetic: two shells of different
inclination can keep their planes together or their satellites, but not both.

What speaks against the argument as it was stated:

- **Planes of different inclination do not have to drift.** Two Starlink shells, at 539.97 km and 53.217° and at
  547.44 km and 53.054°, have the pair of heights at which both turn alike. Their planes stood interleaved half-way, and
  moved by 0.01 degrees in 332 days. OneWeb flies each of its twelve planes at a height of its own, the lower ones
  steeper, which takes away half of their drift.
- **The Sun is not the reason.** Satellites left alone fall unevenly and lose their places, also when they are all
  alike. Of the satellites that stayed on station, 95 % kept theirs through the storm to half a degree.
- **A repeating ground track is not impossible.** Two Starlink shells nearly had one for weeks, and holding one takes no
  better control than they showed. None held one on purpose, as far as the data tells.
- **For a region with a large span of latitudes it is still open** how much a design of its own could save. Section 8
  gives a limit for it that is too weak to decide (Greenland from 855 km: at most 43 %).

What supports it:

- **Within a shell the pattern stays.** After eleven months the middle satellite *of those still on station* was 0.02 to
  0.05 degrees from its place, the planes had moved against each other by less than 0.03 degrees, and the satellites of
  no plane had run ahead of the shell by more than 0.08. But not all stayed: of the satellites of the first day, between
  96 % (540 km) and 69 % (490 km) were still there and within one degree of their place.
- **Matching planes has a price, and satellites cannot be matched as well.** 0.16 degrees of inclination cost 7.5 km,
  and 10 degrees cost 400. At such a pair of heights the satellites run past each other, by 8.8 and by 432 degrees a
  day. The only circular orbits that keep step with a shell in planes *and* satellites are those of the shell itself
  (section 7).
- **Shells that are not a pair** turned against each other by up to 6.6 degrees a day, as J2 predicts to better than
  1 %.
- **A single place gains little from a repeating track**: with the best inclination, at most 8.4 % more time in view per
  satellite, and a region as wide as the distance between two tracks (24 to 30 degrees of longitude) gains none (section
  8).
- **On average, every longitude of a latitude is served alike.** The satellites in view, averaged over 28 days, differed
  by 0.7 % at most between longitudes for the full shells, and by a factor of four between latitudes. That is calculated
  from the real orbits. It follows from the turning of the Earth under any orbit whose track does not repeat, so it
  confirms the arithmetic; it is not evidence that a design for a band is the best one.

A sentence that the numbers below carry: *"Within a shell, the planes, and the satellites that stay on station, hold
their relative positions to hundredths of a degree for months. Two shells of different inclination can be given heights
at which their planes turn alike, but then their satellites slip past each other by degrees per day; no two circular
orbits of different height and inclination keep step in both. Because the Earth turns under them, a shell whose ground
track does not repeat serves all longitudes of a latitude alike, on average over weeks."* A sentence that they do
**not** carry: "shells of different height or inclination always drift apart".

## 1. What are real constellations?

**Shells of one inclination, and nearly always one height; OneWeb is the exception.** Supports the argument, with an
exception that matters.

On 31 December 2026 and 1 January 2027 (`shells_today.csv`), counting a satellite as in a shell if it is within 1 km and
0.05 degrees at that moment:

| Constellation | Satellites | Shells |
|---|---|---|
| Starlink | 11 150 | 463 km 53.16° (3450), 485 km 43° (3140), 462.5 km 97.29° (1458), 472.5 km 70° (831); smaller groups at 354, 355.5 and 471 km (830); 1441 elsewhere |
| OneWeb | 683 | twelve, from 1175 to 1219 km, 87.9°, one orbital plane each (637); 46 elsewhere |
| Kuiper, being built | 451 | 630 km 51.9° (385); a group at 452 km (25); 41 elsewhere |
| Iridium | 80 | 774.6 km 86.4° (67: six planes of 11 and one spare); 13 elsewhere |
| Qianfan, being built | 275 | 1065.5 km 89° (215); 60 elsewhere |
| Hulianwang, being built | 266 | 1150 km 50° (170), 1165 km 86.5° (60); 36 elsewhere |

- **One height** means tens of metres: in each of the shells with more than 300 satellites that is not a group on its
  way, 90 % are within 60 m of its height.
- **Never all satellites.** An eighth of Starlink is not in any shell: being raised, lowered, moved, or spare. The
  groups at 354 and 355.5 km are probably on their way too; one day of data cannot tell.
- **Planes.** On 2 May 2024 the 72 planes at 547.4 km were 4.998 to 5.003 degrees apart, and those at 540.0 km 4.86 to
  5.14. Iridium's are 31.5 to 31.6 degrees apart, and 22 degrees where the first and the last plane meet head-on, as a
  Walker Star has it. The new large Starlink shells are not even: at 463 km the planes are 1.6 to 6.6 degrees apart.
- **Shells change.** Of the six Starlink shells of 2024, none is at its height today. In the year measured here the
  shell at 547.4 km went from 1095 to 855 satellites on station.
- **OneWeb**'s twelve heights are 4 km apart, and the inclinations between 87.89 and 87.93 degrees. Planes that are
  neighbours around the equator are not neighbours in height: they differ by 20 to 24 km, but for one pair.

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

"Stayed" are the satellites on station on at least 90 % of the days. The changes use the satellites that were on station
on 2 May 2024, each on the days on which it still was: every satellite is compared with its own node of that day, so a
plane does not seem to move when some of its satellites leave. Satellites that came later have no first day to compare
with and do not count. The nodes within one plane spread over some tenths of a degree, and up to 2.4 in the shells of 43
degrees: far more than the planes moved. The turning rate uses every satellite on station.

Between 3 and 20 May 2024 no distance in any of these shells had changed by more than 0.011 degrees, so the storm left
no mark on the planes.

**The axes move as well.** Nodes are counted on the Earth's equator, which itself tilts by 0.0056 degrees a year. That
shifts the nodes of a shell unequally, and if planes stood still it would add up to as much as the smaller changes in
the table. They do not stand still: J2 carries a plane around the equator, in 80 days at 540 km, and the shift turns
around with it. What is left is at most 0.0007 degrees between any two planes of these shells, and 0.00003 between
neighbours 5 degrees apart (`largest_node_shift_by_axes_deg`; a step-by-step calculation gives the same). So nothing was
corrected.

Iridium's distances change steadily, and five times as much as any of Starlink's. The Moon and the Sun pull planes that
stand differently in different ways; whether that is the reason was not examined.

## 3. Within a plane, do the satellites keep their places?

**Those that stay on station do, to a few hundredths of a degree, because they are pushed.** In the storm the middle
satellite was off by up to 0.15 degrees, and 95 % of them stayed within 0.5. Supports the argument, with two conditions:
a quarter of some shells left within the year, and without pushes the places are lost.

![How far satellites moved along their orbits against the others of their shell or group, from May 2024 to March 2025, on a logarithmic scale](../data/real_constellations/figures/real_places.png)

| Shell | Usual middle | Usual 95 % | Worst middle, 11 to 15 May | Worst 95 %, 11 to 15 May | Of the first day's satellites, in place at the end |
|---|---|---|---|---|---|
| Starlink 540.0 km | 0.023° | 0.10° | 0.084° | 0.46° | 1388 of 1439 (96 %) |
| Starlink 547.4 km | 0.039° | 0.13° | 0.056° | 0.21° | 831 of 1095 (76 %) |
| Starlink 561.0 km | 0.023° | 0.12° | 0.072° | 0.25° | 1207 of 1329 (91 %) |
| Starlink 570.0 km | 0.021° | 0.15° | 0.075° | 0.31° | 291 of 380 (77 %) |
| Starlink 560.0 km | 0.017° | 0.11° | 0.053° | 0.16° | 187 of 228 (82 %) |
| Starlink 490.0 km | 0.048° | 0.16° | 0.152° | 0.44° | 112 of 162 (69 %) |
| Iridium 774.6 km | 0.020° | 0.08° | 0.036° | 0.14° | 67 of 68 (99 %) |

Distances are from the place on 2 May 2024, against the middle satellite of the shell ("usual" is the middle of the days
from June 2024). They are of satellites that were on station on that first day and on the day itself. "In place at the
end" are those on station on 30 March 2025 and within one degree of their place. Most of the others had left the shell,
and 1 to 8 % of those still in it had been given another place.

**How good is 0.02 degrees?** It is 2.4 km along the orbit, which is also the usual error of public orbits. So the
satellites may be better in place than this. Or worse: the sets for Starlink may come from the operator's own plan of
the orbit and not from observations alone, and a plan looks smoother than a satellite flies. Published work argues that
they do; this data cannot decide it. It matters for the 0.02 degrees and for the days of the storm. It does not matter
for what adds up over eleven months (the planes, the slip between shells, the heights), because a plan covers days and
the next one begins where the satellite is.

In step for eleven months means that the average heights of the satellites were equal to about 10 cm: a satellite 1 km
higher falls 1.18 degrees behind per day.

- **The planes keep their phasing**, which is what makes a Walker pattern. The middle satellite of each plane, against
  the whole shell, from `shells_year.csv`:

| Shell | Farthest plane on 30 March 2025 | On any day (the storm, but for Iridium) | Largest growth from the first to the last month |
|---|---|---|---|
| Starlink 540.0 km | 0.034° | 0.25° | 0.018° |
| Starlink 547.4 km | 0.079° | 0.17° | 0.036° |
| Starlink 561.0 km | 0.017° | 0.13° | 0.014° |
| Starlink 570.0 km | 0.023° | 0.26° | 0.016° |
| Starlink 560.0 km | 0.013° | 0.13° | 0.010° |
| Starlink 490.0 km | 0.045° | 0.22° | 0.026° |
| Iridium 774.6 km | 0.039° | 0.12° | 0.025° |

- **Operators do move satellites.** In four of OneWeb's twelve planes about half of the satellites or more moved by over
  2 degrees.
- **Without pushes it fails.** 28 Flock satellites, all alike, without an engine and released together, were 19 degrees
  from their places after 30 days (the middle one), 65 after three months, and more than a whole turn after eleven. (The
  group had 31. Three that fell by more than a kilometre a day late in their fall are left out by the rule for "not
  pushed".) Most of that comes from heights that differed by 2.4 km from the start, not from the Sun.

So "satellites of one shell do not drift out of phase" is true of satellites that are held. It is not a property of the
orbit alone.

## 4. Between shells, do the planes drift against each other?

**They do, as fast as J2 predicts, unless height and inclination are chosen as a pair. One pair of Starlink shells
was.** This goes against the argument as it was stated.

![How far the planes of three Starlink shells turned against those of a fourth, measured and predicted](../data/real_constellations/figures/real_planes.png)

Seen from the shell at 539.97 km and 53.217° (`shell_pairs.csv` has all pairs):

| Second shell | Planes turn, measured | Predicted from J2 | In 332 days | Satellites run ahead along the orbit |
|---|---|---|---|---|
| 547.44 km, 53.054° | 0.00003°/day | -0.0001 | **0.01°** | -8.75°/day |
| 561.0 km, 43° | -0.9445 | -0.9358 | -314° | -19.4 |
| 570.0 km, 70° | 1.9679 | 1.9636 | 653° | -42.3 |
| 560.0 km, 97.66° | 5.4749 | 5.4780 | 1818° | -33.6 |
| 490.0 km, 43° | -1.1439 | -1.1349 | -380° | 64.9 |

- **The matched pair.** A plane of 53.217° turns as fast as one of 53.054° at 547.44 km if it is at 539.9 km. The
  satellites flew at 539.97 km. (The third decimal of the inclination counts: 53.22 and 53.05 give 539.6.) Both shells
  have 72 planes, and those of the one stood in the middle between those of the other, 2.5 of 5 degrees east of them, at
  the start and at the end. That is how one would do it on purpose. What the operator intended is not in this data. The
  pair is also an unusual one: its inclinations differ by 0.16 degrees only, and no larger difference was matched by
  anybody here.
- **OneWeb's planes** moved against each other by at most 0.52° in 332 days, though the lowest and the highest are 44 km
  apart. Two things keep this small. Near the poles J2 turns planes slowly: with one common inclination they would have
  drifted by 1.34°. And the lower a plane, the steeper it stands, from 87.932° at 1174.9 km to 87.898° at 1218.8
  (correlation -0.85), which is nearly what matching asks for (87.890° at the top). With the real inclinations J2 gives
  0.69°. Whether they were chosen for this, the data does not say.
- **Places are another matter.** In every pair the satellites of one shell run ahead of the other's by degrees per day:
  8.75 between the matched Starlink shells, 3.7 between OneWeb planes of neighbouring heights. So two matched shells
  keep the picture of their planes, but not that of their satellites. Coverage that needs both has to hold for every
  position of the one against the other.

## 5. Drag and the Sun: how much is common to a shell?

**Alike satellites at one height fall mostly together, but not exactly; and those of a held shell show the Sun only as a
few days of disorder.** Supports the argument in part.

![Solar activity, the height of a held Starlink shell, and the daily loss of height of satellites without an engine, May 2024](../data/real_constellations/figures/real_storm.png)

Drag cannot be seen in a shell that is pushed all the time. It shows in satellites that nobody pushes
(`left_alone_days.csv`):

| | 28 Flock, 505 km, no engine | 21 Starlink, 504 to 551 km, not pushed |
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
  of four. They flew at different heights, between 500 and 552 km, and at 1.24 times per 10 km that alone can make a
  factor of 2.7. With a trend over height taken out, a factor of 2.4 is left; they may tumble or hold their panels
  differently. So drag is alike for satellites of a shell only as far as they fly alike.
- **Held shells in the storm.** Around 11 and 12 May the satellites at 540 km spread over 450 m in height, in place of
  the usual 77 (90 % of them), and on 13 May the middle one was 107 m *above* the shell. That fits how a lost place is
  won back: whoever has run ahead has to fly higher for a while. By 22 May the spread was usual again.
- **How often satellites are pushed cannot be told for Starlink.** Against the middle satellite of its shell, one rises
  by over 20 m within a day every 3 to 6 days. But it falls by as much just as often (540 km: every 5.6 and every 5.3
  days), and much of it is undone on the next day. So these are small corrections both ways, or the uncertainty of
  single days. That they are pushed is certain: they stayed within a kilometre of one height for eleven months, while
  their sisters that nobody pushes lost 169 m on a quiet day. Iridium's are pushes: a rise every 47 days, a fall every
  300.

## 6. Is the coverage of a real shell zonal?

**Yes. At one latitude every longitude sees the same, in all shells but one to 4 %.** Supports the argument; two
Starlink shells come close to an exception.

![Mean number of satellites of one Starlink shell in view, against longitude at six latitudes, and against latitude](../data/real_constellations/figures/real_zonal.png)

Mean number of satellites in view over 28 days from 1 May 2024. This is **calculated**, by flying the real orbits of
every day with SGP4, and not observed (`seen.csv`). It had to come out like this: under any orbit whose track does not
repeat the Earth turns evenly. The table gives the difference between the best and the worst longitude, at the worst of
the latitudes looked at.

| Shell | Turns per day | After a day, a track is next to an old one by | Widest gap between crossings after 28 days | Longitudes differ, 1 day | 28 days |
|---|---|---|---|---|---|
| Starlink 540.0 km | 14.870 | 3.1° | 1.4° | 1.6 % | 0.2 % |
| Starlink 561.0 km | 14.779 | 5.4° | 2.3° | 2.8 % | 0.3 % |
| Starlink 547.4 km | 14.847 | 3.7° | 1.8° | 3.9 % | 0.3 % |
| Starlink 570.0 km | 14.835 | 4.0° | 3.5° | 5.8 % | 0.7 % |
| Starlink 560.0 km, 97.66° | **15.003** | 0.08° | 22° | 6.7 % | 3.6 % |
| Starlink 490.0 km, 43° | **15.001** | 0.03° | 23° | 14 % | 11 % |
| Iridium 774.6 km | 14.277 | 7.0° | 1.5° | 2.3 % | 0.6 % |

**The mean is not coverage.** A constellation is designed for its worst moment. The *smallest* number in view within the
28 days, looked at once a minute, was also nearly the same at all longitudes: 10 or 11 at 50 degrees of latitude under
the shell at 540.0 km, 4 to 6 under the one at 547.4 km, 7 to 9 at 40 degrees under the one at 561.0 km. Nor does any of
this show that a design for a band is the best for one region. No constellation in the data was built for one region;
section 8 calculates what that could gain.

"Turns per day" counts while the Earth turns once under the plane. A whole number would mean that the track repeats.

- **Most tracks sweep.** After 28 days no stretch of the equator wider than 1.4 to 3.5 degrees is left without a
  crossing of each satellite. OneWeb makes 13.05 to 13.17 turns, its widest gaps are 1.1 to 4.2 degrees.
- **Two nearly repeat every day.** At 490 km the tracks came back 0.03 degrees beside those of the day before, which
  adds up to 9 degrees in the eleven months, of the 24 between tracks. At 560 km it was 0.08 degrees a day, and 26 in
  the eleven months: more than a whole distance, so that track repeated for weeks and not for the year. By chance a
  shell comes as near as 0.08 degrees in 1 of 150 cases, and two of six did. That says little: the 0.08 was chosen after
  seeing the data, and 560 km is a round number that may have been filed for other reasons.
- **Even so, no region had the shell to itself.** The satellites at 490 km were spread over many tracks, and the
  longitudes still differ by 11 % at most at the equator, and by 4 % at the middle latitude.

For these two shells the same numbers were calculated in another way, from nothing but the longitudes at which each
satellite crossed the equator (`seen_from_tracks.csv`, with the formula of section 8). The pattern over the longitudes
agrees: at the equator it differs by 11.2 % under the shell at 490 km, where SGP4 gives 11.4. The mean is 1 to 4 %
higher, and 16 % at the very edge of what the shell reaches (50 degrees), probably because SGP4's satellites fly some
kilometres lower there than their mean height.

## 7. What would synchronising take?

**For planes, a pair of height and inclination. For places, the same height, to metres. For a ground track, one certain
height, to tens of metres. Operators already hold heights better than that.** So the last does not support "impossible".
What is impossible is planes and places at once, in two shells that differ.

Calculated for the shell at 547.4 km and 53.05° (`synchronising.csv`), next to what was measured:

| Holding | to | needs | Measured |
|---|---|---|---|
| planes of 53.217° beside those of 53.054° | nothing, by J2 alone | a height of 539.9 km | flown, at 539.97 km: 0.01° in 332 days |
| planes of 43° | nothing, by J2 alone | 947 km | not flown: 561 and 490 km, -0.94 and -1.14° per day |
| planes of 70° or 97.66° | nothing | no such height (inside the Earth; turns the other way) | +1.97 and +5.47° per day |
| planes of two matched shells | 1° in a year | mean height right to 1.2 km, inclination to 0.026° | 90 % of the satellites within 90 m |
| satellites beside others 7.5 km higher | | impossible: 8.80° per day | 8.75° per day |
| satellites at their places | 0.1° in 30 days | mean height right to 2.8 m | 0.02 to 0.05° after 332 days, so about 0.1 m |
| a repeating ground track | 1° in 30 days, or in a year | mean height right to 440 m, or 36 m | not held by any shell here |
| alike satellites that lose 60 m per day, to a plan | 1° | a push within 5 days | pushed, but how often is not visible |
| the same, 10 % unlike, to each other | 1° | a push within 17 days | |

**What the calculation is good to.** It has J2 alone. Between shells of 53 and 43 degrees it misses the measured drift
by 0.009 degrees a day, 3 degrees a year. So a height such as 947 km is where to begin; to hold the planes for years it
has to be corrected by what is measured. The matched pair is free of this, because its inclinations are nearly the same.

Which height: all heights on this page are mean heights, as published orbits count them, and it is the mean height that
has to be right to 36 m. The designs of `docs/regional_designs.md` have the height of the circle on which this program puts a
satellite. For the same track the mean height is up to 7 km greater near the equator, equal at 54.7 degrees of
inclination, and 3 km less over the poles (`src/walkersim/geometry/repeating_track.py`).

The height at a moment scatters by tens of metres, and by hundreds in a storm. What counts for a place or a track is the
average over weeks, and that is far better, because every satellite is steered back to its place. The same steering,
towards a fixed plan and not only towards each other, would hold a repeating track.

### What matching costs

For a second shell beside the one at 547.44 km and 53.054° (`matching_planes.csv`, which also has shells at 1000 and
1199 km):

| Inclination of the second | Height at which its planes turn alike | Its satellites run ahead there | Height at which its satellites keep beside | Its planes drift there |
|---|---|---|---|---|
| 53.217° | 539.9 km (-7.5) | 8.8° per day | 547.4 km | 0.017° per day |
| 54.054° (1° more) | 500.8 km (-47) | 55° | 547.0 km | 0.104° |
| 52.054° (1° less) | 592.7 km (+45) | -52° | 547.9 km | -0.103° |
| 48.054° (5° less) | 760.9 km (+213) | -239° | 549.6 km | -0.50° |
| 43.054° (10° less) | 944.9 km (+398) | -432° | 551.8 km | -0.96° |
| 63.054° (10° more) | 10 km: none that can fly | | 543.5 km | 1.10° |

The price grows with the steepness: at 1000 km and 75 degrees, one degree costs 134 to 141 km, and near the poles more
still.

### Can two shells keep both their planes and their satellites together?

**Not two circular orbits that differ, as long as "together" means side by side.** These are two conditions, equal
turning of the planes and equal time from one northward crossing of the equator to the next, for two unknowns, height
and inclination. The second condition nearly fixes the height: whatever the inclination, it stays within a range of
26 km (for shells between 300 and 2000 km). Along these heights the turning of the planes grows with the inclination
without exception, from fastest westward at 0 degrees to fastest eastward at 180. So it has each value once, and the one
solution is the shell itself. This holds for all inclinations, retrograde ones too, and at all heights of low orbits.
The shell at 180 degrees minus the inclination keeps its satellites in time, but its planes turn the other way. Terms
beyond J2 change the heights by some kilometres; they are a thousandth of J2, too small to make a second solution.

Three things that this does not rule out:

- **Meeting again after whole turns.** One shell can make 14 turns while the other makes 15, with planes that turn
  alike. There is one such partner for each pair of numbers (`shells_in_step.csv`). For 547 km and 53.05 degrees it is
  at 877 km and 45.0 degrees for 14 to 15, and at 1119 km and 37.5 degrees for 8 to 9. With 14 to 15 the two together
  repeat after about a day. Within each cycle the satellites of one still pass through every position against those of
  the other, but always at the same place of the orbit, so a joint design would have less to cover than every
  combination. Whether that saves satellites was not examined.
- **Drift that is allowed.** With 0.16 degrees between the inclinations, satellites can stay beside each other while
  their planes drift by 0.017 degrees a day, half a degree a month.
- **Ellipses** have one more unknown. At equal size, an ellipse turns its plane faster by 1 / (1 - e²)². But one degree
  of inclination would take e = 0.11, which is 750 km down and up, and at 547 km that hits the ground.

## 8. What could a region gain from ground tracks that repeat?

**A single place gains little time, 8.4 % at most. A region as wide as the distance between tracks gains none. But that
is not the same as satellites saved, and for a region with many latitudes the limit is too weak to decide.** This is
calculated, not measured (`repeating_tracks.csv`, `one_region.csv`).

![Minutes per day for which one satellite is in view, against longitude, and the gain of the best longitude, against latitude](../data/real_constellations/figures/repeating_tracks.png)

One satellite whose track repeats is in view of some longitudes for longer than of others, every day again. On a track
that does not repeat it gives every longitude the mean. The gain is the one over the other, each at the inclination that
is best for it, the largest at any latitude from 0 to 85 degrees:

| Track | Heights | Minimum elevation 10° | 20° | 30° |
|---|---|---|---|---|
| repeats after 1 day (12 to 15 turns) | 480 to 1660 km | 5.4 % | 7.4 % | 8.4 % |
| after 2 days (27 or 29 turns) | 640 to 1050 km | 1.7 % | 2.2 % | 3.1 % |
| after 3 days (41 or 43 turns) | 700 to 990 km | 1.0 % | 1.3 % | 1.5 % |

- **Where.** Nothing within 5 degrees of the equator, where the best orbit is over the equator and every longitude sees
  it alike; most in the middle latitudes; nothing at 85 degrees, where the tracks meet.
- **Why so little.** At 55 degrees of latitude, neighbouring tracks are 14 to 17 degrees apart, measured as an angle at
  the centre of the Earth, and the strip that a satellite sees is 13 to 57 degrees wide. So the strips of neighbouring
  turns touch or overlap, and no longitude is left out.
- **A bad inclination gains more and is still worse.** Of a satellite at 499 km and 53 degrees, the best longitude of
  the equator sees it for 0.5 % of the time and the mean longitude for 0.26 % (at 30 degrees of elevation). If it flew
  over the equator, every longitude there would see it for 3.5 %.
- **Width.** Everything repeats from track to track, 24 to 30 degrees of longitude. A region that wide has every
  longitude once, so its mean gain is nothing. One half as wide gains 6.2 % at most.

**What follows for the number of satellites.** If no satellite is in view of a place for more than a share s of the
time, a place that always has one needs at least 1 / s of them, however they are arranged. So this is a number that no
design for the place can go below (1 % is taken off for the steps of the calculation). The fewest satellites that cover
the same latitudes all around the Earth are known from the search of this program, with proof. At a minimum elevation of
20 degrees:

| Turns per day, height | One place at 55° | Denmark (54.6° to 57.8°, 7° wide) | Greenland (59.8° to 83.6°, 62° wide) |
|---|---|---|---|
| 15, about 510 km | 59 or more; the band takes 72 | 60; 78 | 58; 131 |
| 14, about 840 km | 34; 42 | 34; 44 | 33; 58 |
| 13, about 1220 km | 23; 29 | 24; 30 | 23; 33 |
| 12, about 1640 km | 17; 22 | 18; 22 | 17; 22 |

- **For one place, or Denmark,** a design of its own can save at most 18 to 23 %. Of that, 4 to 5 % is the longer time
  in view. The rest is overlap: a band has satellites in view twice here and there, and a design that had none of it
  would have to hand over from one satellite to the next without a second in common.
- **For Greenland** the limit says 23 to 56 %, and that is not a promise. The region is wider than the distance between
  tracks, so there is no longer time in view to gain. But the limit looks at one latitude at a time, and that is weak
  for 24 degrees of them.

**What this is not.** It is a limit, not a design: nothing here says that 59 satellites do cover a place. The ratio of
the times in view is not a limit on the ratio of satellites either, because both designs also have overlap. It is for
circular, prograde orbits that all make the same number of turns, one satellite in view at all times, and bands served
by Walker constellations. Long ellipses, which hang over one region for hours (Molniya, Tundra), are another matter, and
so is a service for some hours of the day only. Whether a region can really be served with fewer is a question for a
search.

**How it was checked.** Against SGP4 and this program's coverage simulation for one satellite at 838 km and 60 degrees:
the mean time in view agrees to 3 %, and its pattern over the longitudes to 2 % (5 % at 70 degrees). Against positions
followed all along the track: to 0.0005 of the time. Against the real shell at 490 km: section 6. The answers for the
bands are asked again in a test.

## How it was measured

- **Element sets.** A public orbit ("two-line element set") is a fit to what is known of a satellite, averaged over the
  variation within each turn. For most satellites that is observations. For Starlink it may be the operator's own plan
  (section 3). Its mean motion is converted to a height as SGP4 does it. Only such mean heights are compared here, never
  positions; the real radius varies by some 10 km within a turn.
- **Same moment.** For the year, every satellite is brought to each midnight UTC from its sets before and after. If
  these are more than 5.5 days apart, nothing is said about it in between. For today's table it is brought from its
  latest set to the middle moment of all sets of its constellation (31 December or 1 January); one satellite had no set
  of the last 5.5 days.
- **On station** in the year: within 1 km and 0.05 degrees of the shell, on that day and on every known day from a week
  before to a week after. Today's table has one moment only, so a satellite that is passing through counts there.
  Everybody else is left out. This makes shells look better than constellations: a satellite that fails and sinks leaves
  the count. Section 3 says how many did.
- **Planes** are satellites whose nodes follow each other without a gap of over 1 degree. Fewer than three are strays
  and do not count. Nothing is said about the phasing of a plane on a day on which less than half of its satellites are
  known.
- **Place**: the angle along the orbit, less what the middle satellite of the shell moved. It shows whether the parts
  stay together, not whether the whole runs ahead of a plan.
- **Shells of the year**: those of 2 May 2024 in which at least 100 (Starlink) or 40 satellites stayed on station on
  90 % of the days. Shells that were filled later are not in the tables of the year.
- **Not pushed**: lower after every seven days, by no more than 1 km per day, with at least 30 such weeks known; for
  Starlink only while above 500 km. The Flock group are those that were between 504 and 509 km on 2 May 2024. That they
  have no push is concluded from this. That their loss is drag shows in its rising with the storm; a small steady thrust
  cannot be excluded.
- **Pushes were not removed.** Heights and places are as flown, steps included.
- The measures were tested on made-up shells flown with SGP4 and drag, with known drifts, pushes, and missing satellites
  (`tests/orbit_history/`). The limits above (1 km, a week, 20 m) were chosen after a first look at the heights in the
  data, the questions before it.

## What it cannot say

- **No causes or intentions**, only motion.
- **Little about single days.** Most satellites have one set per day, and during the storm the fits themselves were
  probably worse. Peaks of 11 to 13 May are uncertain by more than usual; how much was not determined.
- **Views are calculated for round orbits** from each day's mean orbits, for minimum elevations of 25° (Starlink) and
  10° (Iridium). Whether a satellite was switched on is not known.
- **One solar cycle's peak.** In quiet years drag is much weaker, and everything about pushes would look easier.

## The data

| Source | What was used |
|---|---|
| CelesTrak, `gp.php?GROUP=...&FORMAT=csv`, read on 1 January 2027 | the orbits of six constellations, 2 MB |
| CelesTrak, `SW-All.csv`, read on 1 January 2027 | observed F10.7 and daily mean Ap, 1 May 2024 to 29 March 2025 |
| "SpaceTrack-TimeSeries", Figshare 29067764 (arXiv 2506.13034) | 336 files with element sets, 0.6 of its 10.5 GB |

**Not the two-line format for today's orbits.** It holds catalogue numbers of five digits, and they ran out in 2026.
CelesTrak leaves out newer satellites there without a word: 873 of the 12 905 of these six constellations, everything
launched since about the middle of 2026. The year 2024 to 2025 is not affected.

The Figshare archive has files for 329 days from 28 April 2024 to 31 March 2025, with one element set for nearly every
object in the catalogue, more than its description says; seven of the days have a second file. So OneWeb, Iridium and
Flock could be measured too. Nine days are missing (14 and 29 July, 24, 30 and 31 August, 1 and 27 September, 17 and 25
October 2024), and some files are a third smaller than others. Predictions for later days, which are in the files too,
were left out. The other 9.9 GB are positions of Starlink satellites every few minutes, which were not read.

Neither the archive nor Space-Track, where its sets come from, allows passing the sets on, so they are not in the
repository. To measure again:

```bash
python3 tools/fetch_orbit_history.py all runs/orbit_history     # downloads 0.6 GB, 1.6 GB on disk
uv run walkersim real-constellations runs/orbit_history --output data/real_constellations     # five minutes
for name in real-storm real-places real-planes real-zonal repeating-tracks; do
    uv run walkersim figure $name --output data/real_constellations/figures
done
```

The calculated tables alone need nothing downloaded: `--only calculated`. Today's orbits change by the day, so
`shells_today.csv` will differ. `data/real_constellations/README.md` describes the tables.
