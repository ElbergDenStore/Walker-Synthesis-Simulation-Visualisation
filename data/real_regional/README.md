# Real constellations that are regional or held in step

Tables behind `docs/real_regional_constellations.md`, which says what they mean and where the limits are. They are derived
numbers: **there are no element sets here**, and none may be added (`data/real_constellations/README.md` says why).

Sources: CelesTrak's catalogue and its element sets of all active satellites, read on 1 January 2027 ("today"); Figshare article
29067764, 28 April 2024 to 31 March 2025 ("the year").

| File | One row is |
|---|---|
| `held_counts.csv`, `held_by_height.csv` | a kind of orbit, or a range of low heights: payloads, flown or left alone, and how many hold a track |
| `held_limits.csv` | the rule for "held" with limits changed, and how many low satellites then pass |
| `held_satellites.csv` | a payload that held a repeating track in the year |
| `high_not_held.csv` | a working payload above the low orbits that did not |
| `held_systems.csv` | the held ones by owner, name, cycle and state; without geostationary and low satellites |
| `navigation_steps.csv` | a navigation system: how many working satellites on station changed height, and by how much |
| `same_track.csv`, `same_track_today.csv` | a low satellite that shares its track with others, in the year and today |
| `sun_synchronous.csv` | a payload whose plane turns with the Sun |
| `planes_in_step.csv` | two low shells of today with one name, and how fast their planes turn against each other |
| `planes_by_height.csv` | the planes of OneWeb at one height, with the inclination that J2 asks for, and how it lies to the plane beside it in space |
| `low_bands.csv` | a low shell of today that stays within 50 degrees of the equator, and how alike it serves the longitudes |
| `common_tracks.csv` | a satellite of a low group that shares one repeating track today |
| `common_tracks_seen.csv`, `common_tracks_lines.csv` | a place, and how long it sees such a group each day; a place below its first satellite |
| `large_shells.csv` | a low shell of 100 satellites or more today, and the cycle nearest to its turns per day |
| `ellipses_today.csv` | a working payload on a long ellipse |
| `position_checks.csv` | a satellite: how far a position from one element set is from that of a later one |
| `service.csv` | a system and a minimum elevation: where it is kept over a whole repeat |
| `service_by_latitude.csv` | a system and a latitude: how much the longitudes differ, and which are served |
| `service_map.csv` | a system and a place: lowest elevation and mean number in view |
| `service_tracks.csv`, `low_tracks.csv` | a place below a satellite; of large systems the first satellite only |
| `members_today.csv` | a satellite of a system, or one named beside them, and its orbit today |
| `beside_walker.csv` | a system and the fewest satellites of a Walker constellation for the same latitudes, with the distances of both |
| `figures/` | the nine figures, each with a JSON file that says how it was made |

- `turns`, `days`: the track closes after so many turns of the satellite, and of the Earth under its plane.
- `track_longitude_deg`: 0 to 360 / `turns`; for an ellipse it differs from the crossing of the equator by a constant.
- `band_deg`: the width within which the track stayed for 96 % of the sets. `chance`: how likely a satellite with any other
  turns per day holds some cycle as well. Only bands that are narrow enough
  are counted, so it cannot exceed about 0.029 for a satellite seen for 337 days, and 0.05 for one seen for 190. A value near
  that means "as bad as can be".
- `state`: working today by the catalogue, flown in the year but not working today, or left alone.
- `on_station`: the semi-major axis stayed within 50 km all year.
- `largest_step_m`: the largest change of the semi-major axis within about ten sets, beyond the usual.
- `tracks_within_share`: the narrowest arc that holds the tracks of all satellites, as a part of the distance between passes.
- `days_behind_first`: turns of the Earth until the satellite passes the same places as the first; negative if it is sooner ahead.
- `crossing_deg`: where the satellite crosses the equator northward, from 0 to 360 / `turns`. `moved_deg`: how far that ranges in 15 days.
- `num_days`: how long a shell was flown. What a short time makes unlike between longitudes goes away with more days.
- `orbit_height_km`: of the semi-major axis, so for an ellipse the middle between perigee and apogee.
- `num_needed`: satellites needed at once. "The satellite that counts" is the highest, or the one that makes up this number.
- `south_deg`, `north_deg`, `west_deg`, `east_deg` in `service.csv` are the outermost places served and not a box;
  `all_around_...` is where every longitude is served.
- `fewest_over_most`: mean satellites in view at the longitude that sees fewest, divided by that at the one that sees most.
- `..._middle`: the median over places and time of the distance to the highest satellite; `..._farthest` the largest.
- `status_2027`: CelesTrak's code; `+` operational, `P` partly, `B` backup, `-` not operational, `D` decayed.
- The names in capitals are the catalogue's. "OBJECT A" is a satellite without a published name.
