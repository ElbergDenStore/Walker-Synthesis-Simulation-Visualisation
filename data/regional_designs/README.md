# Constellations for one region on a repeating ground track

Tables behind `docs/regional_designs.md`, which says what they mean and what is proven. All are calculated, made by
`walkersim synthesize regional`; the lines above each table name the version of the program. The rows were made over
some hours while the last parts of the program were being written. 30 of them were made again with an earlier version,
and every column came out the same. The columns `on_track` and `lower_bound_of_track` were added to all rows later, and
so was the column `table` of `savings.csv`. A table that was continued names the version that wrote its last row.

| File | One row is |
|---|---|
| `cases.csv` | one of nine regions, on one of six tracks, for a minimum elevation of 20 or 25 degrees |
| `places.csv` | the same for a single place at 0 to 80 degrees of latitude, 20 degrees |
| `widths.csv` | the same for a piece of the parallel of 30 degrees, from 0 to 28 degrees wide |
| `outlines.csv` | a region by its outline, a stack of strips of latitude, on one of six tracks for 20 or 25 degrees |
| `smallest_of_track.csv` | a row of the four tables above: the smallest Walker Delta that serves its region from its track, over all inclinations from 0 to 180 degrees |
| `edges.csv` | the band's minimum at the height of a row of `outlines.csv`, for its latitudes and for fewer of them |
| `gap_latitudes.csv` | a strip of a design of `outlines.csv` that saves satellites: its lowest margin in the longitudes of the region, and in all longitudes |
| `cases_irregular.csv`, `places_irregular.csv` | a satellite of an irregular design: where its plane crosses the equator northward, counted from Greenwich, and its place along the orbit from there, both at the same moment |
| `savings.csv` | a design of `cases.csv`, `places.csv` or `outlines.csv` (the column `table`) that saves satellites: its planes and those of the band's minimum; where the band needs as few (`band_as_few_at_km`, `km_higher`, to 1 km); the band's minimum at the height that the track has at the best inclination above 90 degrees; and by how much the worst elevation is above the limit when flown with SGP4, on the first day and a month later |
| `outline_widths.csv` | a country at one latitude: how wide its land is there |
| `fewer_planes.csv` | a design for the whole band with the fewest satellites for its number of planes or fewer, for four of the rows above |
| `figures/` | the figure, with a JSON file that says how it was made |

Columns of the first three and of `outlines.csv`:

- `track`: turns of the satellite / days after which it repeats its ground track.
- `orbit_height_km`: the height of the design. It is that of the circle on which the program puts the satellite; the
  mean height of published orbits is up to 7 km greater or 3 km less for the same track.
- `band_sats`: the proven minimum for the whole band of latitudes at that height, of Walker Deltas and of polar Walker
  Stars with a shift of half a satellite spacing. `num_heights_undecided`: at how many heights of this track a smaller
  layout for the band was too close to call.
- `regional_sats`: satellites of the design in this row. If that is fewer than `band_sats`, it is a regional Walker
  Delta on `num_tracks` different tracks, looked for at all inclinations from 0 to 180 degrees, with its first plane at
  the longitude `first_node_deg` at the start. If not, it is the band's own design for an inclination up to 90 degrees.
  Above 90 degrees the same track lies higher and can have a smaller design: `smallest_of_track.csv`.
- `on_track`: whether the design serves the region from the track. "no, a Star" and "no, a gap" serve it only on a track
  that does not repeat, and `num_tracks` and `first_node_deg` are then empty. "undecided": the check gave up.
- `walker`: satellites / planes / phasing. `margin_deg`: by what angle every footprint could shrink; empty where it is
  not known.
- `lower_bound`: fewer satellites are never enough on this track at this height or below; `lower_bound_of_track`: at any
  height of this track. `walkers_save_at_most`: no Walker Delta on this track, at any inclination, has more satellites
  fewer than the band at its own height.
- `can_spare_a_satellite`: whether the region can do without one satellite of the design.
- `irregular_...`: the smallest irregular design found, with the height and the band's minimum there. It is proven to
  cover, and not proven to be the smallest. Empty where none was looked for. These columns and the two files of
  satellites were made with commit 1d08cd8. A later version breaks ties in another way and can find other designs.

In `outlines.csv`, `width_deg` is from the westernmost to the easternmost land of all strips, `narrowest_deg` the width of
the narrowest strip, and `wide_from_deg` to `wide_to_deg` the latitudes in which every strip is as wide as the distance
between crossings of the track. `band_sats_of_wide` is the band's minimum for these latitudes at the height of the row, so
fewer satellites are not enough for the outline there: for Walker Deltas and half-stagger polar Stars. The strips are in
`src/walkersim/synthesis/regional/outline_strips.csv`, made by `python -m walkersim.synthesis.regional.outlines`.

In `smallest_of_track.csv`:

- `smallest_sats`, `walker`, `inclination_deg`, `first_node_deg`, `orbit_height_km`: the design. It is proven to cover.
- `status`: "proven smallest" if no Walker Delta on the track serves the region with fewer, at any inclination. "smallest
  found" if a smaller layout may have been too close to call. `at_least`: no fewer are enough; empty where not known.
- `serves_whole_band`: whether the design also covers all longitudes of its latitudes.
- `band_sats`: the band's minimum at the height of the design. It can be smaller than `smallest_sats`, because its
  inclination is another one, whose own track lies lower. `star_sats_at_90_deg`: the smallest half-stagger polar Star at the
  height at which the track repeats for 90 degrees.

`fewer_planes.csv` comes from `walkersim synthesize numerical` with these four questions, `kind = "both"`: 55 to 55
degrees, 25 degrees of elevation, 506.5 km; 30 to 30, 20, 482.8 km; 54.6 to 57.8, 25, 1217 km; 34.4 to 52.6, 25, 494.4
km.
