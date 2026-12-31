#include "machinery/nearby_satellites.hpp"

namespace walkersim {

NearbySatellites::NearbySatellites(const UsableSatellites& usable, std::span<const GroundUser> users,
                                   double min_elevation_deg)
    : usable_(usable),
      space_(space_visible_from(users, min_elevation_deg, usable.distance_from_center)),
      step_(usable.steps.begin),
      x_m_(usable.num_sats),
      y_m_(usable.num_sats),
      z_m_(usable.num_sats),
      place_among_usable_(usable.num_sats) {}

SatellitePositions NearbySatellites::at(std::size_t step) {
  step_ = step;
  const SatellitePositions usable = usable_.at(step);
  std::size_t num_nearby = 0;
  for (std::size_t sat = 0; sat < usable.x_m.size(); ++sat) {
    const Vector3 position_m = {usable.x_m[sat], usable.y_m[sat], usable.z_m[sat]};
    // Each satellite is written to the next free place, which stays free if it is not nearby. That is faster
    // than a branch, which the processor would often guess wrong.
    x_m_[num_nearby] = position_m[0];
    y_m_[num_nearby] = position_m[1];
    z_m_[num_nearby] = position_m[2];
    place_among_usable_[num_nearby] = static_cast<std::int32_t>(sat);
    num_nearby += dot(position_m, space_.up) >= space_.height_m;
  }
  return {std::span(x_m_).first(num_nearby), std::span(y_m_).first(num_nearby),
          std::span(z_m_).first(num_nearby)};
}

std::int32_t NearbySatellites::number_of(std::int32_t place) const {
  return place == NO_SATELLITE ? NO_SATELLITE : usable_.number_at(step_, place_among_usable_[place]);
}

}  // namespace walkersim
