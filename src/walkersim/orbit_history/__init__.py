"""What real constellations have done: measures on the published orbits of satellites over time.

A published orbit is a *two-line element set*: height, inclination and angles of one satellite at one moment,
fitted to observations, usually a new one every day. From a year of them this folder measures whether the
satellites of a shell stay in step, whether shells do, and what air drag does. `docs/real_constellations.md`
has the questions and the answers.

| File | What it does |
|---|---|
| `element_sets` | reads element sets, and says what their mean motion means as a height |
| `space_track_series` | reads the public year of element sets |
| `daily` | brings all satellites to the same moments, midnight UTC of every day |
| `shells` | finds shells, the satellites on station in them, and their planes |
| `in_step` | measures how far planes, and satellites in them, move against each other |
| `height_loss` | measures what drag takes, and how often satellites are pushed up again |
| `solar_activity` | reads the daily record of the Sun and the Earth's magnetic field |
| `ground_tracks` | measures whether ground tracks repeat, and what users see of a real shell |
| `synchronising` | calculates what it would take to keep unlike orbits in step |
| `constellation_tables`, `year_tables`, `command` | write the tables in `data/real_constellations/` |
"""
