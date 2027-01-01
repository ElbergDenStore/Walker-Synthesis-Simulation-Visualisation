# Constellations for one region on a repeating ground track

Tables behind `docs/regional_designs.md`, which says what they mean and what is proven. All are calculated, made by
`walkersim synthesize regional`; the lines above each table name the version of the program. The rows were made over
some hours while the last parts of the program were being written. 30 of them were made again with the version named,
and every column came out the same.

| File | One row is |
|---|---|
| `cases.csv` | one of nine regions, on one of six tracks, for a minimum elevation of 20 or 25 degrees |
| `places.csv` | the same for a single place at 0 to 80 degrees of latitude, 20 degrees |
| `widths.csv` | the same for a piece of the parallel of 30 degrees, from 0 to 28 degrees wide |
| `cases_irregular.csv`, `places_irregular.csv` | a satellite of an irregular design: where its plane crosses the equator northward, counted from Greenwich, and its place along the orbit from there, both at the same moment |
| `fewer_planes.csv` | a design for the whole band with the fewest satellites for its number of planes or fewer, for four of the rows above |
| `figures/` | the figure, with a JSON file that says how it was made |

Columns of the first three:

- `track`: turns of the satellite / days after which it repeats its ground track. `orbit_height_km` is the height of the
  design.
- `band_sats`: the proven minimum for the whole band of latitudes at that height. `num_heights_undecided`: at how many
  heights of this track a smaller layout for the band was too close to call.
- `regional_sats`: the smallest Walker constellation for the region. If it has fewer satellites than the band, it is a
  Walker Delta on `num_tracks` different tracks, with the first plane at the longitude `first_node_deg` at the start. If
  not, it is the band's own design. `num_tracks` and `first_node_deg` are empty where that is a Star, or was not shown
  to cover from this track; it then flies without one.
- `walker`: satellites / planes / phasing. `margin_deg`: by what angle every footprint could shrink; empty where it is
  not known.
- `lower_bound`: fewer satellites are never enough on this track at this height or below. `walkers_save_at_most`: no
  Walker Delta on this track, at any inclination, has more satellites fewer than the band at its own height.
- `can_spare_a_satellite`: whether the region can do without one satellite of the design.
- `irregular_...`: the smallest irregular design found, with the height and the band's minimum there. It is proven to
  cover, and not proven to be the smallest. Empty where none was looked for.

`fewer_planes.csv` comes from `walkersim synthesize numerical` with these four questions, `kind = "both"`: 55 to 55
degrees, 25 degrees of elevation, 506.5 km; 30 to 30, 20, 482.8 km; 54.6 to 57.8, 25, 1217 km; 34.4 to 52.6, 25, 494.4
km.
