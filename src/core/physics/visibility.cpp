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

/// Why a user has no satellite, from all satellites, usable or not.
UncoveredUser describe_gap(const SatellitePositions& satellites, std::size_t ue, const GroundUser& user,
                           double squared_sine_limit) {
  double highest_sine = -1;
  int num_in_view = 0;
  for (std::size_t sat = 0; sat < satellites.x_m.size(); ++sat) {
    const Vector3 sight_m = line_of_sight(satellites, sat, user);
    highest_sine = std::max(highest_sine, dot(sight_m, user.up) / std::sqrt(dot(sight_m, sight_m)));
    num_in_view += is_visible(sight_m, user, squared_sine_limit);
  }
  return {ue, elevation_from_sine_deg(highest_sine), num_in_view};
}

/// What one user sees.
ServingSatellite find_serving_satellite(const SatellitePositions& satellites, const GroundUser& user,
                                        double squared_sine_limit) {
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

}  // namespace

GroundUser ground_user(double latitude_deg, double longitude_deg, double height_m) {
  const double sin_latitude = std::sin(latitude_deg * RADIANS_PER_DEGREE);
  const double cos_latitude = std::cos(latitude_deg * RADIANS_PER_DEGREE);
  const double sin_longitude = std::sin(longitude_deg * RADIANS_PER_DEGREE);
  const double cos_longitude = std::cos(longitude_deg * RADIANS_PER_DEGREE);
  return {
      .position_m = geodetic_to_ecef({latitude_deg, longitude_deg, height_m}),
      .east = {-sin_longitude, cos_longitude, 0},
      .north = {-sin_latitude * cos_longitude, -sin_latitude * sin_longitude, cos_latitude},
      .up = {cos_latitude * cos_longitude, cos_latitude * sin_longitude, sin_latitude},
  };
}

std::vector<std::uint8_t> satellites_seen_by_stations(const SatellitePositions& satellites,
                                                      std::span<const GroundStation> stations) {
  std::vector<std::uint8_t> is_seen(satellites.x_m.size(), 0);
  for (const GroundStation& station : stations) {
    const double squared_sine_limit = signed_square_of_sine(station.min_elevation_deg);
    for (std::size_t sat = 0; sat < is_seen.size(); ++sat) {
      const Vector3 sight_m = line_of_sight(satellites, sat, station.place);
      if (is_visible(sight_m, station.place, squared_sine_limit)) is_seen[sat] = 1;
    }
  }
  return is_seen;
}

std::vector<int> count_visible(const SatellitePositions& satellites, std::span<const GroundUser> users,
                               double min_elevation_deg) {
  const double squared_sine_limit = signed_square_of_sine(min_elevation_deg);
  std::vector<int> num_visible;
  num_visible.reserve(users.size());
  for (const GroundUser& user : users) {
    int count = 0;
    for (std::size_t sat = 0; sat < satellites.x_m.size(); ++sat) {
      count += is_visible(line_of_sight(satellites, sat, user), user, squared_sine_limit);
    }
    num_visible.push_back(count);
  }
  return num_visible;
}

std::optional<UncoveredUser> find_deepest_gap(const SatellitePositions& satellites,
                                              const SatellitePositions& usable,
                                              std::span<const GroundUser> users, double min_elevation_deg) {
  const double squared_sine_limit = signed_square_of_sine(min_elevation_deg);
  const auto sees = [&](const GroundUser& user, std::size_t sat) {
    return is_visible(line_of_sight(usable, sat, user), user, squared_sine_limit);
  };

  const std::size_t num_usable = usable.x_m.size();
  std::optional<UncoveredUser> deepest;
  // One usable satellite in view is enough. Neighbours mostly see the same one, so the satellite that covered
  // the previous user is tried first.
  std::size_t last_seen = 0;
  for (std::size_t ue = 0; ue < users.size(); ++ue) {
    if (last_seen < num_usable && sees(users[ue], last_seen)) continue;
    std::size_t sat = 0;
    while (sat < num_usable && !sees(users[ue], sat)) ++sat;
    if (sat < num_usable) {
      last_seen = sat;
      continue;
    }
    const UncoveredUser gap = describe_gap(satellites, ue, users[ue], squared_sine_limit);
    if (!deepest || gap.best_elevation_deg < deepest->best_elevation_deg) deepest = gap;
  }
  return deepest;
}

std::vector<ServingSatellite> find_serving_satellites(const SatellitePositions& satellites,
                                                      std::span<const GroundUser> users,
                                                      double min_elevation_deg) {
  const double squared_sine_limit = signed_square_of_sine(min_elevation_deg);
  std::vector<ServingSatellite> serving;
  serving.reserve(users.size());
  for (const GroundUser& user : users) {
    serving.push_back(find_serving_satellite(satellites, user, squared_sine_limit));
  }
  return serving;
}

}  // namespace walkersim
