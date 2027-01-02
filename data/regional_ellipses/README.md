# The fewest satellites for one region from orbits that linger over it

Tables behind `docs/regional_ellipses.md`, which says what they mean and what is proven. All are calculated, made by `walkersim synthesize ellipses`. The
rows were made over some hours while the last parts of the program were being written.

| File | One row is |
|---|---|
| `fewest.csv` | one of eight regions, a minimum elevation and a kind of orbit: the fewest satellites, and a design |
| `widths.csv` | the same for boxes between two latitudes that get wider |
| `walker.csv` | the smallest Walker constellation in low orbit for the whole band of latitudes of a region |
| `gentlest.csv` | for a row of `fewest.csv` on ellipses of 12, 16 and 24 hours: the roundest ellipse with as many satellites. Empty where the known one is within 0.01 of it in eccentricity |
| `irregular.csv` | one satellite fewer than in a row of `fewest.csv`, in any places on ellipses of one shape: the best arrangement found |
| `known.csv` | a real system as it flies, and the smallest that the search finds to keep a satellite as high |
| `figures/` | the figures, each with a JSON file that says how it was made |

**What is asked and found**

- `orbit`: the time of one turn and what is open. `circle`: the inclination. `still apogee`: eccentricity and argument of perigee, at 63.43 or 116.57
  degrees, where the apogee stays over its latitude. `held apogee`: every inclination as well; the satellites have to hold the apogee.
- `num_sats`: empty if nothing was found. `at_least`: fewer were shown not to serve, but for what is in `undecided`: smaller layouts that were too close to
  call, each with the elevation that the best orbit found always keeps.
- `walker`: satellites / planes / phasing of a Walker pattern. `num_tracks`: on how many different ground tracks they fly.

**The design**

- `turns`, `days`: after which the track repeats. `perigee_km`, `apogee_km`: lowest and greatest height above the equatorial radius.
  `apogee_turns_deg_per_year`: how fast the flattening turns the apogee if nothing holds it.
- `nodes_deg`: for each satellite, the longitude of its northward crossing of the equator. `mean_anomalies_deg`: its mean anomaly. Both at one moment.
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

In `walker.csv`, `num_sats` is proven to cover, and `at_least` is a number below which nothing does. Where they are equal, it is the smallest.
