#include "physics/highest_satellite.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <limits>
#include <numeric>

#include "physics/constants.hpp"

namespace walkersim {

namespace {

/// Squared first eccentricity of the ellipsoid.
constexpr double ECCENTRICITY_SQUARED = EARTH_FLATTENING * (2 - EARTH_FLATTENING);

/// The satellites are taken in groups, and the highest of each place in the group is kept until the end. This
/// lets the compiler compute several satellites per instruction. How many affects only the speed.
constexpr std::size_t SATELLITES_PER_GROUP = 32;

}  // namespace

// With x the point, u its vertical, s the direction of the satellite and r the orbit radius:
//
//     sin(elevation) = (r u.s - u.x) / |r s - x|,       |r s - x|^2 = r^2 + |x|^2 - 2 r x.s
//
// u and x lie in the plane of the point's meridian, so of s only two parts count: the one along the Earth's
// axis, and the one away from the axis towards the meridian. The largest sine is found from its square with
// the sign kept, which spares a root per satellite.
double sine_of_highest_satellite(const SatellitePattern& pattern, const PointAndPhase& point) {
  const double sin_latitude = std::sin(point.latitude);
  const double cos_latitude = std::cos(point.latitude);
  const double normal_radius_m =
      EARTH_RADIUS_EQUATOR_m / std::sqrt(1 - ECCENTRICITY_SQUARED * sin_latitude * sin_latitude);
  const double point_from_axis_m = normal_radius_m * cos_latitude;
  const double point_along_axis_m = normal_radius_m * (1 - ECCENTRICITY_SQUARED) * sin_latitude;
  const double height_of_horizon_m = cos_latitude * point_from_axis_m + sin_latitude * point_along_axis_m;

  const double r = pattern.orbit_radius_m;
  const double sum_of_squares_m2 =
      r * r + point_from_axis_m * point_from_axis_m + point_along_axis_m * point_along_axis_m;

  // The phase turns the satellites. It is put on the axes instead, once for all satellites.
  const double cos_phase = std::cos(point.phase), sin_phase = std::sin(point.phase);
  const double cos_longitude = std::cos(point.longitude), sin_longitude = std::sin(point.longitude);
  const double now_x = cos_phase * cos_longitude, now_y = cos_phase * sin_longitude;
  const double later_x = sin_phase * cos_longitude, later_y = sin_phase * sin_longitude;

  std::array<double, SATELLITES_PER_GROUP> highest;  // squared sine with its sign
  std::array<double, SATELLITES_PER_GROUP> sum{};    // of all of them: not a number if one of them is not
  highest.fill(-1);
  const std::size_t num_sats = pattern.now_x.size();
  for (std::size_t first = 0; first < num_sats; first += SATELLITES_PER_GROUP) {
    const std::size_t count = std::min(SATELLITES_PER_GROUP, num_sats - first);
    for (std::size_t i = 0; i < count; ++i) {
      const std::size_t sat = first + i;
      const double from_axis = now_x * pattern.now_x[sat] + now_y * pattern.now_y[sat] +
                               later_x * pattern.later_x[sat] + later_y * pattern.later_y[sat];
      const double along_axis = cos_phase * pattern.now_z[sat] + sin_phase * pattern.later_z[sat];
      const double height_above_horizon_m =
          r * (cos_latitude * from_axis + sin_latitude * along_axis) - height_of_horizon_m;
      const double range_squared_m2 =
          sum_of_squares_m2 - 2 * r * (point_from_axis_m * from_axis + point_along_axis_m * along_axis);
      const double signed_square_of_sine =
          height_above_horizon_m * std::abs(height_above_horizon_m) / range_squared_m2;
      highest[i] = std::max(highest[i], signed_square_of_sine);
      sum[i] += signed_square_of_sine;
    }
  }
  if (std::isnan(std::accumulate(sum.begin(), sum.end(), 0.0))) {
    return std::numeric_limits<double>::quiet_NaN();
  }
  const double square = *std::max_element(highest.begin(), highest.end());
  return std::copysign(std::sqrt(std::abs(square)), square);
}

}  // namespace walkersim
