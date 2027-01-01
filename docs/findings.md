# Findings for the paper and the report

For the author. What the new program found that touches the paper, the report, or the MATLAB code behind them. Nothing
has been changed in either text. Line numbers are those of `main.tex` in the paper repository (commit `80fed99`) and of
`sections/` in the report repository (`21d3118`), whose `Review.md` holds the reviews.

| Part | Answers |
|---|---|
| [A](#a-what-must-change-in-the-paper) | What must change in the paper before it is submitted again? |
| [B](#b-the-reviewers-points-one-by-one) | What can be answered to each reviewer? |
| [C](#c-what-changes-in-the-report) | What changes in the report? |
| [D](#d-what-was-wrong-in-the-matlab-code) | What was wrong in the MATLAB code, and which published numbers did it change? |
| [E](#e-good-to-know) | What else is worth knowing? |

**How sure is it?** "Covers" and "has a gap" are results of the exact check in [certificate.md](certificate.md). Every gap was
also found by the ordinary simulation, at the place and time that the check gives, so gaps are certain within the model of
circular orbits. That a design *covers* rests on a proof, which an independent referee
attacked with separate code and could not break for anything the paper uses ([certificate.md](certificate.md), "Independent check").
Where a finding rests
on one analysis that nobody has repeated, it says so.

## A. What must change in the paper

**1. 38 of the 71 published Walker Deltas have coverage gaps.** The gaps are small: the largest uncovered cap has a radius
of 0.34° (38 km), half of them less than 0.10° (11 km). At 19 heights another inclination or layout of the same size
covers. At the other 19 no design of the published size does, and up to 10 satellites more are needed.

- *Evidence:* `data/certificate/corrected_counts.csv`, all heights; [certificate.md](certificate.md), "Counts".
- *Do:* replace the Delta designs in Fig. 9 and Table 4. Of the four heights in the table, 500 km needs another
  inclination and 700 km needs 100 satellites instead of 96:

| Height (km) | Delta, paper | Delta that covers | Star, paper | Smallest half-stagger Star (finding 3) | Saving, paper | Saving of the last two |
|---|---|---|---|---|---|---|
| 500 | 161 (gap) | 161 | 168 | 168 | 4.2 % | 4.2 % |
| 700 | 96 (gap) | 100 | 102 | 102 | 5.9 % | 2.0 % |
| 1000 | 56 | 56 | 65 | 64 | 13.8 % | 12.5 % |
| 1200 | 42 | 42 | 52 | 48 | 19.2 % | 12.5 % |

**2. "4.6 million samples give 99 % confidence" is not true for these gaps.** The 2146 users of the last stage stand on 22
parallels, 1.4° apart. The gaps of a Walker constellation return at fixed latitudes, here in bands of at most 1.3° from
south to north, so a gap between two parallels is never seen. For 17 of the 38 designs the formula predicts that at least 99 % of the runs reject
them; on average 11 % did, and for 11 designs none.

- *Evidence:* `data/certificate/false_acceptance.csv`; [certificate.md](certificate.md), "Why the sampled test accepted designs with
  gaps".
- *Do:* delete the claim (lines 134, 191, 338 to 339, 426, 580, 705) and use the paragraph offered in
  [certificate.md](certificate.md), "What to write". It makes a stronger claim: a minimum without a confidence level. It is
  true of the corrected counts only, and of circular orbits only (finding 9).

**3. The advantage of the Delta is smaller than published.** The published saving of up to 19 % holds against the published
Star. Against the *near-polar Star* (the smallest Star with any number of planes at any equal distance, any one shift between
neighbours and any inclination from 80 to 100°; proven) the mean saving is 2.5 %. The Delta is larger at 18 of the 71 heights, equal at 15 and
smaller at 38. What remains is an advantage at height: from 900 km up the mean saving is 7.1 %, below 900 km the Delta
needs 1.1 % more. All Deltas here are those of the paper's grid: up to 25 planes, 70 to 80° in steps of 0.09°. With any
number of planes and any inclination the mean is 6.1 % ("Is it the global minimum?" in part B). Fixing the Star's shift at half a satellite spacing and its orbits at
90° (the *half-stagger Star*) changes little: it is larger than the near-polar Star at five heights only.

- *Evidence:* [baseline.md](baseline.md); `data/baseline/walker_star.csv` with `data/certificate/exact_delta_earth_axis.csv`.
- *Your decision:* which Star the paper compares with. In all rows but the first, the Deltas are the corrected ones.

| Compare with | Delta saves | Mean | Saves nothing at | What it costs |
|---|---|---|---|---|
| as published, with the published Deltas | -2.9 to 19.2 % | 7.4 % | 14 heights | 38 of the Deltas have gaps |
| the published formula | -5.0 to 19.2 % | 6.1 % | 20 | Fig. 7 stays, but reviewer 1 has already shown that the formula asks for too much at 1200 km |
| the exact formula | -5.9 to 19.2 % | 5.1 % | 23 | New Star numbers at 14 heights; does what reviewer 1 asks. A formula is still compared with a search |
| the smallest half-stagger Star | -8.3 to 12.5 % | 2.8 % | 32 | Two proven searches, but the Star has a fixed shift and polar orbits, while the Delta chooses both |
| the near-polar Star | -10.2 to 12.5 % | 2.5 % | 33 | Two proven searches. The Star chooses its spacing, shift and inclination without steps or a limit of planes; the Delta is held to the limits and steps of the paper's grid. The headline of 19 % is gone, and the conclusion has to say "from about 900 km" |

[baseline.md](baseline.md) recommends the last. The sentences to change are at lines 580 and 705.

**4. The street-of-coverage count is not a minimum.** At 14 of 71 heights the published formula asks for 1 to 6 satellites
more than the exact formula, and at 46 heights for more than the smallest half-stagger Star. So the numerical Stars below the
formula are not all false acceptances: 48 satellites in 4 planes cover at 1200 km. With the planes 48.57° apart, as the exact
formula has them, they have 0.017° to spare; 45.5° apart, 0.589°.

- *Evidence:* [baseline.md](baseline.md), "The formulas" and "Per height".
- *Do:* delete "any constellation with fewer satellites will have coverage gaps" and rewrite section III-E (line 615), the end
  of the abstract (134) and the conclusion (707). The search was not validated by this comparison; the exact check does that.

**5. All global Walker Deltas in Table 5 have gaps, and so do three of the four composites. Corrected numbers exist.**
For global coverage (0 to 90° N) the Deltas of 500, 285, 169 and 132 satellites leave caps of 0.12° to 1.3° radius
uncovered. Of the composites, only the 268 satellites at 700 km cover. The four Stars are right within their family: no
smaller half-stagger Star (finding 3) covers, whatever its plane spacing. Satellites:

| Height (km) | Star | Delta, paper | Delta, up to 25 planes | Delta, any | Composite, paper | Composite, up to 25 planes | Composite, any |
|---|---|---|---|---|---|---|---|
| 500 | 299 | 500 (gap) | **525** | 365 | 507 (gap) | **476** = 300 + 176 | 464 |
| 700 | 180 | 285 (gap) | **304** | 216 | 268 | **268** = 168 + 100 | 261 |
| 1000 | 112 | 169 (gap) | **175** | 131 | 160 (gap) | **158** = 102 + 56 | 157 |
| 1200 | 84 | 132 (gap) | **132**, another phasing | 99 | 128 (gap) | **132** = 84 + 48 | 125 |

"Up to 25 planes" has the paper's limit on the planes, and inclinations up to 82° at every height. The paper's limit of
80° cannot be kept: at 500 km an orbit below 80.3° never sees the pole, so the paper's 79° there cannot be global, with any
number of satellites. Up to 80°, 1000 km needs 176 satellites instead of 175; 700 and 1200 km stay the same. "Any" has no
limits; most of these Deltas have one satellite per plane.

- **The 268 satellites at 700 km cover narrowly.** The high-latitude shell (20 x 5, phasing 14, 79°) has a margin of
  only 0.0009° in the paper's axes of the year 2000, where the Earth's axis moves by up to 0.0062° in a year. So there
  it is proven for the start date, 1 June 2025, only. An independent agent found it covering on 13 dates over four
  years, which is no proof. About the Earth's own axis the margin is 0.002°, and the date does not matter. The corrected
  designs are given about that axis.
- **Some counts rest on almost nothing.** The 176 satellites of the high-latitude shell at 500 km cover with 0.0014° to
  spare, and the composites of 476 and 464 with them; the 216 at 700 km with 0.0008°. 0.001° is 110 m on the ground. The
  proof holds for any date, but only because the model leaves the motion of the Earth's axis out, up to 0.0062° a year. Other
  things that the model leaves out weigh more: a satellite 100 m lower, or a user 100 m above the ellipsoid, costs 0.001
  to 0.0016°, and a real orbit varies in height by 7 km (finding 9). So these are minima of the ideal model. A constellation
  that is to fly needs a reserve, and probably more satellites. Each generated table lists the margin of every design it
  states, in comment lines at its top.
- **The Star's lead stands.** It needs 15 to 18 % fewer satellites than the best of the others, without any limit. What
  the text says about the other two depends on the limits:
  - With up to 25 planes the composite needs as many satellites as the Delta (1200 km) or up to 12 % fewer.
  - With any number of planes the single Delta is the smaller one, by 17 to 21 %. Then "a similar number of satellites"
    (line 655) is wrong.
  - Up to 25 planes, but inclinations to 90°, the smallest "Delta" is a polar one with 7 to 15 planes: 375, 220, 135 and
    105 satellites. The limit of 82° is a choice, as reviewer 1 says of the inclination ranges.
- **What is proven:** each count is the minimum over all phasings and all inclinations within its limits, not only those
  of a grid. Covering 0 to 90° N is covering the globe, because half an orbit later every satellite is exactly opposite.
  For a composite this holds for each shell on its own band. Each covers its band alone, so the composite covers however
  the shells drift. The total is not proven to be a minimum: a shell also covers latitudes beyond its band, where it could
  relieve the other, and other latitudes than 54.6° for the division were not tried.
- *Evidence:* `data/reviewer_experiments/global/`; the README there has every setting and command. The gaps of the
  paper's designs were computed twice, confirmed by the simulation, and found by an independent agent with other code.
  The new designs were also checked with separate code. For any row of the paper's designs in
  `src/walkersim/plotting/figures/data/global_constellations.csv`:

  ```python
  from walkersim.exact_coverage.exact_check import Design, ZoneRequirement, check_exactly

  design = Design("delta", 1000e3, 77, num_planes=13, sats_per_plane=13, phasing=5)
  print(check_exactly(design, ZoneRequirement((0, 90), 20.0, "iau_2006")))  # lowest margin -0.13 degrees
  ```

- *Do:* replace the table (`walkersim figure table-global-constellations`; `--designs any-planes` and `--designs paper`
  give the other two) and Fig. 11 (`coverage-vs-population`). The caption names the limits. Keep the phasing and the
  decimals: at 81° instead of 80.82° the 176 satellites leave a hole of 0.1°.
- *Your decision:* which limits. One satellite per plane means a launch per plane, so a limit on the planes is
  reasonable, but the text must then not say "smallest Walker Delta" without it.

**6. The footnote to equation (6) gives a wrong error.** It says that geodetic latitude changes the circumference by less than
0.001 %. It is 0.22 % at 54.58° and 0.33 % at 80°. The conclusion survives, because another neglected effect cancels it to
within 0.07 % at the paper's latitude.

- *Evidence:* the exact factor is 1 / sqrt(1 - e² sin² λ), with e² = 0.00669; [baseline.md](baseline.md), "What each step of the
  published formula does".
- *Do:* correct the footnote (line 296), or drop it with the formula.

**7. The paper must name the propagator and the axes of the orbits.** They matter: at 920 km, 64 satellites cover if the
inclination counts from the Earth's own equator, and 68 are needed if it counts from the equator of the year 2000, as in
MATLAB's toolbox. The two are 0.14° apart in June 2025.

- *Evidence:* `corrected_counts.csv`, columns `delta_exact_earth_axis` and `delta_exact_year_2000_axes`. The port reproduces MATLAB's
  Earth-fixed positions to 9.8 mm with the second sentence below (`tests/reference/test_propagation.py`).
- *Your decision:* which axes. The Earth's own axis is what a designer means by "inclination", and the result does not depend on
  the calendar year. The axes of the year 2000 repeat the published set-up, but a "polar" orbit
  misses the pole, 19 heights of the Delta table change instead of 17, and the exact formula needs 52 satellites at 1200 km,
  because its 48 leave a gap there. (The same 48 with their planes 45.5° apart cover in these axes too, with 0.521° to spare.) The
  smallest Stars with free plane spacing were searched about the Earth's own axis only; in the axes of 2000 the best near-polar
  design has a gap at 15 of the 71 heights, so that comparison would have to be made again.
  - *Earth's own axis:* "Satellites move on circular two-body orbits. Inclination and ascending nodes refer to the Earth's true equator
    at the start time, and the Earth rotates uniformly about its axis at the rate of the Earth rotation angle (IERS Conventions 2010)."
  - *Year 2000, as published:* "Satellite positions are propagated as two-body Keplerian orbits in the Geocentric Celestial
    Reference Frame and transformed to the Earth-fixed frame with the IAU 2006/2000A precession-nutation model and the Earth
    rotation angle (IERS Conventions 2010), with UT1 set equal to UTC and polar motion neglected." This holds for stages 2 and
    3. Stage 1 turned the orbits about the Earth's own axis (finding 18).

**8. What the text says about Fig. 8 mostly holds.** The search was repeated for this figure. "4 to 23 planes, 3 to 17 satellites per
plane", "most within 72° to 80°" and "56 satellites at around 77°" are confirmed. Two details:

- "56 to 70 satellites" should be 56 to 69. MATLAB searched up to 69 completely; the points at 70 are leftovers of parallel workers
  ([figures.md](figures.md), note 2).
- A sampled search accepts designs with gaps here too: it found 567, of which 513 cover. The figure now shows those 513. With 56
  satellites they are 4 x 14, phasing 2, at 76.18° to 77.18°. The best is the paper's own 76.91°, with a margin of 0.19°.
- *Evidence:* `data/gridsearch/regional_delta_1000km_target500/passing_designs.csv`; for 56 satellites
  `data/certificate/exact_delta_earth_axis_designs.csv`. The exact check of the 567 designs and the exact search of the whole grid both give 513.

**9. The counts are minima of circular orbits, not of a constellation that flies.** With SGP4 a "1000 km" design at 75° flies 1.2 km
higher on average and varies from -7.4 to +7.0 km. A satellite 7 km lower loses 0.07° to 0.10° of footprint radius. The
best design of the proven size has a margin below 0.10° at 27 of 71 heights.

- *Evidence:* `test_report_figure_data.py` in `tests/plotting/figures/`; column `best_design_margin_deg` of `corrected_counts.csv`;
  [certificate.md](certificate.md), "What cannot be claimed".
- *Do:* say so among the limitations, and list the margin beside each design.

**10. Table 3 is plausible, but describes a search that you will probably not publish again.** The grid sizes in it are right. The
paper's stage counts and times cannot be checked, because the files that hold them are not in the repository. The package's own run by the
paper's rule comes close:

| | Paper | Package, paper's rule |
|---|---|---|
| Simulated in stages 1, 2, 3 | 807 391, 6 587, 1 974 | 715 284, 5 349, 1 903 |
| Designs accepted | 1 135 | 1 138 |
| Heights with the published size | | 70 of 71 (640 km: 120 instead of 110) |
| Time | 0.99 h, 16 workers, i9-13900K | 0.18 h, 2 threads, shared Xeon at 2.1 GHz |

So the published counts are what the published method gives. The method is what fails (findings 1 and 2): of the 1 138 designs, 310 have gaps.
The two runs differ in the start times, in the axes of stage 1, in one time step of stages 1 and 2, and in that the package does no work ahead of time.

- *Evidence:* `data/reviewer_experiments/paper_rule/`, made by `walkersim synthesize grid configs/delta_sweep_coverage_threshold.toml`;
  `walkersim figure table-filter-performance --sweep data/reviewer_experiments/paper_rule` prints the table; [figures.md](figures.md), note 3, for the grid sizes.
- *Do:* make the table from the final search (`walkersim figure table-filter-performance`). The search now decides every
  design exactly, and the sweep of all 71 heights takes 1.5 minutes on three processors (`data/sweeps/README.md`).

**11. "MATLAB toolkit" and the block diagram.** Once MATLAB leaves this repository, the text describes a program that is no longer
there. [figures.md](figures.md), "Text that names MATLAB", lists every line. The link in `refs.bib` points to the MATLAB release `v1.0.0`.

The abstract for the 2027 satellite workshop (`wsw_abstract/abstract.tex`) repeats the claims of findings 1 to 4 and has
numbers of an older sweep: "2 % more" and "98.4 %" where the paper has 3 % and 98.7 %.

## B. The reviewers' points, one by one

"Ready" means that the numbers or the text exist here. "Writing" means that the program has nothing to add.

| Point | Where it stands | What is left |
|---|---|---|
| **1**: novelty claim; earlier open tools; Flower constellations by integer programming | Writing | Position the paper against the works the reviewer names, and drop "first openly released" (192, 696, 711) |
| **1**: counts below the formula may be right; recompute the baseline exactly; verify with f_A = f_T = 1e-4 or the largest uncovered cap | Ready. The reviewer is right. All three were done, the cap for all time instead of per time step | Findings 3 and 4; reply text in [baseline.md](baseline.md). The strict sampled run still missed 6 of 38 gaps ([certificate.md](certificate.md), "Finer sampling") |
| **1**: describe the sampling grid; are neighbouring samples correlated? | Ready. Users: an equal-area grid of 7, 14 and 22 parallels in the three stages, all round the Earth and not only in the box of the text; time steps of 660 s. Correlation is the lesser problem: parallels are the wrong sample for gaps that follow parallels | Finding 2. With the exact check the question falls away |
| **1**: inclination ranges of Star and Delta are choices, not properties | Writing. The program takes any inclination for both. At 1000 km, 65 satellites work as a half-stagger Star down to 85.6° (finding 14) | Reword line 208 and the caption of Table 1 |
| **1**: shells with matched drift do exist | Writing | Rewrite line 629 |
| **1**: the remark on STK is misleading | Writing | Delete it (line 186) |
| **1**: link modules are announced, but no result uses them | The modules are now right by default (part D), but they rank nothing yet | Your decision: rank designs of equal size by a link result, or trim the abstract and section IV-B. A ranking is new work |
| **1**: composite count is an upper bound; shells are not independent | Ready. Each shell is now the proven minimum for its own band. Their sum is still an upper bound, so the reviewer is right: another division, a shell that covers some latitudes of the other, or shells with matched drift could need fewer | Finding 5. Say "the smallest shell for each of the two bands, divided at 54.6° N" |
| **1**: the problem is zonal, not regional | Ready. The reviewer is right. The searches always placed users all round the Earth, and the exact check uses the same argument | Say that only the latitudes matter |
| **1**: name the propagator | Ready | Finding 7 |
| **2**: name other commercial tools, such as FreeFlyer; cite work on traffic demand | Writing | |
| **3**: validate the 99 % with known gaps | Ready. It fails: a planted gap with f_A f_T = 1.0e-6 was found in 0 of 100 runs in one design and in 97 of 100 in another, where the formula says 99 | Finding 2 |
| **3**: is the complexity independent of the search space? | Partly ready. Each height must reject every smaller design: 53 613 at 1200 km, 341 325 at 500 km (`num_smaller` in `exact_delta_earth_axis.csv`). Allowing more satellites per plane than the optimum needs adds nothing; a finer inclination grid adds in proportion. Allowing more planes **changes the answer** (below) | Reword line 454: independent of the *upper* limits only as long as the optimum lies within them |
| **3**: validate the Deltas with more ground points and shorter steps | Ready. All 71 with 100 times the samples; the four table heights also with 10 s steps (`data/certificate/strict.csv`). 32 of the 38 designs with gaps were caught, and none of the other 33 | Finding 1 |
| **3**: other elevation limits, 10° and 30° | Ready. The advantage over the half-stagger Star depends on the limit: 15.5 % at 10°, 6.5 % at 20°, 0.4 % at 30° (any Delta) | "Other elevation limits" below |
| *likely next*: "is this really the global minimum?" | Ready. Of the paper's grid yes, of all Walker Deltas no | "Is it the global minimum?" below |

### Other elevation limits (reviewer 3)

**The advantage of the Delta depends on the elevation limit.** What decides is the size of a satellite's footprint: a
lower limit or a higher orbit makes it larger, and the Delta better. Mean over the 71 heights, smallest Delta against
smallest half-stagger Star (finding 3):

| Minimum elevation | Delta saves, any number of planes | Heights without a saving | Delta saves, up to 25 planes | Without |
|---|---|---|---|---|
| 10° | 15.5 % (3.1 to 25.6) | 0 | 12.8 % (0.0 to 23.1) | 5 |
| 20° | 6.5 % (0.0 to 16.1) | 7 | 3.0 % (-8.3 to 12.5) | 32 |
| 30° | 0.4 % (-6.9 to 8.4) | 39 | -6.3 % (-34.8 to 4.8) | 61 |

- **One curve for all three limits.** Drawn against the radius of the footprint, the points of the three limits fall on
  each other (`walkersim figure saving-vs-footprint`). The mean saving is -4 % below a radius of 9° (an angle at the
  Earth's centre), 2 % from 9 to 12°, 5 % from 12 to 15°, 11 % from 15 to 18°, 19 % from 18 to 20° and 22 % from 20 to 22°.
  Then it falls, to 14 % from 22 to 24°. Only the limit of 10° has footprints above 18°, so there it is not known whether
  other limits give the same.
- **For the paper:** "the advantage grows above 900 km" is a statement about 20°. The general one is: *for this region
  the Delta starts to pay off when a footprint has a radius of about 11°, and saves about a tenth from 15°.* The first
  is 600 km at a limit of 20°, 930 km at 30°, and below 500 km at 10°. The second is 930 km at 20° and 540 km at 10°; at
  30° it is not reached up to 1200 km.
- **Up to 25 planes is the paper's search space, and at 30° it is too small for low orbits.** At 500 km it gives 432
  satellites, against 349 with any number of planes and 330 for the Star. So compare the first column.
- The Stars here are half-stagger Stars: proven minima over all plane spacings, with a fixed shift and polar orbits. At
  20° the near-polar Star is known too. It is smaller at five of the 71 heights and lowers the mean saving from 6.5 to
  6.1 % (finding 3). At 10 and 30° it was not searched, so there the savings are upper limits.
  Against the exact formula the Delta saves more (`star_10deg/` and `star_30deg/`).
- *Evidence:* `data/reviewer_experiments/elevation_limits/`; `walkersim figure elevation-limits` and
  `table-elevation-limits`.

### Is it the global minimum?

A paragraph for the reply or the paper, for the region and 20°:

> The search space is discrete, so its minimum could miss a smaller constellation. We therefore also searched it
> without steps in inclination. The coverage margin changes by at most 1.02° per degree of inclination, so a gap found
> at one inclination rules out a range of inclinations around it, and a finite number of checks settles all of them.
> At the four altitudes of Table 4 the minimum does not change (161, 100, 56 and 42 satellites); over all 71 altitudes
> the step of 0.09° costs two satellites at 890 km and at 1040 km. The phasing is an integer and is searched
> completely. The limit of 25 planes does matter: without any limit on planes, satellites per plane or inclination,
> the smallest Walker Delta has 161, 99, 56 and 42 satellites, and at 53 of the 71 altitudes it has up to 11 fewer
> than ours, mostly with a single satellite in each plane. The reported counts are thus the minima for
> constellations of up to 25 planes with inclinations from 70° to 80°, to within the step of 0.09°.

| What could hide a smaller design | Does it? |
|---|---|
| Step of inclination, 0.09° | At 890 km (70 instead of 72 satellites) and 1040 km (54 instead of 56), with margins of 0.006° and 0.001°. At the four heights a step of 0.01° gives the same counts; the best margin grows by 0.020° (500 km), 0.019° (700), 0.003° (1000) and 0.006° (1200) |
| Range of inclination, 70 to 80° | At 660, 840 and 850 km, up to 5 satellites (81.9° and 80.3°) |
| 25 planes | At 53 heights together with the two above, up to 11 satellites. The largest gain in the table's heights is one satellite, at 700 km (99 x 1) |
| 25 satellites per plane | No. The smallest designs have at most 14 |
| Phasing | No, all whole numbers are tried |
| Constellations that are not Walker Deltas | Not searched. No claim is made about them |

- **Finding 3 gets milder.** Its table counts Deltas of the paper's grid. With any number of planes and any inclination the
  Delta never needs more satellites than the near-polar Star. It saves 0 to 16.1 %, 6.1 % on average, 10.1 % from 900 km up and
  3.0 % below, and nothing at 8 heights instead of 33.
- *Evidence:* `data/reviewer_experiments/grid/` for the first row, `elevation_limits/every_delta_20deg.csv` and
  `delta_in_ranges_20deg.csv` for the others. The proof is in `src/walkersim/synthesis/smallest/lasting_gaps.py`.
  Two referees attacked it with code of their own. The third derived the argument again and decided 580 random layouts over all
  their angles, without a disagreement; the seventh got the stored count at each of the 60 heights that it searched again
  ([certificate.md](certificate.md), "Independent check").

## C. What changes in the report

**12. The conclusions about the synthesis change as in the paper.** Findings 1 to 4 apply to `conclusion.tex` 14 to 16 and
`paper_extension.tex`:

- `conclusion.tex` 14, "proving the global optima are always found": they were not, at 19 heights.
- `conclusion.tex` 16, 700 km: 100 satellites in 20 planes instead of 96 in 12, so 2 % fewer than the Star and more than three times its
  6 planes. At 1000 km the smallest half-stagger Star has 64 satellites in 4 planes, as many planes as the Delta; the saving is 12.5 %.
- `paper_extension.tex` 85, section "Residual coverage gaps": Stars below the formula are explained as false acceptances. At 14
  heights they are real designs (finding 4). It is the Deltas that have the gaps.

**13. The throughput figures are about 7 times too high.** For users spread evenly, `cdf_uniform` prints a mean of 59.30 Mbit/s; the
same run gives 8.82 Mbit/s now. The 10th percentile falls from 11.02 to 1.95 Mbit/s. Two causes:

- *Too much power.* Every beam had the EIRP of one strongest beam, in which the steering loss is counted twice. So every beam exceeded the
  PFD target, by 2.7 dB at the edge and 10.0 dB straight down. With beams at the target the mean is 27.5 Mbit/s.
- *Too much band and too little interference.* Every beam used the whole band although three channels were in use, and only 15 beams of
  one satellite interfered (part D).
- *Evidence:* MATLAB's set-up, rebuilt from the package, gives every number printed in the figure. The code is in
  [deviations.md](deviations.md#how-the-link-effects-were-measured).
- *Do:* replace the figure (`walkersim figure throughput-uniform`), or say that the beams exceed the PFD target and use the whole band.
  `cdf_population` was made in the same way ([figures.md](figures.md), note 8). The ratios "10x" and "20x" between the two (`ntn_aspects.tex` 222) have not been checked;
  that needs the WorldPop raster.

**14. "Inclinations as low as 85°" for the Star at 1000 km needs another shift between the planes.** With neighbouring planes shifted by half
a satellite spacing, as in the report, 65 satellites cover at 85.6° for some distance between the planes, and have a gap at 85.5° for every
distance. With the best shift (0.41 of the spacing) 5 planes of 13 cover at 85° with 0.068° to spare, and down to 84.5°. The published design
formula asks for 70 satellites from 86.5° down, as the report's own figure shows.

- *Evidence:* `walkersim synthesize analytical --orbit-height-km 1000 --inclination-deg 86 --plane-spacing linearised` for the formula. The others are proven for every
  distance and shift, in steps of 0.1° of inclination. The results are not stored; this makes one of them again:

  ```python
  from walkersim.exact_coverage.exact_check import ZoneRequirement
  from walkersim.synthesis.smallest.best_angles import best_design
  from walkersim.synthesis.smallest.layouts import StarLayout

  half = 180 / 13  # degrees along the orbit; (0, 360 / 13) allows every shift
  layout = StarLayout(5, 13, spacing_range_deg=(0.01, 45), shift_range_deg=(half, half), inclination_range_deg=(85.5, 85.5))
  print(best_design(ZoneRequirement((54 + 35 / 60, 83 + 40 / 60), 20.0), 1000e3, layout))  # best=None: always a gap
  ```

- *Do:* in `paper_extension.tex` 117, write 86° for the design of the report, or name the shift that 85° takes.

**15. The interference snapshots stay right in what they show.** The worst place is still the corner between three beams. With all co-channel
beams of the serving satellite, the lowest SIR at Aalborg is -5.2 dB at reuse 1 and 4.6 dB at reuse 3, against -4.1 and 6.3 dB with
MATLAB's 15 beams of equal EIRP. The report's own satellite could not be identified ([figures.md](figures.md), note 10).

- *Evidence:* `walkersim figure interference-reuse-1` and `interference-reuse-3`; the old model as in [deviations.md](deviations.md).
- *Note:* the choice of the reuse factor changes with the band. In the Ku example, reuse 3 gave 78 Mbit/s against 46 for reuse 1. With the
  band divided it gives 25 against 41.

**16. The atmospheric loss figures follow an older edition of ITU-R P.618.** The current edition gives about 30 % less over the
Arctic: at Aalborg, 12 GHz and 20° elevation, 0.825 dB instead of 1.160 dB. Neither is a mistake.

- *Evidence and options:* [p618_comparison.md](p618_comparison.md). *Your decision:* the current edition (new figures, equal to today's MATLAB)
  or the older one (figures stay, and the text names P.618-13).

**17. Small corrections in the text.**

| Where | What |
|---|---|
| `ntn_aspects.tex` 84 | The sign: `G_max - 10 n log10(cos θ)` grows with the angle. It must be `+`, as in line 122 |
| `ntn_aspects.tex` 108 | The caption has (a) and (b) swapped |
| `ntn_aspects.tex` 280 | "Allocated bandwidth is split into three frequency bands", but the simulation gave every beam all of it (finding 13) |
| `ntn_aspects.tex` 313 | "Independent of the element count" holds for the gains towards neighbouring beams, not for the angles, which shrink as 1/N |
| `discussion.tex` 135 | "+10 dB PFD ... into a +10 kW power class": the report's own model gives 8.1 kW at 40 dBi, 9.7 kW at 42 dBi (`payload_power` in `plotting/figures/payload_power.py`) |
| `fig:fullbeams` | Shows 1417 beams. Since 26 May 2026 the grid reaches one beam radius further: 1507. The image is also mirrored against the simulation, with u to the east |

Which report figures look different when drawn again, and how, is in [figures.md](figures.md), "What exists in the port".

## D. What was wrong in the MATLAB code

[deviations.md](deviations.md) is the complete list. These are the ones that reached a published number, or nearly did.

**18. Errors behind the paper's numbers.**

| MATLAB | Effect on the paper |
|---|---|
| Users of the coverage test stand on common parallels | Findings 1 and 2: 38 designs with gaps |
| Stage 1 turned the orbits about the Earth's own axis, stages 2 and 3 read them in the axes of the year 2000 | A candidate was a slightly different constellation in stage 1: 2.4 to 4.6 % of the visibility samples differ. None of the corrected counts depends on it |
| The search for the Star starts one satellite per plane too high | One published count: 85 instead of 84 satellites at 820 km (Figs. 7, 9 and 10). In the exported cases 8 of 497 |
| One random start time, not recorded | Which design of the smallest size is listed is chance. At 1060 km the published 50 satellites have a gap, and the last stage rejects them from 56 of 100 start times |

**19. Errors behind the report's link figures.** Effects are in [deviations.md](deviations.md#link).

| MATLAB | Effect |
|---|---|
| Every beam at the EIRP of the strongest, which counts the steering loss twice (until 14 June 2026) | Finding 13 |
| Every beam uses the whole band at any reuse factor | Three times the throughput at reuse 3 |
| Interference from 15 beams of the serving satellite only | Mean SIR 1.7 dB too high in Ku and Ka band, 7 dB too high at 2.2 GHz |
| The beam pattern turns with each user's meridian | Wrong users share beams |

**20. Errors that came later, or stayed hidden.** They are in the MATLAB code as it is now, so any new figure from it would be wrong.

- Since 14 June 2026, `default_config.m` hands an EIRP density to a function that expects a PFD. Beams are 111 dB too strong, and the
  SNR is 94 to 124 dB. No figure of the report is known to be affected.
- One user more than 0.1° outside the P.618 table silently gives all users a flat 1 dB loss. The tables end 0.67° short of the region. Read
  from the code, not run.
- The reported PFD is 120 dB too low. Nothing else uses it.

## E. Good to know

**21. The new program and MATLAB agree where they should.** Given MATLAB's inputs, it reproduces the toolbox's Kepler positions, visible
satellites, link budget and search stages. The numbers are in `PLAN.md`, "How the port is checked".

**22. With SGP4, name the convention.** If the paper mentions SGP4, this describes what the toolbox and the package do: "Satellites are
propagated with SGP4 (Vallado et al., AIAA 2006-6753; WGS72 constants, no drag), taking the circular Walker elements as mean elements at
the start epoch, with the Kozai mean motion from Kepler's third law; positions are rotated to Earth-fixed axes by the IAU 1982 Greenwich
mean sidereal time, with UT1 = UTC and polar motion neglected."

**23. The paper's sweep is still in the git history.** `5ac575c:optimal_constellations.mat` holds all 71 designs and matches the
paper's Table 4. It is stored as `data/paper_delta_sweep.csv`.

**24. The map of people leaves out more than Canada.** The MATLAB code removes everybody west of 55° W below 75° N, whatever the region. That
includes a piece of Greenland's west coast. The effect on the report's population figures has not been measured, because it needs the
WorldPop raster.
