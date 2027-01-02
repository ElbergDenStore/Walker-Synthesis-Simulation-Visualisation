# Constellations for one region on a repeating ground track

Tables behind `docs/regional_designs.md`, which says what they mean and what is proven. All are calculated. The lines above
each table name the version of the program that wrote its last row; earlier rows can be from an earlier one. What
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

Of the others: in `edges.csv`, `south_deg` and `north_deg` are the latitudes for which `band_sats` is the minimum, and
`is_proven` says whether every smaller layout was decided. In `gap_latitudes.csv` they are those of the strip, `margin_deg` is
the proven lowest margin in the strip and `margin_at_all_longitudes_deg` that on its whole parallels; negative means a gap.
In `steps.csv`, `km_higher` counts from the design.

## Making them again

A row that is in the folder is not made again. To make a table from nothing, name an empty folder:

```bash
uv run walkersim synthesize regional --output runs/regional                         # everything, about twelve hours
uv run walkersim synthesize regional --output runs/regional --table outlines --region Denmark
uv run python -m walkersim.synthesis.regional.outlines   # outline_widths.csv and src/walkersim/synthesis/regional/outline_strips.csv
uv run walkersim figure regional-designs --output data/regional_designs/figures     # and regional-outlines
```

`savings.csv`, `smallest_of_track.csv`, `edges.csv`, `gap_latitudes.csv` and `steps.csv` are made from the rows of the first four
tables in the same folder. `fewer_planes.csv` holds the files `designs.csv` of four searches of the band, with the region
added to each line. For Denmark, `walkersim synthesize numerical denmark.toml`:

```toml
task = "find_smallest"
kind = "both"
orbit_heights_km = [1217.0]
latitude_range_deg = [54.6, 57.8]
min_elevation_deg = 25.0
```

The others are 55 to 55 degrees, 25 degrees of elevation, 506.5 km; 30 to 30, 20, 482.8 km; 34.4 to 52.6, 25, 494.4 km.
