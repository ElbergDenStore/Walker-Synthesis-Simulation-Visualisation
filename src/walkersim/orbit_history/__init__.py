"""What real constellations have done: measures on the published orbits of satellites over time.

A published orbit is a *two-line element set*: height, inclination and angles of one satellite at one moment,
as a rule a new one every day. It is fitted to observations, or to what the operator says of the orbit. From a
year of them this folder measures whether the satellites of a shell stay in step, whether shells do, and what
air drag does. `docs/real_constellations.md` has the questions and the answers.

| File | What it does |
|---|---|
| `element_sets` | reads element sets, and says what their mean motion means as a height |
| `space_track_series` | reads the public year of element sets |
| `daily` | brings all satellites to the same moments, midnight UTC of every day |
| `shells` | finds shells, the satellites on station in them, and their planes |
| `in_step` | measures how far planes, and satellites in them, move against each other |
| `height_loss` | measures what drag takes, and how often satellites rise and fall against their shell |
| `solar_activity` | reads the daily record of the Sun and the Earth's magnetic field |
| `ground_tracks` | measures whether ground tracks repeat, and what users see of a real shell |
| `synchronising` | calculates what it would take to keep unlike orbits in step |
| `repeating_tracks` | calculates what a place gains from satellites whose ground track repeats |
| `year_shells` | a shell through the year, with the measures above applied to it |
| `year_tables`, `drag_tables` | the tables of the year |
| `today_tables` | the table of today's shells |
| `synchronising_table`, `matching_tables`, `region_tables` | the calculated tables |
| `payloads`, `track_hold`, `held_tracks` | find, among all payloads, those that keep a ground track |
| `same_track`, `common_tracks` | low satellites on one ground track |
| `with_the_sun`, `low_shells` | planes in step |
| `low_bands`, `ellipses` | what low shells serve; the long ellipses |
| `service`, `systems` | what users see of satellites on any orbit, and the systems looked at |
| `held_tables`, `service_tables`, `walker_beside`, `regional_tables` | the tables in `data/real_regional/` |
| `csv_table` | writes and reads a table |
| `command` | `walkersim real-constellations`, which writes all tables in `data/real_constellations/` |
"""
