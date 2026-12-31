#pragma once

#include "physics/vectors.hpp"
#include "propagation/utc_epoch.hpp"

namespace walkersim {

/// From TEME, the inertial axes in which SGP4 works, to Earth-fixed axes: one turn about z by Greenwich mean
/// sidereal time.
///
/// TEME ("true equator, mean equinox") has z along the Earth's axis of the day, like `equator_of_date`, so
/// precession and nutation are already in SGP4's positions. Its x axis lies elsewhere on the equator, near
/// the equinox of the day, from which Greenwich mean sidereal time is counted; the Earth rotation angle
/// counts from a point 0.33 degrees away in 2025.
///
/// The sidereal time is the full IAU 1982 formula, the one SGP4 is defined with (Vallado et al., AIAA
/// 2006-6753, appendix C). UT1 is taken equal to UTC and polar motion, about 10 m, is left out.
Matrix3 teme_to_ecef(const UtcEpoch& epoch, double seconds_since_epoch);

}  // namespace walkersim
