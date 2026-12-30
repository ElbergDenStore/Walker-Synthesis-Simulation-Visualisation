#include "propagation/earth_frame.hpp"

#include <erfa.h>

#include <array>

#include "physics/constants.hpp"

namespace walkersim {

namespace {

/// Terrestrial Time minus UTC: 32.184 s plus the 37 leap seconds that apply since 2017. Terrestrial Time only
/// drives precession and nutation, which turn a low orbit by less than 0.1 mm per second of time, so
/// dates before 2017 and leap seconds still to come need no table.
constexpr double TERRESTRIAL_TIME_MINUS_UTC_s = 69.184;

}  // namespace

UniformRotation equator_of_date(const UtcEpoch& epoch) {
  return {eraEra00(epoch.julian_day, epoch.day_fraction), EARTH_ROTATION_RATE_rad_s};
}

Matrix3 inertial_to_ecef(const UniformRotation& earth, double seconds_since_epoch) {
  return turn_axes_about_z(earth.angle_at_epoch_rad + earth.rate_rad_s * seconds_since_epoch);
}

/// The IAU 2006/2000A transformation from GCRS to ITRS, based on the celestial intermediate origin, as in the
/// IERS Conventions (2010), chapter 5. The series are ERFA's (third_party/erfa).
///
/// It uses no measured Earth orientation data, like the toolbox: UT1 is taken equal to UTC, and polar motion
/// (the 10 m or so that the Earth's crust wanders about the axis) is zero.
Matrix3 inertial_to_ecef(const Iau2006& earth, double seconds_since_epoch) {
  constexpr double SECONDS_PER_DAY = 86400;
  const double day = earth.epoch.julian_day;
  const double universal_time = earth.epoch.day_fraction + seconds_since_epoch / SECONDS_PER_DAY;
  const double terrestrial_time = universal_time + TERRESTRIAL_TIME_MINUS_UTC_s / SECONDS_PER_DAY;

  // Precession and nutation: from axes fixed to the stars to axes with z along the Earth's axis of rotation.
  double celestial_to_intermediate[3][3];
  eraC2i06a(day, terrestrial_time, celestial_to_intermediate);

  // The daily turn about that axis.
  const double earth_rotation_angle_rad = eraEra00(day, universal_time);

  // From the axis of rotation to the axes of the Earth's crust. With zero polar motion, only a tiny drift of
  // the origin of longitude is left, 0.4 mm in 2025.
  double polar_motion[3][3];
  eraPom00(0, 0, eraSp00(day, terrestrial_time), polar_motion);

  double celestial_to_terrestrial[3][3];
  eraC2tcio(celestial_to_intermediate, earth_rotation_angle_rad, polar_motion, celestial_to_terrestrial);
  return {
      std::to_array(celestial_to_terrestrial[0]),
      std::to_array(celestial_to_terrestrial[1]),
      std::to_array(celestial_to_terrestrial[2]),
  };
}

Matrix3 inertial_to_ecef(const EarthFrame& earth, double seconds_since_epoch) {
  return std::visit([&](const auto& model) { return inertial_to_ecef(model, seconds_since_epoch); }, earth);
}

}  // namespace walkersim
