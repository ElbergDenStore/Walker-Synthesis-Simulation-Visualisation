# What real constellations did

Tables behind `docs/real_constellations.md`, which says what they mean, how they were measured and where the limits are.
They are derived numbers: per shell, per day, per pair of shells. **There are no element sets here**, and none may be
added: the year of them has no licence, and Space-Track does not allow passing its sets on.

Sources: CelesTrak's element sets and solar record, read on 1 January 2027; the files with element sets in Figshare
article 29067764, for 1 May 2024 to 30 March 2025. The commands are at the end of `docs/real_constellations.md`.

| File | One row is |
|---|---|
| `shells_today.csv` | a shell of a constellation on 31 December 2026 or 1 January 2027; also the satellites outside every shell |
| `shells_year.csv` | a shell over the eleven months: satellites, planes, rises and falls, movements, phasing of planes, turning rate, ground track |
| `shell_days.csv` | a shell on a day |
| `shell_pairs.csv` | two shells of one constellation, and how the second moved against the first |
| `left_alone_days.csv` | satellites that nobody pushes, on a day, with F10.7 and Ap of that day |
| `left_alone_satellites.csv` | the same satellites: how much of their loss of height is common |
| `seen.csv` | satellites of a shell in view of a place, mean over the first day and over 28 days |
| `seen_from_tracks.csv` | the mean of `seen.csv` again, for the two shells whose track nearly repeats, from the longitudes of their tracks alone |
| `synchronising.csv` | calculated, not measured: what it takes to keep orbits in step |
| `matching_planes.csv` | calculated: at which height planes, or satellites, of another inclination keep up with a shell |
| `shells_in_step.csv` | calculated: the second shell whose planes turn alike and whose satellites return after so many whole turns of both |
| `repeating_tracks.csv` | calculated: what the best longitude under a repeating ground track gains, by track, minimum elevation and latitude |
| `one_region.csv` | calculated: satellites that one region needs at least, and that its latitudes need all around the Earth |
| `figures/` | the five figures, each with a JSON file that says how it was made |

- Two lines above each table say what a row is and which version of the program wrote it.
- `_p5`, `_p95`: 5 % and 95 % of the satellites are below. `median`: the middle satellite.
- `height_m_...` counts from the height of the shell. `moved_...` is the distance from the place on 2 May 2024 along the
  orbit, without the motion that the whole shell shares.
- `moved_...` means little for "Starlink, not pushed": those satellites come from several shells.
- `num_in_place_last`: satellites of 2 May 2024 that were still on station on 30 March 2025, within 1 degree of their place.
- `days_between_rises`, `days_between_falls`: of more than 20 m within a day, against the middle satellite of the shell.
- `plane_ahead_...`: how far the middle satellite of a plane has run ahead of the whole shell since 2 May 2024; the largest of
  all planes. `first_to_last_month` compares the first 30 days with the last 30.
- `gain_of_place`: time in view at the best longitude, divided by that at a mean one, each at its own best inclination.
  `gain_same_inclination`: both at the inclination best for the place. `gain_quarter...`, `gain_half...`: for a region
  that is so wide, as a part of the distance between two tracks.
- `offset_of_planes_...` is given only for two shells with the same number of planes: how far east of each plane of the
  first the nearest one of the second is.
- "Flock 4Q" are 28 imaging satellites without an engine. "Starlink, not pushed" are 21 that only fell while above 500
  km.
