#include "propagation/earth_frame.hpp"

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

}  // namespace

Matrix3 inertial_to_ecef(const EarthFrame& frame, double seconds_since_epoch) {
  switch (frame.model) {
    case EarthFrameModel::gmst:
      return gmst_rotation(frame.epoch, seconds_since_epoch);
  }
  throw std::invalid_argument("unknown Earth frame model");
}

}  // namespace walkersim
