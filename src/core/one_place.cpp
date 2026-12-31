#include "one_place.hpp"

#include <algorithm>
#include <cmath>
#include <functional>

#include "physics/constants.hpp"
#include "propagation/kepler_cpu.hpp"

namespace walkersim {

namespace {

/// The elevation of the satellite of this rank, 1 for the highest, seen by the user. The sine is that of the
/// visibility rule in visibility.cpp. -90 if there are fewer satellites.
double elevation_of_rank_deg(std::span<const double> positions_m, const GroundUser& user, int rank) {
  std::vector<double> sines;
  sines.reserve(positions_m.size() / 3);
  for (std::size_t sat = 0; 3 * sat < positions_m.size(); ++sat) {
    const Vector3 sight_m =
        subtract({positions_m[3 * sat], positions_m[3 * sat + 1], positions_m[3 * sat + 2]}, user.position_m);
    const double sine = dot(sight_m, user.up) / std::sqrt(dot(sight_m, sight_m));
    sines.push_back(std::min(std::max(-1.0, sine), 1.0));  // rounding can take it a little beyond
  }
  if (sines.size() < static_cast<std::size_t>(rank)) return -90;
  // The highest ones to the front, in order. `rank` is small, so this is quicker than ordering them all.
  std::partial_sort(sines.begin(), sines.begin() + rank, sines.end(), std::greater<>());
  return std::asin(sines[rank - 1]) / RADIANS_PER_DEGREE;
}

}  // namespace

std::vector<double> best_elevations_deg(std::span<const CircularOrbit> orbits,
                                        std::span<const double> inclination_rad,
                                        const EarthFrame& earth_frame, const GroundUser& user,
                                        double seconds_since_epoch, int rank) {
  std::vector<CircularOrbit> tilted(orbits.begin(), orbits.end());
  std::vector<double> positions_m(3 * orbits.size());
  std::vector<double> best_elevation_deg;
  for (const double inclination : inclination_rad) {
    for (CircularOrbit& orbit : tilted) orbit.inclination_rad = inclination;
    KeplerCpu(tilted, earth_frame).positions_ecef({&seconds_since_epoch, 1}, positions_m);
    best_elevation_deg.push_back(elevation_of_rank_deg(positions_m, user, rank));
  }
  return best_elevation_deg;
}

}  // namespace walkersim
