# What the port found that matters for the paper and the report

Collected while porting. Each point says what was found, how sure it is, and what it touches. Nothing here
has been changed in the paper or the report; these are for the author to decide on.

## The analytical Walker Star baseline (paper section II-A, comparison table)

1. **The search for the number of planes starts one too high.** `calculate_walker_star.m` begins at
   `ceil(pi/lambda_max) + 1`. For the paper's case at 820 km it returns 85 satellites (5 x 17) where the same
   equations allow 84 (6 x 14). 9 of the 497 feasible exported cases are affected. Established by exhaustive
   search with the same equations. The port keeps MATLAB's behaviour by default so that numbers match.
2. **The footnote to equation (6) understates the error.** It puts the error from using geodetic latitude
   below 0.001 %. Computed: 0.22 % at 54.58 degrees and 0.33 % at 80 degrees, on the optimistic side. With the
   correct circumference the paper's case needs 75 instead of 70 satellites at 910 km and 70 instead of 65 at
   970 km. Established by calculation; not yet checked by simulation.
3. **Reviewer 1's 48 satellites at 1200 km is reproduced, but it is marginal.** An exact spherical plane
   spacing (now an option, `plane_spacing="exact_spherical"`) gives 4 x 12 = 48 against the paper's 4 x 13 = 52.
   The margin is 2.985 against a limit of 3 when 54.583 degrees is taken as latitude on a sphere; with the
   geocentric latitude (54.401 degrees) the same formula gives 52. A brute-force check on a sphere found
   4 x 12 still covering, by about 0.0002 degrees. Do not quote 48 without a simulation on the ellipsoid.
   The exact spacing needs fewer satellites at 21 of 71 altitudes and never more.
4. **Inclined Walker Stars are simulated with a wider seam than they are designed for.** The design subtracts
   the track drift from the seam; the code that places the planes does not. At 1000 km and 87 degrees: 25.5
   degrees placed, 18.4 designed. Polar designs, which the paper uses, are not affected. The report's
   inclined-star figure is.

## Frames and propagators (reviewer 1 asked which propagator was used)

5. **Stage 1 and stages 2 to 3 of the gridsearch ran in different Earth frames.** The fast propagator rotates
   by sidereal time only; the toolbox applies precession as well. Positions differ by 43 to 47 km, a fixed
   rotation of about 0.35 degrees. Worst-user coverage barely moves (98.47 against 98.40 % in one case), but 2
   to 5 % of individual visibility samples differ. The MATLAB validator's 1 km bound does not hold.
6. **The toolbox's two-body propagator is plain Kepler motion**: the port reproduces its inertial positions to
   2.5e-7 m over 24 hours.
6a. **What the toolbox does is now identified**, and can be stated in the paper: "Satellite positions are
   propagated as two-body Keplerian orbits in the Geocentric Celestial Reference Frame and transformed to the
   Earth-fixed frame with the IAU 2006/2000A precession-nutation model and the Earth rotation angle (IERS
   Conventions 2010), with UT1 set equal to UTC and polar motion neglected." The port reproduces MATLAB's
   Earth-fixed positions with this to 9.8 mm. It holds for runs with the toolbox backend (stages 2 and 3);
   stage 1 used the simple sidereal rotation. No Earth orientation data is used, so the frame is about 50 m
   per 0.1 s of UT1-UTC away from the true Earth, which does not matter for coverage statistics.

## Link budget (report; the paper's abstract mentions these modules)

7. **Link results made through `default_config` are wrong.** The beam set-up receives the EIRP density (about
   -4 dBm/Hz) where it expects the PFD target (-115 dBW/m2/MHz). Beams come out about 111 dB too strong: SNR of
   94 to 124 dB, so every SINR is pure interference ratio. `plot_interference.m`, `compare_ue_distribution.m`
   and `plot_star_vs_delta_comparison.m` make the same call. Established from the code and from the exported
   runs.
8. **The reported PFD is 120 dB too low** (`- 10 log10(1e6)` instead of `+`). Only the reported value; nothing
   else uses it.
9. **Full-region runs with P.618 used the flat 1 dB loss.** The tables end at 32.83 E, the region at 33.5 E,
   and one user outside sends every user to the fallback, with only a warning. Read from the code, not run.
10. **P.618 depends on the MATLAB release.** Aalborg, 12 GHz, 20 degrees, 1 %: R2026b gives 0.83 dB, the
    repository's older study 1.16 dB, ITU-Rpy 0.81 dB. Task 15 writes `docs/p618_comparison.md`.

## Data and reproducibility

11. **The paper's Walker Delta sweep is recoverable from git history** (`5ac575c:optimal_constellations.mat`):
    all 71 designs, matching the paper's comparison table and its "3 % more to 19 % fewer". Its run folders span
    about 4.2 hours against the paper's 0.99 hours, so the paper's timings and stage counts come from a later
    run that is not stored anywhere found.
12. **The global-coverage Delta column cannot be regenerated from the presets.** `global_delta` covers 0 to 30
    degrees north, and the stored global file carries the low-latitude configuration.
13. **The workshop abstract's numbers differ from the paper's**: "98.4 %" and "2 % more" against 98.7 % and 3 %.
14. **Population users:** a hard-coded mask removes everything west of 55 W (75 W above 75 N), which also
    removes the rest of the Americas and part of Greenland's west coast, whatever the region.
