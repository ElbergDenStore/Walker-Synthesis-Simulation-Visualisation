# Real constellations that are regional or held in step

Tables behind `docs/real_regional_constellations.md`, which says what they mean and where the limits are. They are derived
numbers: **there are no element sets here**, and none may be added (`data/real_constellations/README.md` says why).

Sources: CelesTrak's catalogue and its element sets of all active satellites, read on 1 January 2027 ("today"); Figshare article
29067764, 28 April 2024 to 31 March 2025 ("the year").

| File | One row is |
|---|---|
| `held_counts.csv` | a kind of orbit: payloads, flown or left alone, and how many keep a track |
| `held_satellites.csv` | a payload that kept a repeating track in the year |
| `held_systems.csv` | the same by owner, name and cycle; without geostationary and low satellites |
| `same_track.csv`, `same_track_today.csv` | a low satellite that shares its track with others, in the year and today |
| `sun_synchronous.csv` | a payload whose plane turns with the Sun |
| `planes_in_step.csv` | two groups of today's satellites of one name, and how fast their planes turn against each other |
| `ellipses_today.csv` | a working payload on a long ellipse |
| `position_checks.csv` | a satellite: how far a position from one element set is from that of a later one |
| `service.csv` | a system and a minimum elevation: where it is kept over a whole repeat |
| `service_map.csv` | a system and a place: lowest elevation and mean number in view |
| `service_tracks.csv`, `low_tracks.csv` | a place below a satellite |
| `beside_walker.csv` | a system and the fewest satellites of a Walker constellation for the same latitudes |
| `figures/` | the seven figures, each with a JSON file that says how it was made |

- `turns`, `days`: the track closes after so many turns of the satellite, and of the Earth under its plane.
- `track_longitude_deg`: 0 to 360 / `turns`; for an ellipse it differs from the crossing of the equator by a constant.
- `band_deg`: the width within which the track stayed for 96 % of the sets. `chance`: how likely that is for any other orbit.
- `largest_step_m`: the largest change of the semi-major axis within about ten sets, beyond the usual.
- `tracks_within_share`: the narrowest arc that holds the tracks of all satellites, as a part of the distance between passes.
- `days_behind_first`: turns of the Earth until the satellite passes the same places as the first; negative if it is sooner ahead.
- `status_2027`: CelesTrak's code; `+` operational, `P` partly, `B` backup, `-` not operational, `D` decayed.
- The names in capitals are the catalogue's. "OBJECT A" is a satellite without a published name.
