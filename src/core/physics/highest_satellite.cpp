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

/// The satellites are taken in groups, and the highest of each place in the group are kept until the end.
/// This lets the compiler compute several satellites per instruction. How many affects only the speed. It is
/// a power of two, so that a group can be halved until one is left.
constexpr std::size_t SATELLITES_PER_GROUP = 32;

/// One number for each place in a group.
using Group = std::array<double, SATELLITES_PER_GROUP>;

/// The highest values of each place in the group: `highest[0]` the highest, `highest[1]` the second, and so
/// on. Only the first `rank` of them are used.
using HighestOfEachPlace = std::array<Group, LARGEST_RANK>;

/// Puts one new value per place where it belongs among the highest ones, and the lowest one drops out.
void insert(Group& value, std::size_t count, HighestOfEachPlace& highest, int rank) {
  for (int row = 0; row + 1 < rank; ++row) {
    const Group kept = highest[row];
    for (std::size_t i = 0; i < count; ++i) {
      highest[row][i] = std::max(kept[i], value[i]);
      value[i] = std::min(kept[i], value[i]);  // goes on to the next row
    }
  }
  Group& last_row = highest[rank - 1];
  for (std::size_t i = 0; i < count; ++i) last_row[i] = std::max(last_row[i], value[i]);
}

/// The largest value of a group, found by comparing one half with the other until one value is left.
double largest(Group values) {
  for (std::size_t half = SATELLITES_PER_GROUP / 2; half > 0; half /= 2) {
    for (std::size_t i = 0; i < half; ++i) values[i] = std::max(values[i], values[i + half]);
  }
  return values[0];
}

/// The value of this rank among all places together. The largest value left is always the first one left at
/// some place. It is taken away `rank` - 1 times, and the next one of its place moves up.
double value_of_rank(HighestOfEachPlace& highest, int rank) {
  Group& first_left = highest[0];
  std::array<int, SATELLITES_PER_GROUP> num_taken{};
  for (int taken = 1; taken < rank; ++taken) {
    const std::size_t place =
        std::find(first_left.begin(), first_left.end(), largest(first_left)) - first_left.begin();
    first_left[place] = highest[++num_taken[place]][place];
  }
  return largest(first_left);
}

}  // namespace

// With x the point, u its vertical, s the direction of the satellite and r the orbit radius:
//
//     sin(elevation) = (r u.s - u.x) / |r s - x|,       |r s - x|^2 = r^2 + |x|^2 - 2 r x.s
//
// u and x lie in the plane of the point's meridian, so of s only two parts count: the one along the Earth's
// axis, and the one away from the axis towards the meridian. The sines are compared by their squares with the
// sign kept, which spares a root per satellite.
double sine_of_highest_satellite(const SatellitePattern& pattern, const PointAndPhase& point, int rank) {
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

  HighestOfEachPlace highest;  // squared sines with their sign
  for (int row = 0; row < rank; ++row) highest[row].fill(-1);
  Group signed_square_of_sine;
  Group sum{};  // of all of them: not a number if one of them is not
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
      signed_square_of_sine[i] = height_above_horizon_m * std::abs(height_above_horizon_m) / range_squared_m2;
      sum[i] += signed_square_of_sine[i];
    }
    insert(signed_square_of_sine, count, highest, rank);
  }
  if (std::isnan(std::accumulate(sum.begin(), sum.end(), 0.0))) {
    return std::numeric_limits<double>::quiet_NaN();
  }
  const double square = value_of_rank(highest, rank);
  return std::copysign(std::sqrt(std::abs(square)), square);
}

}  // namespace walkersim
