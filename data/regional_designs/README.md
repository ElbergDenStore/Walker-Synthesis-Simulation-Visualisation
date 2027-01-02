# Constellations for one region on a repeating ground track

Tables behind `docs/regional_designs.md`, which has the results. This page says how to read a table and fly a design,
what is proven and how, what was checked, and how to make the tables again.

The lines above each table name the version of the program that wrote its last row. `cases.csv`, `places.csv`,
`outlines.csv`, `savings.csv`, `smallest_of_track.csv` and the two files of irregular satellites say "with uncommitted
changes". They take one to five hours each and were not made again only for that. Rows that were made again, 30 of
`cases.csv`, `places.csv` and `widths.csv`, five of `outlines.csv` and two of `savings.csv`, came out the same. What
changed between versions was how fast the program finds its answer, and which of several designs of one size it gives.

| File | One row is |
|---|---|
| `cases.csv` | one of nine regions as a box, on one of six tracks, for a minimum elevation of 20 or 25 degrees |
| `places.csv` | the same for a single place at 0 to 80 degrees of latitude, 20 degrees |
| `widths.csv` | the same for a piece of the parallel of 30 degrees, from 0 to 28 degrees wide |
| `outlines.csv` | the same for a region by its outline, a stack of strips of latitude |
| `savings.csv` | a design of `cases.csv`, `places.csv` or `outlines.csv` (the column `table`) that saves satellites, and what that is worth |
| `smallest_of_track.csv` | a row of the first four tables: the smallest Walker Delta that serves its region from its track, over all inclinations from 0 to 180 degrees |
| `edges.csv` | the band's minimum at the height of a row of `outlines.csv`, for its latitudes and for fewer of them |
| `gap_latitudes.csv` | a strip of a design of `outlines.csv` that saves satellites: its margin there |
| `kinds.csv` | a design of `cases.csv` or `outlines.csv` that saves satellites: where its gaps are |
| `steps.csv` | the band's minimum at one height about that of such a design, for two designs |
| `cases_irregular.csv`, `places_irregular.csv` | a satellite of an irregular design: where its plane crosses the equator northward, counted from Greenwich, and its place along the orbit from there, both at the same moment |
| `outline_widths.csv` | a country at one latitude: how wide it is there from its westernmost to its easternmost land (`west_to_east_deg`), and how much of that is land (`land_deg`) |
| `fewer_planes.csv` | a design for the whole band with the fewest satellites for its number of planes or fewer, for four of the rows above |
| `figures/` | the figures, each with a JSON file that says how it was made |

## Flying a design from its row

A design is the Walker Delta T / P / F of the column `walker`: T satellites in P planes of S = T / P. At the start, t = 0,
the longitudes are those of the Earth, to the east of Greenwich:

- plane p (0 to P - 1) crosses the equator northward at `first_node_deg` + 360 p / P;
- its satellite s (0 to S - 1) is at the argument of latitude 360 s / S + 360 F p / T, counted along the orbit from that
  crossing. So the first satellite of the first plane is over the equator at `first_node_deg`, flying north.

Then every satellite moves along its circle by q degrees, and in the same time every node moves west over the Earth by
q D / R degrees, on the track R / D of the column `track`. The height follows from `track` and `inclination_deg`
(`RepeatingTrack.orbit_height_m` in `src/walkersim/geometry/repeating_track.py`); the tables have it rounded to 0.1 km, which
is too coarse for the smallest margins. In Python, `design_of(row)` of `walkersim.synthesis.regional.tables` gives the
design, and its `orbits` the orbit of every satellite.

This holds for every table with the columns `track`, `walker`, `inclination_deg` and `first_node_deg`, so for
`smallest_of_track.csv` too.

**Where the regions are.** In degrees, south and west negative:

| Region of `cases.csv` | Latitudes | Longitudes |
|---|---|---|
| Greenland | 59.8 to 83.6 | -72.9 to -11.3 |
| Nordic countries to the Pole | 54.6 to 90 | -72.9 to 33.7 |
| The paper's region | 54.5833 to 83.6667 | -73.1667 to 33.5 |
| New Zealand | -52.6 to -34.4 | 165.8 to 178.6 |
| Denmark | 54.6 to 57.8 | 8 to 15.2 |
| Uganda | -1.5 to 4.3 | 29.5 to 35.1 |
| Indonesia | -11 to 6 | 95.1 to 141.1 |
| One place at 55° north | 55 to 55 | 10 to 10 |
| One place at 35° north | 35 to 35 | 10 to 10 |

A place of `places.csv` lies at 10° east, and a piece of a parallel in `widths.csv` begins there and goes `width_deg` to
the east. An outline is the strips of its region in `src/walkersim/synthesis/regional/outline_strips.csv`, each with
`south_deg`, `north_deg`, `west_deg` and `east_deg`. Every place of the region, its edges included, must always have a
satellite at `min_elevation_deg` or higher above the plane that touches the WGS84 ellipsoid there.

## Columns

Of `cases.csv`, `places.csv`, `widths.csv` and `outlines.csv`:

- `track`: turns of the satellite / days after which it repeats its ground track.
- `orbit_height_km`: the height of the design. It is that of the circle on which the program puts the satellite; the
  mean height of published orbits is up to 7 km greater or 3 km less for the same track.
- `band_sats`: the minimum for the whole band of latitudes at that height, of Walker Deltas and of polar Walker Stars with
  a shift of half a satellite spacing. `band_is_proven`: whether every smaller layout for the band was decided at that
  height. `num_heights_undecided`: at how many heights of this track a smaller layout for the band was too close to call.
- `regional_sats`: satellites of the design in this row. If that is fewer than `band_sats`, it is a regional Walker
  Delta on `num_tracks` different tracks, looked for at all inclinations from 0 to 180 degrees. If not, it is the band's
  own design for an inclination up to 90 degrees; above 90 the same track lies higher and can have a smaller design
  (`smallest_of_track.csv`). `saved_sats` is the difference, and `saved_pct` the same in percent of `band_sats`.
- `kind`: "delta" or "star", of the design in this row. `walker`: satellites / planes / phasing.
- `on_track`: whether the design serves the region from the track. "no, a Star" and "no, a gap" serve it only on a track
  that does not repeat, and `num_tracks` and `first_node_deg` are then empty. "undecided": the check gave up.
- `margin_deg`: by what angle every footprint could shrink; empty where it is not known.
- `lower_bound`: fewer satellites are never enough on this track at this height or below; `lower_bound_of_track`: at any
  height of this track.
- `walkers_save_at_most`: no Walker Delta on this track, at any inclination, has more satellites fewer than the band at its
  own height. `num_undecided_layouts`: how many smaller layouts for the region were too close to call in some range of
  inclinations. They may exist, in spite of `walkers_save_at_most`.
- `can_spare_a_satellite`: whether the region can do without one satellite of the design. Not in `outlines.csv`.
- `irregular_...`: the smallest irregular design found, with the height and the band's minimum there. It is proven to
  cover, and not proven to be the smallest. Empty where none was looked for. These columns and the two files of
  satellites were made with commit 1d08cd8. A later version breaks ties in another way and can find other designs. Those
  for New Zealand were made for a box that began 0.1 degrees further east, and checked again for this one: they cover it.

Only in `outlines.csv`: `width_deg` is from the westernmost to the easternmost land of all strips, `narrowest_deg` the width
of the narrowest strip, and `wide_from_deg` to `wide_to_deg` the latitudes in which every strip is as wide as the distance
between crossings of the track. `band_sats_of_wide` is the band's minimum for these latitudes at the height of the row.

Of `savings.csv`:

- `band_sats_1_km_higher`, `band_sats_5_km_higher`: the band's minimum so much above the design. It can fall by several
  satellites within a few hundred metres.
- `band_as_few_at_km`, `km_higher`: where the band needs no more than the regional design, to 1 km.
- `height_above_90_deg_km`, `band_sats_above_90_deg`: the height that the track has for the inclination above 90 degrees
  at which the lower bound is smallest, and the band's minimum there.
- `sgp4_spare_deg_day_0`, `..._day_30`: by how much the lowest elevation found is above the limit when the design is flown
  with SGP4, on the first day and a month later; negative if there is a gap. `..._mirrored`: on the first day, for design
  and region at the opposite latitudes. They are the lowest that was found, so the true ones can be a little lower.

Of `smallest_of_track.csv`:

- `smallest_sats`, `walker`, `inclination_deg`, `first_node_deg`, `orbit_height_km`: the design. It is proven to cover.
- `status`: "proven smallest" if no Walker Delta on the track serves the region with fewer, at any inclination. "smallest
  found" if a smaller layout may have been too close to call. `at_least`: no fewer are enough; empty where not known.
- `serves_whole_band`: whether the design also covers all longitudes of its latitudes.
- `band_sats`: the band's minimum at the height of the design. It can be smaller than `smallest_sats`, because its
  inclination is another one, whose own track lies lower. `star_sats_at_90_deg`: the smallest half-stagger polar Star at the
  height at which the track repeats for 90 degrees.

Of `kinds.csv`:

- `gaps`: "at an end": only at the southern or northern end of the latitudes, or both, and more than half of them have
  no gap at any longitude. "in the middle": also between latitudes without. "at most latitudes": the rest.
  `gap_latitudes_deg`: these latitudes, each range as south:north, in steps of 0.1°.
- `covered_from_deg`, `covered_to_deg`: the longest range without a gap. `band_sats_of_covered`: the band's minimum for
  just that range at the height of the design, and `is_proven` whether every smaller layout was decided.

Of the others: in `edges.csv`, `south_deg` and `north_deg` are the latitudes for which `band_sats` is the minimum, and
`is_proven` says whether every smaller layout was decided. In `gap_latitudes.csv` they are those of the strip,
`width_deg` is its width in longitude, `margin_deg` the proven lowest margin in the strip and
`margin_at_all_longitudes_deg` that on its whole parallels; negative means a gap. In `steps.csv`, `km_higher` counts
from the design. In `fewer_planes.csv`, `plane_spacing_deg` is the distance between the nodes of neighbouring planes of
a Star.

## What is proven, and how

**The same proof as for the band.** The exact check (`docs/certificate.md`) bounds the coverage margin as a function of
latitude, longitude and the phase of the constellation. On a repeating track, a place turns with the Earth by D / R
degrees for each degree of the phase. So the region is another domain of the same function: its latitudes, its
longitudes, and the phases of one whole repetition. The margin changes at most by what the place and the satellites
move, so the bound holds with a larger rate for the phase, and the refereed search for the worst point is used as it is
(`exact_coverage/region_check.py`). No moments are sampled, so none can be missed. "Undecided" means that it gave up
after 2 million points, or that a layout was still open in a range of inclinations of 0.0002 degrees.

**An outline** is a stack of strips, and each strip is a region like a box. A gap in one strip settles as many places of
the constellation over the Earth as that strip is wide.

**The smallest of a track** (`synthesis/regional/smallest_of_track.py`). The inclinations are cut into cells. In each,
the smallest Delta for the band is found at the height of the cell's greatest inclination, where the fewest are needed.
The cell with the fewest satellites is cut further, until its design covers at its own height. Then nothing for the band
is smaller on the track. For narrow regions the layouts on few tracks are settled besides, in every cell, up to that
number.

**Regional Walker Deltas.** All numbers of planes, phasings, inclinations from 0 to 180 degrees (above 90 the satellites
fly westward, which is another constellation for a region) and places over the Earth are decided. Layouts on many tracks
are ruled out by the argument about wide regions and the band's proven minimum. Layouts on few tracks are decided by a
design that covers, or by gaps that last over ranges of inclination and place (`synthesis/regional/settle.py`). What is
proven:

- In each range of 2 degrees of inclination, the smallest size that covers, if it is below the band's minimum at the
  lowest height of the range. The search ends there.
- Lower in the same range the band may need more, so that a design of the same size or a larger one saves more.
  `walkers_save_at_most` is the proven limit. In 89 of the 92 cases of `cases.csv` in which nothing is saved it is 0; in
  the other three it is 1. Where something is saved, it is at most 2 more than what was found, but for New Zealand at
  25° on 15 turns: 11 are saved, and the limit is 20 of 237. For outlines see the column.
- For boxes and places one layout, at 20° north, was too close to call, and for outlines those with
  `num_undecided_layouts` above 0. Near the equator the band's minimum is undecided at a few heights of some tracks
  (`num_heights_undecided`). At the heights of the rows it is proven (`band_is_proven`).

**Walker Stars** were not searched for a narrow region. With S satellites in each plane a Star looks the same to every
box at least 360° D' / (R S) wide, with D' the common divisor of D and S: with 9 or more per plane that is at most 3.4°
on a daily track. So New Zealand, Denmark and Uganda cannot gain from such a Star. For a single place, for the strips of
`widths.csv` up to 2° and for the outlines, whose strips are narrower, it is open. The band's minimum does not know
Stars with another shift or inclination, which are smaller at a few heights (`docs/baseline.md`).

**The lower bound** is 1 over the largest share of the time that one satellite can be in view: of one place, or of
several places of the region weighted so that it is largest (`synthesis/regional/share_bound.py`).

**What is open.** Where `walkers_save_at_most` is above `saved_sats`, or `num_undecided_layouts` above 0, a Walker Delta
that saves more is not ruled out. Of the 24 cases of the two Nordic regions by their outline that is so in two: on 15/1
with 20° one satellite may be saved for the paper's region, and on 12/1 with 25° one layout was too close to call. A
bound can also say little: the 46 for the paper's region on 41/3 leaves out the better inclinations of that track, which
lie a few kilometres higher; for the track at any height it is 37.

**SGP4** (`src/walkersim/synthesis/regional/sgp4_flight.py`). Each strip of the region is looked at from 2 x 5 places, a
box from 9 x 9, at 10 000 random moments of a day, always without drag and correction. From the lowest moment of each of
the 80 worst places, place and moment are moved to where the highest satellite stands lower still.

## What was checked

- With all longitudes as the region, deciding every layout in the same way gives the band's minimum, without using it:
  three cases with 22 to 39 satellites, inclinations up to 90 degrees.
- No answer is above the band's minimum or below the lower bound, in any of the 253 rows.
- A stack of equal strips has the lowest margin of the box that they make (15 random designs), and the same answer for
  Denmark's box: 35 for 37, and the same smallest size in every cell of inclinations. Strips with all longitudes give
  the band's minimum.
- The designs for outlines that save satellites, with formulas written out separately (an ellipsoid, circles, 400 000
  random places and moments of a whole repetition each, then a descent from the 40 lowest): no gap. The lowest
  elevations are 0.01 to 1.1° above the limit.
- The worst place and moment of 25 random designs and regions, against 20 000 random samples each with formulas written
  out separately: none was worse.
- Every regional and every irregular design in the tables, those of `smallest_of_track.csv` too, against 2 million
  samples of the package's simulation at random places and moments over a whole repetition: no gap. (The default
  propagator of `walkersim simulate` knows no flattening, so it cannot hold a track. The same program code was given an
  Earth that turns at the rate of the track.)
- The band's minimum beside four of the designs, again with `walkersim synthesize numerical`: 93, 76, 37 and 237.
- Against a side trial and the bounds of task 70, made with other code. Satellites evenly in time on one track, for a
  place at 55° and inclinations up to 90 degrees: 70, 43 and 30 at 15, 14 and 13 turns, exactly as there (the band needs
  71, 42 and 29 at those heights). Its lower bounds for that place are 59, 34, 23 and 17, here 58, 33, 23 and 17; the 1
  is the coarser allowance here. For Denmark all four agree (60, 34, 24, 18). For Greenland this bound is larger (87,
  40, 23, 17 against 58, 33, 23, 17), because it weighs several latitudes together.
- **By an independent referee, before there were outlines**, with geometry, orbits and searches of their own: 61 of the
  designs over the full repetition, 3 million samples for a place and 20 million for a region, no gap; 200 random
  constellations of every kind on eight tracks against the argument about wide regions, no counterexample; 33 lower
  bounds, none too high; a search for one satellite fewer in twelve cases, none found. The referee found the sentences
  of an earlier version that said more than this, above all about countries that are not boxes.
- **By a second referee, for the outlines**, again with their own code: the 14 designs for an outline that save
  satellites, but for those of the main islands, which were added later, have no gap, and their margins agree to
  0.0003°. The strips of Greenland and New Zealand, made again from the land, agree but for one that cut 0.011° off the
  Auckland Islands, which is corrected. 21 102 random Deltas gave no counterexample to the argument about tracks. In
  three cases without a saving no design with one satellite fewer was found, and five of the smallest designs of a track
  cover. Not checked by anyone else: that the designs with a saving are the smallest, and the trials. This referee found
  what an earlier version of the document overstated: that New Zealand saves a sixth because it is narrow, and that
  Greenland's saving is worth more than a few hundred metres of height.

## Trials that are not in the tables

- **Lower strips.** For Greenland on 15/1 with 20°, strips of 0.25° give the same 105 satellites. Strips of 1° give
  nothing, as the southernmost is then 5.6° wide and not 2.3°. On 13/1 with 20°, strips of 0.25° and of 0.1° give
  nothing either, with one layout of 30 satellites undecided for 0.1°.
- **How exact a coast has to be.** The 198 satellites for New Zealand still cover if every strip is 0.1° wider on each
  side, and have a gap at 0.2°. The 85 cover with 0.4°. At one point each, both cover the Snares, Bounty and Antipodes
  Islands, which the land data does not have. They do not cover the Three Kings Islands, where the 198 lack 0.15° of
  footprint and the 85 lack 0.02°.
- **New Zealand lies aslant, and that is not the reason for its savings.** With the same widths, but every strip centred
  on one meridian, the search gives the same 85 for 99 on 14/1 and 54 for 59 on 13/1 (25°).
- **The far islands and the narrow main islands together** make the large saving. With the main islands taken at all
  longitudes, and only the far ones as strips, nothing better than the box's 226 was found on 15/1 with 25°, and nothing
  on 14/1.
- **Denmark without Bornholm.** The island lies within Denmark's latitudes, so its band is the same, but it widens the
  strips. Without it there is one more case: 46 for 50 on 14/1 with 25° (917 km).
- **Few tracks are bad at a wide north.** A Delta on m tracks must cover all longitudes where the strips are at least
  360° / (R m) wide. For those latitudes of Greenland alone, on 13/1 with 20°, the smallest Delta on one track has 24
  satellites and that on two tracks 30. On three to thirteen tracks it takes 33 to 42, no fewer than the 33 for the
  whole band.
- **Margins of the 198 satellites.** They have a gap when flown 300 m lower, or with 0.01° more inclination.

## Making them again

A row that is in the folder is not made again. To make a table from nothing, name an empty folder:

```bash
uv run walkersim synthesize regional --output runs/regional                         # everything, about twelve hours
uv run walkersim synthesize regional --output runs/regional --table outlines --region Denmark
uv run python -m walkersim.synthesis.regional.outlines   # outline_widths.csv and src/walkersim/synthesis/regional/outline_strips.csv
uv run walkersim figure regional-designs --output data/regional_designs/figures     # and regional-outlines
```

`savings.csv`, `smallest_of_track.csv`, `edges.csv`, `gap_latitudes.csv`, `kinds.csv` and `steps.csv` are made from the
rows of the first four tables in the same folder. `fewer_planes.csv` holds the files `designs.csv` of four searches of
the band, with the region added to each line. For Denmark, `walkersim synthesize numerical denmark.toml`:

```toml
task = "find_smallest"
kind = "both"
orbit_heights_km = [1217.0]
latitude_range_deg = [54.6, 57.8]
min_elevation_deg = 25.0
```

The others are 55 to 55 degrees, 25 degrees of elevation, 506.5 km; 30 to 30, 20, 482.8 km; 34.4 to 52.6, 25, 494.4 km.
