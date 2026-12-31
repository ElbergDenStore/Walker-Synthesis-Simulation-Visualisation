#pragma once

#include <cstdint>
#include <span>
#include <vector>

#include "physics/vectors.hpp"
#include "physics/visibility.hpp"

/// Optical links between satellites: which exist at one moment, and which satellites they connect.
///
/// The twin is src/walkersim/reference/backhaul.py.
namespace walkersim {

/// Two satellites, by their index from 0. A link carries traffic both ways, so the order means nothing.
struct SatellitePair {
  std::int32_t first;
  std::int32_t second;
};

/// When two satellites can link.
struct LinkLimits {
  double min_grazing_altitude_m;  ///< the lowest point of the line of sight over the WGS84 ellipsoid
  double max_range_m;
};

/// Whether the straight line between two satellites, in Earth-fixed positions, stays at or above the minimum
/// altitude and is not longer than the maximum range.
///
/// The places at altitude h over an ellipsoid with the semi-axes a and b are very nearly the ellipsoid with
/// the semi-axes a + h and b + h. Stretched along the Earth's axis by (a + h) / (b + h), that is a sphere of
/// radius a + h, and a straight line stays straight. So the line is high enough if its point nearest to the
/// Earth's centre is, after stretching, at least a + h away. The error is one-sided: a line that just passes
/// is at most h (1 - cos(0.1 degrees)) too low, which is 0.11 m for 80 km.
bool can_link(const Vector3& first_m, const Vector3& second_m, const LinkLimits& limits);

/// Those of the possible links that exist at one moment.
std::vector<SatellitePair> existing_links(const SatellitePositions& satellites,
                                          std::span<const SatellitePair> possible_links,
                                          const LinkLimits& limits);

/// The number of hops to a gateway of a satellite that no links connect to one.
constexpr std::int32_t NOT_CONNECTED = -1;

/// Over how many links each satellite reaches the nearest gateway: 0 for a gateway itself, NOT_CONNECTED if
/// there is no way of at most `max_num_hops` links. `is_gateway` is 1 or 0 for each satellite.
std::vector<std::int32_t> hops_to_gateway(std::span<const SatellitePair> links,
                                          std::span<const std::uint8_t> is_gateway,
                                          std::int32_t max_num_hops);

}  // namespace walkersim
