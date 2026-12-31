#include "physics/receive_antenna.hpp"

#include <math.h>  // j1 is POSIX, not C++

#include <algorithm>
#include <cmath>
#include <stdexcept>

#include "physics/array_pattern.hpp"
#include "physics/constants.hpp"
#include "physics/decibels.hpp"

namespace walkersim {

namespace {

/// The array is square and has as many elements as its gain needs; at least one.
double flat_array_relative_gain(double gain_dBi, const GroundUser& user, const Vector3& pointed_at,
                                const Vector3& other) {
  const double num_elements = from_dB(gain_dBi - ARRAY_ELEMENT_GAIN_dBi);
  const int elements_per_side = std::max(static_cast<int>(std::round(std::sqrt(num_elements))), 1);
  const Vector3 offset = subtract(other, pointed_at);
  const double field = array_factor(elements_per_side, dot(offset, user.east)) *
                       array_factor(elements_per_side, dot(offset, user.north));

  // The cosine of the angle from the zenith is the component along `up`.
  const double element = std::pow(dot(other, user.up) / dot(pointed_at, user.up), STEERING_LOSS_COS_EXPONENT);
  return field * field * element;
}

/// A circular aperture (3GPP TR 38.811, 6.4.1): 4 (J1(x) / x)^2 with x = k a sin(angle), and G = (k a)^2 for
/// the radius a. Beyond 90 degrees the dish is turned away, and the level of 90 degrees stands for the rest.
double dish_relative_gain(double gain_dBi, const Vector3& pointed_at, const Vector3& other) {
  const double cos_angle = std::max(dot(pointed_at, other), 0.0);
  const double sin_angle = std::sqrt(std::max(1 - cos_angle * cos_angle, 0.0));
  const double x = std::sqrt(from_dB(gain_dBi)) * sin_angle;
  if (x < 1e-6) return 1;
  const double field = 2 * ::j1(x) / x;
  return field * field;
}

}  // namespace

double relative_receive_gain(const ReceiveAntenna& antenna, const GroundUser& user, const Vector3& pointed_at,
                             const Vector3& other) {
  switch (antenna.kind) {
    case RxAntenna::flat_array:
      return flat_array_relative_gain(antenna.gain_dBi, user, pointed_at, other);
    case RxAntenna::dish:
      return dish_relative_gain(antenna.gain_dBi, pointed_at, other);
  }
  throw std::invalid_argument("unknown receive antenna");
}

}  // namespace walkersim
