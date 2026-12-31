#include "physics/inter_satellite_links.hpp"

#include <cstddef>

#include "physics/constants.hpp"

namespace walkersim {

namespace {

/// Squared distance from the Earth's centre to the nearest point of the line between two positions. That is
/// one of its ends, unless the line first comes closer to the centre and then moves away.
double squared_distance_from_centre(const Vector3& first, const Vector3& second) {
  const Vector3 along = subtract(second, first);
  if (dot(first, along) >= 0) return dot(first, first);
  if (dot(second, along) <= 0) return dot(second, second);
  const Vector3 perpendicular = cross(first, along);
  return dot(perpendicular, perpendicular) / dot(along, along);
}

Vector3 position_of(const SatellitePositions& satellites, std::int32_t sat) {
  return {satellites.x_m[sat], satellites.y_m[sat], satellites.z_m[sat]};
}

}  // namespace

bool can_link(const Vector3& first_m, const Vector3& second_m, const LinkLimits& limits) {
  const Vector3 along_m = subtract(second_m, first_m);
  if (dot(along_m, along_m) > limits.max_range_m * limits.max_range_m) return false;

  const double radius_m = EARTH_RADIUS_EQUATOR_m + limits.min_grazing_altitude_m;
  const double stretch = radius_m / (EARTH_RADIUS_POLE_m + limits.min_grazing_altitude_m);
  const Vector3 first_stretched_m = {first_m[0], first_m[1], stretch * first_m[2]};
  const Vector3 second_stretched_m = {second_m[0], second_m[1], stretch * second_m[2]};
  return squared_distance_from_centre(first_stretched_m, second_stretched_m) >= radius_m * radius_m;
}

std::vector<SatellitePair> existing_links(const SatellitePositions& satellites,
                                          std::span<const SatellitePair> possible_links,
                                          const LinkLimits& limits) {
  std::vector<SatellitePair> links;
  for (const SatellitePair& pair : possible_links) {
    if (can_link(position_of(satellites, pair.first), position_of(satellites, pair.second), limits)) {
      links.push_back(pair);
    }
  }
  return links;
}

std::vector<std::int32_t> hops_to_gateway(std::span<const SatellitePair> links,
                                          std::span<const std::uint8_t> is_gateway,
                                          std::int32_t max_num_hops) {
  std::vector<std::int32_t> num_hops;
  for (const std::uint8_t gateway : is_gateway) num_hops.push_back(gateway ? 0 : NOT_CONNECTED);

  // Each round takes the links that lead on from the satellites reached in the round before.
  bool reached_more = true;
  for (std::int32_t hops = 0; reached_more && hops < max_num_hops; ++hops) {
    reached_more = false;
    const auto go = [&](std::int32_t from, std::int32_t to) {
      if (num_hops[from] != hops || num_hops[to] != NOT_CONNECTED) return;
      num_hops[to] = hops + 1;
      reached_more = true;
    };
    for (const SatellitePair& link : links) {
      go(link.first, link.second);
      go(link.second, link.first);
    }
  }
  return num_hops;
}

}  // namespace walkersim
