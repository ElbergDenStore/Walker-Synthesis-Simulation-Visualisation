#pragma once

#include <algorithm>
#include <cmath>
#include <numbers>

/// The pattern of a flat array of equal elements, half a wavelength apart: an array factor for each axis
/// times the pattern of one element. Satellites and flat user terminals both use it.
///
/// Offsets are differences of direction cosines, measured along the axes of the array.
namespace walkersim {

/// Field strength of a row of N elements relative to its beam's centre, `offset` away from the centre:
/// sin(N x) / (N sin(x)), with x = pi/2 times the offset.
/// machinery/channel_table.cpp has the same formula with fewer sines; change both together.
inline double array_factor(int num_elements, double offset) {
  if (offset == 0) return 1;
  const double x = std::numbers::pi / 2 * offset;
  return std::sin(num_elements * x) / (num_elements * std::sin(x));
}

/// Power gain of one element relative to its normal: cos(angle from the normal)^exponent. The offset from the
/// normal in (u, v) is the sine of that angle.
inline double element_gain(double u_offset, double v_offset, double cos_exponent) {
  const double cosine_squared = 1 - u_offset * u_offset - v_offset * v_offset;
  return std::pow(std::max(cosine_squared, 0.0), cos_exponent / 2);
}

}  // namespace walkersim
