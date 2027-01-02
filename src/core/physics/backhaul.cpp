#include "physics/backhaul.hpp"

namespace walkersim {

std::vector<std::uint8_t> satellites_with_backhaul(const SatellitePositions& satellites,
                                                   const Backhaul& backhaul) {
  const auto is_gateway = satellites_seen_by_stations(satellites, backhaul.stations);
  const auto links = existing_links(satellites, backhaul.possible_links, backhaul.link_limits);
  const auto num_hops = hops_to_gateway(links, is_gateway, backhaul.max_num_hops);

  std::vector<std::uint8_t> has_backhaul;
  for (const std::int32_t hops : num_hops) has_backhaul.push_back(hops != NOT_CONNECTED);
  return has_backhaul;
}

}  // namespace walkersim
