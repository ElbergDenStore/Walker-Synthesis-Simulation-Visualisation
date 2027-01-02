# Constellations for one region on a repeating ground track

Tables behind `docs/regional_designs.md`, which says what they mean and what is proven. All are calculated, made by
`walkersim synthesize regional`; the lines above each table name the version of the program. The rows were made over
some hours while the last parts of the program were being written. 30 of them were made again with an earlier version,
and every column came out the same. The columns `on_track` and `lower_bound_of_track` were added to all rows later.

| File | One row is |
|---|---|
| `cases.csv` | one of nine regions, on one of six tracks, for a minimum elevation of 20 or 25 degrees |
| `places.csv` | the same for a single place at 0 to 80 degrees of latitude, 20 degrees |
| `widths.csv` | the same for a piece of the parallel of 30 degrees, from 0 to 28 degrees wide |
| `cases_irregular.csv`, `places_irregular.csv` | a satellite of an irregular design: where its plane crosses the equator northward, counted from Greenwich, and its place along the orbit from there, both at the same moment |
| `savings.csv` | a design of the first two tables that saves satellites: its planes and those of the band's minimum; where the band needs as few (`band_as_few_at_km`, `km_higher`, to 1 km); the band's minimum at the height that the track has at the best inclination above 90 degrees; and by how much the worst elevation is above the limit when flown with SGP4, on the first day and a month later |
| `other_way_round.csv` | a wide region on one track: a design above 90 degrees of inclination, higher up, that is proven to cover with fewer satellites than the one in `cases.csv`. Only two were looked at |
| `outline_widths.csv` | a country at one latitude: how wide its land is there |
| `fewer_planes.csv` | a design for the whole band with the fewest satellites for its number of planes or fewer, for four of the rows above |
| `figures/` | the figure, with a JSON file that says how it was made |

Columns of the first three:

- `track`: turns of the satellite / days after which it repeats its ground track.
- `orbit_height_km`: the height of the design. It is that of the circle on which the program puts the satellite; the
  mean height of published orbits is up to 7 km greater or 3 km less for the same track.
- `band_sats`: the proven minimum for the whole band of latitudes at that height, of Walker Deltas and of polar Walker
  Stars with a shift of half a satellite spacing. `num_heights_undecided`: at how many heights of this track a smaller
  layout for the band was too close to call.
- `regional_sats`: satellites of the design in this row. If that is fewer than `band_sats`, it is a regional Walker
  Delta on `num_tracks` different tracks, looked for at all inclinations from 0 to 180 degrees, with its first plane at
  the longitude `first_node_deg` at the start. If not, it is the band's own design for an inclination up to 90 degrees.
  Above 90 degrees the same track lies higher and can have a smaller design, which was not looked for.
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

`fewer_planes.csv` comes from `walkersim synthesize numerical` with these four questions, `kind = "both"`: 55 to 55
degrees, 25 degrees of elevation, 506.5 km; 30 to 30, 20, 482.8 km; 54.6 to 57.8, 25, 1217 km; 34.4 to 52.6, 25, 494.4
km.
