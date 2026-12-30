#include "physics/visibility.hpp"

#include <algorithm>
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

/// The elevation whose sine is `sine`. For a satellite straight overhead rounding can make that a little more
/// than 1.
double elevation_from_sine_deg(double sine) { return std::asin(std::min(sine, 1.0)) / RADIANS_PER_DEGREE; }

/// Elevation of the satellite that stands highest above the user's horizon, visible or not.
double highest_elevation_deg(const SatellitePositions& satellites, const GroundUser& user) {
  double highest_sine = -1;
  for (std::size_t sat = 0; sat < satellites.x_m.size(); ++sat) {
    const Vector3 sight_m = line_of_sight(satellites, sat, user);
    highest_sine = std::max(highest_sine, dot(sight_m, user.up) / std::sqrt(dot(sight_m, sight_m)));
  }
  return elevation_from_sine_deg(highest_sine);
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

std::optional<UncoveredUser> find_deepest_gap(const SatellitePositions& satellites,
                                              std::span<const GroundUser> users, double min_elevation_deg) {
  const double squared_sine_limit = signed_square_of_sine(min_elevation_deg);
  const auto sees = [&](const GroundUser& user, std::size_t sat) {
    return is_visible(line_of_sight(satellites, sat, user), user, squared_sine_limit);
  };

  const std::size_t num_sats = satellites.x_m.size();
  std::optional<UncoveredUser> deepest;
  // One visible satellite is enough. Neighbours mostly see the same one, so the satellite that covered the
  // previous user is tried first.
  std::size_t last_seen = 0;
  for (std::size_t ue = 0; ue < users.size(); ++ue) {
    if (last_seen < num_sats && sees(users[ue], last_seen)) continue;
    std::size_t sat = 0;
    while (sat < num_sats && !sees(users[ue], sat)) ++sat;
    if (sat < num_sats) {
      last_seen = sat;
      continue;
    }
    const double best_elevation_deg = highest_elevation_deg(satellites, users[ue]);
    if (!deepest || best_elevation_deg < deepest->best_elevation_deg) deepest = {ue, best_elevation_deg};
  }
  return deepest;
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
  serving.elevation_deg = elevation_from_sine_deg(dot(sight_m, user.up) / serving.slant_range_m);
  serving.azimuth_deg = std::atan2(dot(sight_m, user.east), dot(sight_m, user.north)) / RADIANS_PER_DEGREE;
  if (serving.azimuth_deg < 0) serving.azimuth_deg += 360;
  return serving;
}

}  // namespace walkersim
