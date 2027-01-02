# The fewest satellites for one region from orbits that linger over it

Tables behind `docs/regional_ellipses.md`, which says what they mean and what is proven. All are calculated, made by `walkersim synthesize ellipses`.

`fewest.csv`, `widths.csv` and `walker.csv` take hours. They were made while the last parts of the program were being written, before its first commit `4d67d38`, and as far as is known by the code of that commit; later changes renamed functions and made one bound of the second proof slightly wider. The
other tables were made again from the commit that they name.

| File | One row is |
|---|---|
| `fewest.csv` | one of eight regions, a minimum elevation and a kind of orbit: the fewest satellites, and a design |
| `widths.csv` | the same for boxes between two latitudes that get wider |
| `walker.csv` | the smallest Walker constellation at one low height for the whole band of latitudes of a region |
| `gentlest.csv` | for a row of `fewest.csv` on ellipses of 12, 16 and 24 hours whose apogee stays: the roundest ellipse found with as many satellites. Empty where the known one is within 0.01 of it in eccentricity |
| `irregular.csv` | fewer satellites than in a row of `fewest.csv`, in any places on ellipses of one shape: the best arrangement found |
| `known.csv` | a real system as it flies, and the smallest that the search finds to keep a satellite as high |
| `in_use.csv` | a Walker constellation of `walker.csv` at 1000 km and 20 degrees: how much of its time a satellite serves the region |
| `figures/` | the figures, each with a JSON file that says how it was made |

**The region:** `south_deg` to `north_deg`, and `west_deg` to `east_deg`, in degrees east of Greenwich (west is negative). `min_elevation_deg`: how high a satellite must stand.

**What is asked and found**

- `orbit`: the time of one turn and what is open. `circle`: the inclination. `still apogee`: eccentricity and argument of perigee, at 63.43 or 116.57
  degrees, where the apogee stays over its latitude. `held apogee`: every inclination as well; the satellites have to hold the apogee.
- The document calls them "ellipse, apogee stays" and "ellipse, held".
- `num_sats`: empty if nothing was found. `at_least`: fewer were shown not to serve, but for what is in `undecided`: smaller layouts that were too close to
  call, each with the elevation that the best orbit found always keeps. For geostationary satellites `at_least` is 0 where no number is enough.
- `walker`: satellites / planes / phasing of a Walker pattern. `num_tracks`: on how many different ground tracks they fly.

- `serves` (`irregular.csv`): whether the arrangement is proven to serve.
- `system`, `what`, `source` (`known.csv`): the system; "as it flies" or "the smallest found"; the table in `data/real_regional/` or the publication that the orbit is from.

**The design.** Everything is given over the turning Earth, at one moment. Any moment will do: start the satellites like this whenever you like, and the picture over the Earth is the same from then on.

- `turns`, `days`: the track repeats after so many turns of the satellite, which take so many turns of the Earth under the orbital plane.
- `eccentricity`, `inclination_deg`, `argument_of_perigee_deg`: of every satellite. At 270 degrees the apogee is the northernmost point.
- `nodes_deg`: for each satellite, where its orbital plane crosses the equator northward at that moment, in degrees east of Greenwich. Values above 360 are not reduced: 411.18 is 51.18.
- `mean_anomalies_deg`: for each satellite, in the same order.
- `repeats_after_deg`: after so many degrees of mean anomaly, the satellites have taken each other's places.
- There is no column for the semi-major axis, because it follows from the track, the eccentricity and the inclination: `RepeatingEllipse(...).semi_major_axis_m` in `src/walkersim/geometry/repeating_ellipse.py`, which has the formula. `constellation_of(row)` in
  `src/walkersim/synthesis/regional_ellipses/tables.py` gives positions.
- `perigee_km`, `apogee_km`: lowest and greatest height above the equatorial radius, rounded.
- `apogee_turns_deg_per_year`: how fast the flattening turns the apogee if nothing holds it.
- In `fewest.csv` and `widths.csv` nodes and anomalies have ten digits. Each of these designs was proven again as it is stored.
- `always_above_deg`: proven. Every place of the region always has a satellite at least this high (rounded down).

**What it costs**

- `nearest_km`, `farthest_km`: distance from a place to the satellite that stands highest there. `delay_ms`: to the satellite and back to the ground at
  the longest distance. `extra_loss_dB`: free-space loss there, more than from 1000 km at the minimum elevation.
- `fastest_deg_per_min`: of a serving satellite across the sky. `serving_pct`: of the time of one satellite, while it stands highest over some place of
  the region. `in_view_pct`: while it is above the minimum elevation at the place that sees it least.

**Left alone** (SGP4 from 1 January 2027, no corrections, no drag; random places and moments)

- `sgp4_first_deg`, `sgp4_month_deg`, `sgp4_year_deg`: lowest elevation of the highest satellite during one repetition on the first day, after 30 days and
  after 365. -90 if a satellite is lost.
- `sgp4_lowest_height_km`: the lowest height seen. `sgp4_lost_day`: when a satellite has hit the ground. `sgp4_first_gap_day`: the first look, every 5 days,
  with a place below the minimum elevation. Empty if there was none in a year.

In `walker.csv`, `orbit_height_km` is the height, `kind` a Walker Delta or Star, and `walker` satellites / planes / phasing (without phasing where the constellation is a limit and not the result of the search; that of a Star is half its number of planes). `num_sats` is proven to cover, and `at_least` is a number below which nothing does. Where they are equal, it is the smallest.

In `in_use.csv`, `serving_pct` is as above, and `serving_at_once` how many satellites serve the region at a time, on average.
