#pragma once

#include <numbers>

/// Physical constants, with the values the MATLAB code used.
namespace walkersim {

constexpr double RADIANS_PER_DEGREE = std::numbers::pi / 180;

/// The WGS84 ellipsoid. Orbit heights are measured from its equatorial radius.
constexpr double EARTH_EQUATORIAL_RADIUS_m = 6378137.0;
constexpr double EARTH_FLATTENING = 1 / 298.257223563;
constexpr double EARTH_POLAR_RADIUS_m = EARTH_EQUATORIAL_RADIUS_m * (1 - EARTH_FLATTENING);

constexpr double EARTH_GRAVITATIONAL_PARAMETER_m3_s2 = 3.986004418e14;
constexpr double EARTH_ROTATION_RATE_rad_s = 7.2921150e-5;

/// 2000-01-01 12:00, from which the Earth's rotation angle is counted.
constexpr double J2000_JULIAN_DATE = 2451545.0;

}  // namespace walkersim
