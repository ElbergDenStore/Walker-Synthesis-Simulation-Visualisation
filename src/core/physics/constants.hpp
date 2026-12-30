#pragma once

#include <numbers>

/// Physical constants. `src/walkersim/constants.py` has the same values under the same names, and says where
/// each is used. `tests/test_constants.py` compares the two.
namespace walkersim {

constexpr double RADIANS_PER_DEGREE = std::numbers::pi / 180;

/// The WGS84 ellipsoid. Orbit heights are measured from its equatorial radius.
constexpr double EARTH_RADIUS_EQUATOR_m = 6378137.0;
constexpr double EARTH_FLATTENING = 1 / 298.257223563;
constexpr double EARTH_RADIUS_POLE_m = EARTH_RADIUS_EQUATOR_m * (1 - EARTH_FLATTENING);

constexpr double EARTH_GRAVITATIONAL_PARAMETER_m3_s2 = 3.986004418e14;
constexpr double EARTH_ROTATION_RATE_rad_s = 7.2921150e-5;

/// Greenwich mean sidereal time is this angle at J2000 (2000-01-01 12:00), plus the rate times the days
/// since.
constexpr double J2000_JULIAN_DATE = 2451545.0;
constexpr double GMST_AT_J2000_deg = 280.46061837;
constexpr double GMST_RATE_deg_per_day = 360.98564736629;

constexpr double SPEED_OF_LIGHT_m_s = 299792458.0;
/// Exact, by the definition of the kelvin.
constexpr double BOLTZMANN_J_K = 1.380649e-23;
/// The temperature at which noise figures are defined.
constexpr double NOISE_REFERENCE_TEMPERATURE_K = 290;
/// The gain of a single array element along its normal.
constexpr double ARRAY_ELEMENT_GAIN_dBi = 6.0;
/// The gain of a flat array falls as the cosine of the steering angle to this power.
constexpr double STEERING_LOSS_COS_EXPONENT = 1.5;

}  // namespace walkersim
