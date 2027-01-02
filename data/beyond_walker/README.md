# What serves a region with fewer satellites than one Walker shell

Tables behind `docs/regional_beyond_walker.md`, which says what they mean. All are calculated, made by `walkersim synthesize
regional-more`; the lines above each table name the version of the program that wrote it last.

| File | One row is |
|---|---|
| `mixtures.csv` | a whole band of latitudes at one height: proven lower bounds for satellites of one inclination, and for any mixture |
| `splits.csv` | two Walker shells that are not in step and share out a band at the latitude `border_deg`: the cheapest pair met, and the cost that none goes below |
| `locked.csv` | two tracks: the cheapest design found of two shells that are locked to each other, and with the same search one of either shell alone |
| `irregular.csv` | a region on one track: the smallest irregular design found below the number `fewer_than` |
| `band_from_lower.csv` | a whole band and a number of satellites: from which height a Walker constellation of so many or fewer serves it, and from which an irregular one was found |
| `..._satellites.csv` | a satellite of a design of the table of that name, in degrees at the first moment; nodes count from Greenwich. For a band, any longitude is as good |
| `figures/` | the figures, each with a JSON file that says how it was made |

- `cost`: satellites of each shell, divided by what one shell of that height needs for the whole band, added. From 1 on a
  single shell is at least as cheap. `cost_at_least` is proven for all borders if `is_proven` says so.
- `which` in `locked.csv`: "both" had to be used, or one alone. `covers`: whether a design with a cost below 1 was found. If
  not, the row describes the best try, and `margin_or_gap_deg` is negative: its deepest gap.
- `fewer_than` in `irregular.csv`: the smallest regular design, from `data/regional_designs/cases.csv`. For satellites that fly
  west (above 90 degrees of inclination) it is the band's minimum at the height with most room there.
- `band_sats`: the band's proven minimum at the height of the design, or where none was found, at the height of the track for
  the inclination with the smallest lower bound.
- `lower_bound`: no constellation on this track with one inclination has fewer, at that height or below. `lower_bound_there`
  in `band_from_lower.csv` is the same for the band, and not rounded up.
- `num_copies`, `group`: the design is so many copies of a group. For a region the group is a number of satellites at equal
  distances on one track, for a band a Walker Delta: planes/satellites per plane/phasing.
- `closest_other_sats`, `closest_other_gap_deg`: the smaller size that came nearest to covering, and by what angle every
  footprint would have to grow for it, seen from the Earth's centre. It is the best try and not a proven limit.
- `margin_deg`: proven: by what angle every footprint could shrink.
- `sgp4_spare_deg_day_0`, `sgp4_covers_to_day`: flown with SGP4 from the same places and never corrected: how far the highest
  satellite stands above the minimum elevation at the worst of 10 000 random moments of the first day; and the last of the
  days 0, 1, 2, 3, 5, 7, 10, 14, 21 and 30 up to which no gap was met on any of these days.

The rows of `irregular.csv` were made over ten hours while the search was still being improved, those for single places last
and with more tries. Made again, a row can name another design or another nearest miss. In rows without a design that were
made early (Denmark and New Zealand, but for Denmark with 20 degrees on 13 and 15 turns and New Zealand with 20 degrees on 13
turns), the inclination was not yet kept on its side of 90 degrees, so a nearest miss there may belong to another height. Every
design was checked as it is stored (`tests/synthesis/regional/test_more_tables.py`).
