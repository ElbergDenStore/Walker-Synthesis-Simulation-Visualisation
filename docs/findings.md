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

6b. **With SGP4, a "1000 km" design does not fly at 1000 km.** The toolbox takes the circular elements as SGP4
   mean elements; a 1000 km, 75 degree design then flies 1.2 km higher on average and varies from -7.4 to
   +7.0 km. Sentence for the paper: "Satellites are propagated with SGP4 (Vallado et al., AIAA 2006-6753; WGS72
   constants, no drag), taking the circular Walker elements as mean elements in the GCRF at the start epoch,
   rotated into TEME, with the Kozai mean motion from Kepler's third law; TEME positions are rotated to
   Earth-fixed axes by the IAU 1982 Greenwich mean sidereal time, with UT1 = UTC and polar motion neglected."

## Link budget (report; the paper's abstract mentions these modules)

7. **Link results made through `default_config` are wrong.** The beam set-up receives the EIRP density (about
   -4 dBm/Hz) where it expects the PFD target (-115 dBW/m2/MHz). Beams come out about 111 dB too strong: SNR of
   94 to 124 dB, so every SINR is pure interference ratio. `plot_interference.m`, `compare_ue_distribution.m`
   and `plot_star_vs_delta_comparison.m` make the same call. Established from the code and from the exported
   runs.
   Effect on the six default runs at 1000 km (wrong beams to correct beams): mean SNR falls from about 120 dB
   to 9 dB in Ku band, 7.5 dB in Ka band and -9 dB at 2 GHz; mean SINR from 8.7 dB to 5.6 dB (Ku), 4.9 dB (Ka)
   and -9.5 dB (FR1); mean throughput by 31 % (Ku), 37 % (Ka) and 96 % (FR1). Mean SIR is unchanged at 8.2 to
   8.7 dB. Every link figure in the report made through these paths is noise-free in MATLAB and is not in the
   port.
   **The report's throughput CDFs were not made with that bug, but with every beam at one fixed power.** The
   bug exists only since commit `ea81309` (2026-06-14). Before it, `calculate_hexagonal_beams.m` treated a
   target above -50 as an EIRP density and gave it to every beam, and the stored `Config.mat` files confirm
   that every beam was at -11.966 dBm/Hz. That value counts the steering loss twice, so every beam exceeded the
   PFD target: by 2.7 dB at the outermost ring and by 10.0 dB straight down. The report's uniform-user CDF is
   reproduced to 0.01 in every printed number with that set-up (mean throughput 59.31 against 59.30 Mbit/s,
   command `walkersim figure throughput-uniform --all-beams-at-max-EIRP --seam-latitude-deg 0`). With the PFD
   target met by every beam, which is the default, the same run gives a mean of 27.60 Mbit/s and a 10th
   percentile of 5.02 against 11.02 Mbit/s: about half. So the report's CDF figures overstate throughput for a
   system that keeps the PFD limit. Lowest SIR at Aalborg also moves: -4.02 to -4.85 dB at reuse 1 and 6.23 to
   5.33 dB at reuse 3.
8. **The reported PFD is 120 dB too low** (`- 10 log10(1e6)` instead of `+`). Only the reported value; nothing
   else uses it.
9. **Full-region runs with P.618 used the flat 1 dB loss.** The tables end at 32.83 E, the region at 33.5 E,
   and one user outside sends every user to the fallback, with only a warning. Read from the code, not run.
10. **P.618 depends on the MATLAB release, because the ITU editions changed.** The repository's tables follow
    P.618-13, P.676-12 and P.840-8; MATLAB R2026b follows P.618-14, P.676-13 and P.840-9. Aalborg, 12 GHz, 20
    degrees, 1 %: 1.160 dB before, 0.825 dB now. The new cloud model takes 0.23 dB off and P.618-14 another
    0.10 dB, because it takes gas and cloud loss at 5 % of the year instead of 1 %. Over the Arctic region the
    older tables are about 40 % higher on average. Established: ITU-Rpy reproduces both data sets when set to
    the matching editions (0.0014 dB and 2e-7 dB). Not read: the ITU texts themselves (`itu.int` is blocked in
    the cloud). Detail and tables: `docs/p618_comparison.md`. **Which edition the paper uses is your choice.**

10a. **Beams are laid out in a frame that turns with each user.** `beam_gain_and_interference.m` computes the
    beam coordinates from the azimuth at the user, not at the satellite, so the beam pattern is rotated by the
    meridian convergence, differently for every user (median about 10 degrees, up to 142 in the example run).
    Near a pole, users hundreds of kilometres apart land in the same beam: all 35 shared-beam cells of the
    example Walker Star run are such artefacts (pairs 429 to 817 km apart at 83.67 N); with a frame fixed to
    the satellite there are none. With 2146 uniform users, 5071 cells share a beam instead of 3699.
    Established from the code and the exported runs. The port reproduces MATLAB; fixing it changes
    shared-beam results.
10b. **Throughput does not divide the band by the frequency reuse factor.** Every beam transmits the full
    bandwidth `B` whatever the reuse factor. That is right only if `B` is the bandwidth of one channel. The
    report says the "allocated bandwidth is split into three frequency bands"; read that way, throughput at
    reuse 3 is three times too high and transmit power per beam 4.77 dB too high (SNR, SIR and SINR are not
    affected). It can reverse the comparison of reuse factors: on the example geometry, reuse 3 gives 78 Mbit/s
    against 46 Mbit/s for reuse 1 as coded, but 26 against 46 with the band split.
10c. **Only the 15 nearest co-channel beams of the serving satellite count as interference**, and other
    satellites' beams never do. Counting all beams of the serving satellite raises interference by 0.9 dB on
    average (1.8 at most) at reuse 1 and by 1.7 dB (4.1 at most) at reuse 3, for a 1000 km grid.

## The numerical search (paper section III)

10d. **The port's search finds the paper's 1000 km design.** With the `regional_delta` preset and the real
    stage settings, the cheapest passing size is 56 satellites, the paper's number: 14 designs, all 4 x 14 with
    phasing 2 and inclination 76.00 to 77.18 degrees; the paper's 76.91 degrees is among them. 97 458 of
    863 136 candidates were evaluated in about 90 s on four shared cores (6 to 11 s with a minimum-size hint).
    The Walker Star search at 1000 km finds 4 x 16 = 64 where the analytical design has 65.
10e. **The listed inclination is an accident of timing in MATLAB.** Among equal-size passing designs MATLAB
    stores the one a worker happened to finish first. Any inclination in the passing band is equally valid;
    the paper could report the band instead of one value.

## Report text that does not match the equations

10f. The report says 65 satellites at 1000 km work down to 85 degrees inclination. The design equations need
    70 at 86.5 degrees and below; 65 holds from 86.75 degrees up. The report's own figure agrees with the
    equations.
10g. The report says +10 dB of PFD pushes the satellite "into a +10 kW power class". Its own power model gives
    8.0 kW at 40 dBi.
10h. The array-pattern caption says the result does not depend on the element count. The gains towards the
    neighbouring beams barely do, but the angles scale with one over the number of elements.
10i. MATLAB's beam map plots u to the east; the simulator uses u as north. The pattern on the ground is
    therefore mirrored between the report's beam figure and the simulation.
10j. The report's beams-on-Earth figure predates a change that extended the beam grid one beam radius past the
    coverage edge: it shows 1417 beams, the current code gives 1507.

10k. **The gridsearch figures (paper Fig. 8) are reproduced by a new search**: target 500 designs at 1000 km,
    502 found among 39 627 simulated candidates in about 200 s. Up to 69 satellites the same plane and
    satellite combinations, the same inclination bands (ends equal or one grid step away) and the same
    phasing values pass as in the paper's images. What the paper's text claims from them:
    - "between 4 and 23 planes, 3 to 17 satellites per plane": supported.
    - "56 to 70 satellites": 56 is supported. 70 was only partly searched in MATLAB (its cut-off was 69; the
      70-satellite points are most likely leftovers of parallel workers). Searched completely, 70 satellites
      gives 184 designs, including phasings the paper does not show. "56 to 69" is what was searched fully.
    - "most within 72 to 80 degrees": supported (500 of 502), but it is two separate ranges for most sizes,
      about 72 to 74.5 and 75 to 80 degrees; 57 and 65 satellites pass only in the lower one.
    - "minimum around 77 degrees with 56 satellites": supported; the band is 76.0 to 77.2 degrees.
    - 180 degree phasing: holds for all 56-satellite designs, but only 4-plane designs pass at 180 degrees.
10l. **Designs at the end of an inclination band pass or fail with the start time.** 22 candidates at or near
    band ends were run with 20 seeds each: those at the ends passed between 1 and 19 times of 20; designs
    inside a band passed 20 of 20. For 56 satellites, 77.18 degrees passes for 7 of 20 seeds; 76.09 to 77.09
    degrees is the safe band. This bears on the reviewers' question about the claimed 99 % confidence: a single
    pass of the detailed stage is not a 99 % statement for a design at the edge.

10m. **Report figures whose content changes, and text to check with them:**
    - `fig:cdf_uniform`, `fig:cdf_population`: every number; the "10x" and "20x" ratios need a run with the
      WorldPop raster.
    - `fig:BeamWorstFRF1`, `fig:BeamWorstFRF3`: other gains, position and time. The report's images do not
      come from the Delta in `plot_interference.m` (their satellite stands due north of Aalborg; no Delta or
      Star tried matches). That the worst case is at the beam edge still holds.
    - `fig:coverage_gap_1` to `_3`: an example gap replaces the unrecorded one; "three seconds" and "gap is
      closed" no longer fit.
    - `fig:elevation_hist`: now a probability density, which fits the caption. The caption of `fig:steering`
      has (a) and (b) swapped.
    - `tab:propagator`: no numerical-propagator row; two Kepler values change by 0.01 m.
    - `fig:satellite_utilization`, `fig:full_fov`, `fig:zoom_fov`: to be redone with the raster.

10n. **The whole Walker Delta sweep is reproduced: 70 of 71 altitudes give the paper's satellite count.** The
    port ran all 71 altitudes (500 to 1200 km) in 21 minutes on three shared cores. The one difference is
    1060 km: 52 against the paper's 50. The paper's design there (10 x 5, F = 6, 73.36 degrees) passes from only
    27 of 100 random start times; otherwise it misses one time step (99.953 %). At the four altitudes of the
    paper's comparison table, total, planes, satellites per plane and phasing are identical, and "3 % more to
    19 % fewer" is reproduced (-2.9 % to 19.2 %). The paper's exact design is among the port's passing designs
    at 65 of 71 altitudes; the other six pass from 30 to 75 % of start times. Eleven altitudes rest on one or
    two passing designs and could change with another seed (1150, 890, 850, 700, 680, 640, 610, 600, 580, 570,
    560 km). Results: `data/sweeps/regional_delta/`.
10o. **The numerical Walker Star search needs fewer satellites than the formula at 17 of 71 altitudes** (by 1
    to 6) and never more, as the paper says. At 1200 km it finds 4 x 12 = 48, reviewer 1's number, now
    supported by simulation at the search's confidence level (see point 3 for why it is marginal). Results:
    `data/sweeps/star/`. Read off the paper's Fig. 10, MATLAB's search was lower at 16 altitudes. The two searches
    differ at three: 720 km (paper 100, port 102), 990 km (65, 64) and 1070 km (60, 56).
10p. **The paper's filtering table, port against paper:** full grid 61 282 656 in both; candidates entering
    stage 1: 706 737 against 807 391; stage 2: 5 300 against 6 587; stage 3: 1 868 against 1 974; valid designs
    1 111 against 1 135; wall time 0.35 h on 3 threads of a shared 2.1 GHz Xeon against 0.99 h on 16 workers of
    an i9-13900K. The port evaluates fewer candidates because it does no speculative work (D10). Mean time per
    candidate and stage: 0.0028, 0.046 and 0.71 s against 0.014, 0.80 and 12.0 s.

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
