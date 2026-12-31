#include "machinery/nearby_satellites.hpp"

namespace walkersim {

std::int32_t NearbyList::constellation_index_of(std::int32_t place) const {
  return place == NO_SATELLITE ? NO_SATELLITE : usable.constellation_index_of(place_among_usable[place]);
}

NearbySatellites::NearbySatellites(const UsableSatellites& usable, std::span<const GroundUser> users,
                                   double min_elevation_deg)
    : usable_(usable),
      space_(space_visible_from(users, min_elevation_deg, usable.distance_from_center)),
      x_m_(usable.num_sats),
      y_m_(usable.num_sats),
      z_m_(usable.num_sats),
      place_among_usable_(usable.num_sats) {}

NearbyList NearbySatellites::at(std::size_t step) {
  const SatelliteList usable = usable_.at(step);
  const SatellitePositions& positions = usable.positions;
  std::size_t num_nearby = 0;
  for (std::size_t i = 0; i < positions.x_m.size(); ++i) {
    const Vector3 position_m = {positions.x_m[i], positions.y_m[i], positions.z_m[i]};
    // Each satellite is written to the next free place, which stays free if it is not nearby. That is faster
    // than a branch, which the processor would often guess wrong.
    x_m_[num_nearby] = position_m[0];
    y_m_[num_nearby] = position_m[1];
    z_m_[num_nearby] = position_m[2];
    place_among_usable_[num_nearby] = static_cast<std::int32_t>(i);
    num_nearby += dot(position_m, space_.up) >= space_.height_m;
  }
  return {
      .positions = {std::span(x_m_).first(num_nearby), std::span(y_m_).first(num_nearby),
                    std::span(z_m_).first(num_nearby)},
      .place_among_usable = std::span(place_among_usable_).first(num_nearby),
      .usable = usable,
  };
}

}  // namespace walkersim
