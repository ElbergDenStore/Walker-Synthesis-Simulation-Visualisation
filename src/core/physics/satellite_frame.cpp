#include "physics/satellite_frame.hpp"

#include "physics/constants.hpp"

namespace walkersim {

SatelliteFrame satellite_frame(const Vector3& position_m, const Vector3& velocity_m_s) {
  // Seen from the stars, a point fixed to the Earth already moves with the Earth's rotation.
  const Vector3 earth_rotation_rad_s = {0, 0, EARTH_ROTATION_RATE_rad_s};
  const Vector3 inertial_velocity_m_s = add(velocity_m_s, cross(earth_rotation_rad_s, position_m));

  const Vector3 down = unit(scale(-1, position_m));
  const Vector3 across = unit(cross(down, inertial_velocity_m_s));
  return {
      .position_m = position_m,
      .along = cross(across, down),
      .across = across,
      .down = down,
  };
}

Direction direction_to(const SatelliteFrame& satellite, const Vector3& place_m) {
  const Vector3 towards_place = unit(subtract(place_m, satellite.position_m));
  return {.u = dot(towards_place, satellite.along), .v = dot(towards_place, satellite.across)};
}

}  // namespace walkersim
