# Atmospheric loss: which P.618 values?

The repository's MATLAB tables give about 40 % more loss than today's MATLAB on average, and up to 80 % more in
places. The other way round, today's MATLAB gives about 30 % less. This page says why, so that you can decide which values the paper and the report use. All numbers are for 1 % of the
year and a station at sea level.

**In short.** Nothing is broken. The older tables follow the previous editions of the ITU recommendations and
today's MATLAB (R2026b) follows the current ones. ITU-Rpy, the free Python package, reproduces both. Most of
the difference is cloud loss, which is about a quarter of what it was at Aalborg.

## The numbers

Total loss in dB at 20 degrees elevation. "Older" is what the older MATLAB release gives at the site.
Aalborg at 12 and 20 GHz is read from the stored study; the other values in that column are computed with
ITU-Rpy set to the previous editions, which matches the stored MATLAB data (next table).

| Site | 12 GHz older | R2026b | ITU-Rpy | 13.5 GHz older | R2026b | ITU-Rpy | 20 GHz older | R2026b | ITU-Rpy |
|---|---|---|---|---|---|---|---|---|---|
| Aalborg | 1.160 | 0.825 | 0.825 | 1.455 | 1.009 | 1.009 | 3.969 | 2.788 | 2.788 |
| Nuuk | 0.820 | 0.604 | 0.604 | 1.017 | 0.723 | 0.723 | 2.752 | 1.912 | 1.912 |
| Tromsø | 0.922 | 0.717 | 0.717 | 1.149 | 0.874 | 0.874 | 3.188 | 2.384 | 2.384 |
| Longyearbyen | 0.674 | 0.520 | 0.520 | 0.826 | 0.609 | 0.609 | 2.264 | 1.574 | 1.574 |
| Reykjavik | 0.947 | 0.701 | 0.701 | 1.171 | 0.841 | 0.842 | 3.155 | 2.238 | 2.239 |
| Madrid | 1.102 | 0.921 | 0.921 | 1.393 | 1.153 | 1.152 | 3.939 | 3.356 | 3.355 |
| Singapore | 4.807 | 3.431 | 3.431 | 6.112 | 4.362 | 4.362 | 14.551 | 10.649 | 10.649 |

At 2.2 GHz the editions differ by at most 0.03 dB.

## How well ITU-Rpy matches each MATLAB source

| MATLAB source | Points | Editions set in ITU-Rpy | Largest difference in total loss |
|---|---|---|---|
| R2026b (`p618.mat`): 7 sites, 4 frequencies, 5 elevations | 140 | P.618-14, P.676-13, P.840-9 | 0.0014 dB |
| Older Aalborg study: 2, 12, 20 GHz, 20 to 90 degrees | 213 | P.618-13, P.676-12, P.840-8 | 0.0000002 dB |
| Older Arctic table, 13.5 GHz | 28 890 | the same | 0.003 dB (97 % of points within 0.0001) |
| Older Arctic table, 20 GHz | 28 890 | the same | 0.007 dB (94 % of points within 0.0001) |

Sky temperature agrees too: within 0.03 K for R2026b and 0.00001 K for the Aalborg study. Its definition did
not change (275 K, scintillation left out), but it follows the loss.

The 0.81 dB for Aalborg quoted earlier came from ITU-Rpy's default, circular polarisation. MATLAB's default is
horizontal polarisation, which gives 0.825 dB. At 20 GHz it is 2.72 against 2.79 dB. The port uses MATLAB's.

## What makes the difference

Aalborg at 20 degrees, in dB, changing one edition at a time. Gases add directly; the rest combine as
sqrt((rain + clouds)² + scintillation²).

| 12 GHz | Gases | Clouds | Rain | Scintillation | Total |
|---|---|---|---|---|---|
| Previous editions (older MATLAB) | 0.245 | 0.478 | 0.359 | 0.370 | 1.160 |
| + new cloud model and maps (P.840-9) | 0.245 | **0.217** | 0.359 | 0.370 | 0.929 |
| + new gas model (P.676-13) | 0.245 | 0.217 | 0.359 | 0.370 | 0.929 |
| + P.618-14 (R2026b) | **0.228** | **0.109** | 0.359 | 0.370 | 0.825 |

| 20 GHz | Gases | Clouds | Rain | Scintillation | Total |
|---|---|---|---|---|---|
| Previous editions (older MATLAB) | 1.470 | 1.294 | 1.155 | 0.495 | 3.969 |
| + new cloud model and maps (P.840-9) | 1.470 | **0.585** | 1.155 | 0.495 | 3.279 |
| + new gas model (P.676-13) | **1.420** | 0.585 | 1.155 | 0.495 | 3.230 |
| + P.618-14 (R2026b) | **1.257** | **0.294** | 1.155 | 0.495 | 2.788 |

P.618-14 changes the exceedance: for any percentage below 5 %, it takes the gas and cloud loss exceeded in 5 %
of the year. P.618-13 took them at 1 %. It also uses new maps of surface weather (P.2145). Rain and
scintillation are the same in both.

## Over the Arctic region

Mean over the 3210 grid points of each older table, and the same points with the current editions.

| Elevation | 13.5 GHz older | current | older minus current | 20 GHz older | current | older minus current |
|---|---|---|---|---|---|---|
| 10° | 1.94 | 1.39 | -0.12 to 1.53 | 5.12 | 3.50 | -0.41 to 4.07 |
| 20° | 0.99 | 0.69 | -0.06 to 0.80 | 2.66 | 1.82 | -0.20 to 2.09 |
| 30° | 0.68 | 0.47 | -0.04 to 0.55 | 1.84 | 1.27 | -0.13 to 1.43 |
| 60° | 0.39 | 0.27 | -0.02 to 0.32 | 1.08 | 0.75 | -0.08 to 0.83 |
| 90° | 0.34 | 0.23 | -0.02 to 0.28 | 0.94 | 0.64 | -0.07 to 0.72 |

## What is certain and what is not

Established by calculation:

- The older MATLAB numbers are those of P.618-13, P.676-12, P.840-7 or -8 (which give the same numbers here)
  and P.837-7. P.618-12 in place of -13, or P.840-6, fits as well (to 0.000002 dB). All other combinations of
  the editions ITU-Rpy has miss the Aalborg study by at least 0.002 dB.
- R2026b's total uses the 5 % values. The gas and cloud losses it *reports* are the 1 % values, so its four
  parts do not add up to its total (they exceed it by up to 1.05 dB). Do not quote those parts next to the total.

Likely, not confirmed:

- The older data were made with a MATLAB release before R2026a. The files do not record the release.
- The few points of the Arctic tables that differ by up to 0.007 dB. The cause was not looked for.

Not checked: the text of the recommendations, because the ITU's site cannot be reached from here. That P.618-14
prescribes the 5 % rule rests on MATLAB and ITU-Rpy both doing it, and on ITU-Rpy's reference to its section 2.5.

## Your decision

1. **Current editions (recommended).** Generate the tables with ITU-Rpy, which takes 2 seconds for the Arctic
   region. They equal today's MATLAB, can be cited as ITU-R P.618-14, and need no licence. Report figures
   made from the older tables change: the P.618 map and the Aalborg study.
2. **Keep the older tables.** Published figures stay as they are, but the text should then name P.618-13.
   The older values are the more pessimistic: 0.33 dB at Aalborg, 12 GHz and 20 degrees; 1.18 dB at 20 GHz.

Do not mix the two in one figure. Until you decide, `data/p618/` holds only the older tables. The numbers on
this page come from `uv run python -m tools.compare_p618_sources`.
