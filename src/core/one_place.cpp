#include "one_place.hpp"

#include "propagation/kepler_cpu.hpp"

namespace walkersim {

std::vector<double> best_elevations_deg(std::span<const CircularOrbit> orbits,
                                        std::span<const double> inclination_rad,
                                        const EarthFrame& earth_frame, const GroundUser& user,
                                        double seconds_since_epoch) {
  std::vector<CircularOrbit> tilted(orbits.begin(), orbits.end());
  std::vector<double> positions_m(3 * orbits.size());
  std::vector<double> x_m(orbits.size()), y_m(orbits.size()), z_m(orbits.size());
  std::vector<double> best_elevation_deg;
  for (const double inclination : inclination_rad) {
    for (CircularOrbit& orbit : tilted) orbit.inclination_rad = inclination;
    KeplerCpu(tilted, earth_frame).positions_ecef({&seconds_since_epoch, 1}, positions_m);
    for (std::size_t sat = 0; sat < orbits.size(); ++sat) {
      x_m[sat] = positions_m[3 * sat];
      y_m[sat] = positions_m[3 * sat + 1];
      z_m[sat] = positions_m[3 * sat + 2];
    }
    // If no satellite is usable, the user is uncovered for certain, and the record of that says how high the
    // highest one stands. It does not depend on the limit, the last argument.
    best_elevation_deg.push_back(find_deepest_gap({x_m, y_m, z_m}, {}, {&user, 1}, 0)->best_elevation_deg);
  }
  return best_elevation_deg;
}

}  // namespace walkersim
