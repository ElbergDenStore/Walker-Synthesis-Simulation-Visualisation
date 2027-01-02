# What serves a region with fewer satellites than one Walker shell

Tables behind `docs/regional_beyond_walker.md`, which says what they mean. All are calculated, made by `walkersim synthesize
beyond-walker`.

| File | One row is |
|---|---|
| `mixtures.csv` | a whole band of latitudes at one height: proven lower bounds for satellites of one inclination, and for any mixture |
| `splits.csv` | two Walker shells that slip past each other in planes and in satellites, and share out a band: the cheapest pair met |
| `locked_room.csv` | a band and two tracks: an estimate of what two locked shells could save. It is not a limit |
| `locked.csv` | a region and two tracks: the cheapest design found of two locked shells, and with the same search of either shell alone |
| `irregular.csv` | a region on one track: the smallest irregular design found below the number `fewer_than` |
| `band_from_lower.csv` | a whole band and a number of satellites: from which height a Walker constellation serves it, and from which an irregular one was found (none was) |
| `savings.csv` | a design of `irregular.csv` or `locked.csv`: what it is worth |
| `irregular_satellites.csv`, `locked_satellites.csv` | a satellite of a design of the table of that name |
| `figures/` | the figures, each with a JSON file that says how it was made |

**To fly a stored design**: nodes (`node_deg`) count from Greenwich at the first moment, eastward; `along_orbit_deg` counts from the node;
`orbit_radius_m` from the Earth's centre. The region is `south_deg` to `north_deg` and `west_deg` to `east_deg` (east positive). A design
serves only the region at these longitudes: Denmark's satellites leave a gap of 3 degrees of elevation over the same box at
Greenwich. The Earth has to turn under the planes once for each `track` of turns, as it does with J2.

Columns of every table:

- `region`, `south_deg`, `north_deg`, `min_elevation_deg`: what has to be served. Bands on both sides of the equator, or in the south,
  are given by their distance from the equator.

`mixtures.csv`: `one_inclination_at_least`, `mixture_at_least`: fewer satellites are never enough; not yet rounded up to whole ones.
`mixture_pct_less`: by how much the second is smaller.

`splits.csv`:

- `first_...` is the shell for the latitudes up to `border_deg`, `second_...` the one for those from there. `_height_km`; `_alone_sats`: what
  one shell of that height needs for the whole band; `_sats`: what it needs for its part.
- `cost`: the satellites of each shell over what it needs alone, added. From 1 on a single shell is at least as cheap.
- `cost_at_least_if_both_slip`: proven for all borders, if `is_proven` says so. **Only for shells that slip in planes and in satellites.** Shells
  whose planes turn alike can cost less: 1.34 is known for Denmark at 900 and 1200 km, where this column has 1.88.

`locked_room.csv`: `estimated_cost` of the best pair on `lower_track` and `higher_track`, with its `..._inclination_deg`. It divides by lower
bounds and not by what a shell needs, and is 2 to 4 % too high.

`locked.csv`: `which`: "both" shells had to be used, or one alone. `tries`: how many ways were tried. `covers`: whether a design with a `cost` below
1 was found; if not, the row describes the best try. `sats_per_train`, `lower_sats`, `higher_sats`: how it is put together. `..._alone_sats`,
`..._inclination_deg`, `..._height_km` of both shells, also where only one has satellites. `margin_or_gap_deg`: the proven margin, or as a
negative number the deepest gap.

`irregular.csv`:

- `flies`: "west" for inclinations above 90 degrees.
- `fewer_than`: satellites of the smallest regular design, from `data/regional_designs/cases.csv`; for Denmark flown west the band's minimum.
- `irregular_sats`, `orbit_height_km`, `inclination_deg`: the design. It is `num_copies` trains of `group` satellites. Empty if none was found.
- `band_sats`: the band's proven minimum at that height, or at the height of the track for the inclination with the smallest lower bound.
- `lower_bound`: no constellation on this track with one inclination has fewer, at that height or below.
- `margin_deg`: proven: by what angle every footprint could shrink, seen from the Earth's centre.
- `closest_other_sats`, `closest_other_gap_deg`: the smaller size that came nearest to covering, and by what angle every footprint would have to
  grow for it. It is the best try and not a limit.

`band_from_lower.csv`: `walker_from_km`: from this height a Walker constellation of `num_sats` or fewer serves the band (to 1 km).
`irregular_from_km`, `walker_sats_there` and the columns of the design are empty: none was found from 5 km lower. `lower_bound_there`: for
one inclination at that height, not rounded up.

`savings.csv`: `sats` and `planes` of the design; `band_sats` in `band_planes` at its height; `band_sats_1_km_higher` and `..._5_km_higher`;
`band_as_few_at_km`: from here the band needs no more than the design, `km_higher` above it. `sgp4_spare_deg_day_...`: flown with SGP4 and never
corrected, how far the highest satellite stands above the minimum elevation at the lowest point found on that day. Negative: a gap.

## Which rows the committed program gives

The line `# Commit:` above a table names the version that wrote it last, and not that of every row. `savings.csv` is from one version.
The rows of `irregular.csv` were made over ten hours while the search was still being improved, those for single places last and with more tries.
One of them (21 satellites at 35 degrees) was made again by a reader and came out the same; the others were not. The seed is not stored. So a row
made again can name another design or another nearest miss.

- Made early, before the inclination was kept on its side of 90 degrees, so that a nearest miss may belong to another height: Denmark with 25
  degrees on 13/1 (both ways) and 15/1 and with 20 on 12/1; New Zealand with 25 on 13/1 and with 20 on 12/1.
- New Zealand was searched from 165.9 degrees east; its box now begins at 165.8. The 155 satellites of `locked.csv` were checked again for that box.

Every design is checked as it is stored (`tests/synthesis/beyond_walker/test_stored_beyond_walker.py`).
