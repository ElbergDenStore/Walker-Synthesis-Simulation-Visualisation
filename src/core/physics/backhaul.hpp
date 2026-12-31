#pragma once

#include <cstdint>
#include <span>
#include <vector>

#include "physics/inter_satellite_links.hpp"
#include "physics/visibility.hpp"

/// Backhaul: how a satellite reaches the ground network, without which it cannot serve anybody.
///
/// A satellite that a ground station sees is a gateway. A satellite has backhaul if it is a gateway or if
/// inter-satellite links connect it to one. Without possible links, only gateways serve (a bent pipe).
namespace walkersim {

struct Backhaul {
  std::vector<GroundStation> stations;
  std::vector<SatellitePair> possible_links;  ///< which satellites may link, as far as the limits allow
  LinkLimits link_limits;
  std::int32_t max_num_hops;  ///< links between the serving satellite and the gateway
};

/// For each satellite at one moment: 1 if it has backhaul, else 0.
std::vector<std::uint8_t> satellites_with_backhaul(const SatellitePositions& satellites,
                                                   const Backhaul& backhaul);

}  // namespace walkersim
