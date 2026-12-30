#include "propagation/kepler_cpu.hpp"

#include <cmath>

#include "propagation/position_array.hpp"

namespace walkersim {

KeplerCpu::KeplerCpu(const std::vector<CircularOrbit>& orbits, const EarthFrame& earth_frame)
    : earth_frame_(earth_frame) {
  for (const CircularOrbit& orbit : orbits) circles_.push_back(orbit_circle(orbit));
}

std::size_t KeplerCpu::num_satellites() const { return circles_.size(); }

KeplerCpu::OrbitCircle KeplerCpu::orbit_circle(const CircularOrbit& orbit) {
  const double r = orbit.radius_m;
  const double cos_node = std::cos(orbit.ascending_node_rad);
  const double sin_node = std::sin(orbit.ascending_node_rad);
  const double cos_inclination = std::cos(orbit.inclination_rad);
  const double sin_inclination = std::sin(orbit.inclination_rad);
  return {
      .to_ascending_node_m = {r * cos_node, r * sin_node, 0},
      .to_quarter_orbit_m = {-r * cos_inclination * sin_node, r * cos_inclination * cos_node,
                             r * sin_inclination},
      .start_angle_rad = orbit.argument_of_latitude_rad,
      .mean_motion_rad_s = mean_motion_rad_s(orbit),
  };
}

Vector3 KeplerCpu::position_on_circle(const OrbitCircle& circle, double seconds_since_epoch) {
  const double angle = circle.start_angle_rad + circle.mean_motion_rad_s * seconds_since_epoch;
  const double cosine = std::cos(angle);
  const double sine = std::sin(angle);
  const Vector3& node = circle.to_ascending_node_m;
  const Vector3& quarter = circle.to_quarter_orbit_m;
  return {
      cosine * node[0] + sine * quarter[0],
      cosine * node[1] + sine * quarter[1],
      cosine * node[2] + sine * quarter[2],
  };
}

void KeplerCpu::positions_inertial(std::span<const double> seconds_since_epoch,
                                   std::span<double> positions_m) const {
  check_position_array(positions_m, seconds_since_epoch.size(), num_satellites());
  std::size_t next = 0;
  for (const double seconds : seconds_since_epoch) {
    for (const OrbitCircle& circle : circles_) {
      for (const double coordinate_m : position_on_circle(circle, seconds)) {
        positions_m[next] = coordinate_m;
        ++next;
      }
    }
  }
}

void KeplerCpu::positions_ecef(std::span<const double> seconds_since_epoch,
                               std::span<double> positions_m) const {
  positions_inertial(seconds_since_epoch, positions_m);
  for (std::size_t time = 0; time < seconds_since_epoch.size(); ++time) {
    rotate_positions(positions_m, num_satellites(), time,
                     inertial_to_ecef(earth_frame_, seconds_since_epoch[time]));
  }
}

}  // namespace walkersim
