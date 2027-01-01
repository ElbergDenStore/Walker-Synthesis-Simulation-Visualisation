# What real constellations did

Tables behind `docs/real_constellations.md`, which says what they mean, how they were measured and where the limits are.
They are derived numbers: per shell, per day, per pair of shells. **There are no element sets here**, and none may be
added: the year of them has no licence, and Space-Track does not allow passing its sets on.

Sources: CelesTrak's element sets and solar record, read on 1 January 2027; the files with element sets in Figshare
article 29067764, for 1 May 2024 to 30 March 2025. The commands are at the end of `docs/real_constellations.md`.

| File | One row is |
|---|---|
| `shells_today.csv` | a shell of a constellation on 1 January 2027 |
| `shells_year.csv` | a shell over the eleven months: satellites, planes, pushes, movements, turning rate, ground track |
| `shell_days.csv` | a shell on a day |
| `shell_pairs.csv` | two shells of one constellation, and how the second moved against the first |
| `left_alone_days.csv` | satellites that nobody pushes, on a day, with F10.7 and Ap of that day |
| `left_alone_satellites.csv` | the same satellites: how much of their loss of height is common |
| `seen.csv` | satellites of a shell in view of a place, mean over the first day and over 28 days |
| `synchronising.csv` | calculated, not measured: what it takes to keep orbits in step |
| `figures/` | the four figures, each with a JSON file that says how it was made |

- Two lines above each table say what a row is and which version of the program wrote it.
- `_p5`, `_p95`: 5 % and 95 % of the satellites are below. `median`: the middle satellite.
- `height_m_...` counts from the height of the shell. `moved_...` is the distance from the place on 2 May 2024 along the
  orbit, without the motion that the whole shell shares.
- `moved_...` means little for "Starlink, not pushed": those satellites come from several shells.
- `offset_of_planes_...` is given only for two shells with the same number of planes: how far east of each plane of the
  first the nearest one of the second is.
- "Flock 4Q" are 28 imaging satellites without an engine. "Starlink, not pushed" are 21 that only fell while above 500
  km.
