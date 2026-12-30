#include "physics/visibility.hpp"

#include <cmath>
#include <cstddef>
#include <limits>

#include "physics/constants.hpp"
#include "physics/geodesy.hpp"

namespace walkersim {

namespace {

/// The square with the sign of the value, so that a < b exactly when signed_square(a) < signed_square(b).
double signed_square(double value) { return value * std::abs(value); }

/// From the user to a satellite.
Vector3 line_of_sight(const SatellitePositions& satellites, std::size_t sat, const GroundUser& user) {
  return {satellites.x_m[sat] - user.position_m[0], satellites.y_m[sat] - user.position_m[1],
          satellites.z_m[sat] - user.position_m[2]};
}

/// The visibility rule: the satellite stands at or above the minimum elevation.
///
/// The sine of the elevation is (height above the horizon) / (slant range). The angle itself is not computed,
/// because this is the innermost loop: sine >= limit is the same as height^2 >= limit^2 * range^2, with
/// squares that keep their sign.
bool is_visible(const Vector3& sight_m, const GroundUser& user, double squared_sine_limit) {
  const double height_above_horizon_m = dot(sight_m, user.up);
  return signed_square(height_above_horizon_m) >= squared_sine_limit * dot(sight_m, sight_m);
}

double signed_square_of_sine(double angle_deg) {
  return signed_square(std::sin(angle_deg * RADIANS_PER_DEGREE));
}

}  // namespace

GroundUser ground_user(double latitude_deg, double longitude_deg) {
  const double sin_latitude = std::sin(latitude_deg * RADIANS_PER_DEGREE);
  const double cos_latitude = std::cos(latitude_deg * RADIANS_PER_DEGREE);
  const double sin_longitude = std::sin(longitude_deg * RADIANS_PER_DEGREE);
  const double cos_longitude = std::cos(longitude_deg * RADIANS_PER_DEGREE);
  return {
      .position_m = geodetic_to_ecef({latitude_deg, longitude_deg, 0}),
      .east = {-sin_longitude, cos_longitude, 0},
      .north = {-sin_latitude * cos_longitude, -sin_latitude * sin_longitude, cos_latitude},
      .up = {cos_latitude * cos_longitude, cos_latitude * sin_longitude, sin_latitude},
  };
}

int count_visible(const SatellitePositions& satellites, const GroundUser& user, double min_elevation_deg) {
  const double squared_sine_limit = signed_square_of_sine(min_elevation_deg);
  int num_visible = 0;
  for (std::size_t sat = 0; sat < satellites.x_m.size(); ++sat) {
    num_visible += is_visible(line_of_sight(satellites, sat, user), user, squared_sine_limit);
  }
  return num_visible;
}

ServingSatellite find_serving_satellite(const SatellitePositions& satellites, const GroundUser& user,
                                        double min_elevation_deg) {
  const double squared_sine_limit = signed_square_of_sine(min_elevation_deg);
  ServingSatellite serving;
  double smallest_range_squared = std::numeric_limits<double>::infinity();
  for (std::size_t sat = 0; sat < satellites.x_m.size(); ++sat) {
    const Vector3 sight_m = line_of_sight(satellites, sat, user);
    if (!is_visible(sight_m, user, squared_sine_limit)) continue;
    ++serving.num_visible;
    if (dot(sight_m, sight_m) < smallest_range_squared) {
      smallest_range_squared = dot(sight_m, sight_m);
      serving.satellite = static_cast<int>(sat);
    }
  }
  if (serving.num_visible == 0) return serving;

  const Vector3 sight_m = line_of_sight(satellites, serving.satellite, user);
  serving.slant_range_m = std::sqrt(smallest_range_squared);
  serving.elevation_deg = std::asin(dot(sight_m, user.up) / serving.slant_range_m) / RADIANS_PER_DEGREE;
  serving.azimuth_deg = std::atan2(dot(sight_m, user.east), dot(sight_m, user.north)) / RADIANS_PER_DEGREE;
  if (serving.azimuth_deg < 0) serving.azimuth_deg += 360;
  return serving;
}

}  // namespace walkersim
