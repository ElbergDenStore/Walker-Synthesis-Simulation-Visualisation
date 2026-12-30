#include "propagation/earth_frame.hpp"

#include <erfa.h>

#include <array>
#include <cmath>
#include <stdexcept>

#include "physics/constants.hpp"

namespace walkersim {

namespace {

/// Greenwich mean sidereal time at a date: the angle from the inertial x axis to the Greenwich meridian.
/// The linear part of the IAU 1982 formula, as in MATLAB's fast_walker_ecef.
double greenwich_mean_sidereal_time_rad(const UtcEpoch& date) {
  const double days_since_J2000 = (date.julian_day - J2000_JULIAN_DATE) + date.day_fraction;
  return std::fmod(280.46061837 + 360.98564736629 * days_since_J2000, 360.0) * RADIANS_PER_DEGREE;
}

/// The sidereal time is evaluated at the epoch only; from there the Earth turns at EARTH_ROTATION_RATE_rad_s.
/// That rate is lower than the formula's by 8.5e-12 rad/s, about 5 m in a day at orbit height, so the same
/// instant counted from epochs a day apart gives positions about 5 m apart. MATLAB does the same.
Matrix3 gmst_rotation(const UtcEpoch& epoch, double seconds_since_epoch) {
  const double angle =
      greenwich_mean_sidereal_time_rad(epoch) + EARTH_ROTATION_RATE_rad_s * seconds_since_epoch;
  const double cosine = std::cos(angle);
  const double sine = std::sin(angle);
  return {{
      {cosine, sine, 0},
      {-sine, cosine, 0},
      {0, 0, 1},
  }};
}

/// Terrestrial Time minus UTC: 32.184 s plus the 37 leap seconds that apply since 2017. Terrestrial Time only
/// drives precession and nutation, which turn a low orbit by less than 0.1 mm per second of time, so
/// dates before 2017 and leap seconds still to come need no table.
constexpr double TERRESTRIAL_TIME_MINUS_UTC_s = 69.184;

/// The IAU 2006/2000A transformation from GCRS to ITRS, based on the celestial intermediate origin, as in the
/// IERS Conventions (2010), chapter 5. The series are ERFA's (third_party/erfa).
///
/// It uses no measured Earth orientation data, like the toolbox: UT1 is taken equal to UTC, and polar motion
/// (the 10 m or so that the Earth's crust wanders about the axis) is zero.
Matrix3 iau_2006_rotation(const UtcEpoch& epoch, double seconds_since_epoch) {
  constexpr double SECONDS_PER_DAY = 86400;
  const double day = epoch.julian_day;
  const double universal_time = epoch.day_fraction + seconds_since_epoch / SECONDS_PER_DAY;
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

}  // namespace

Matrix3 inertial_to_ecef(const EarthFrame& frame, double seconds_since_epoch) {
  switch (frame.model) {
    case EarthFrameModel::gmst:
      return gmst_rotation(frame.epoch, seconds_since_epoch);
    case EarthFrameModel::toolbox:
      return iau_2006_rotation(frame.epoch, seconds_since_epoch);
  }
  throw std::invalid_argument("unknown Earth frame model");
}

}  // namespace walkersim
