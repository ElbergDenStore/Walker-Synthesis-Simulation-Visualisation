#include "machinery/nearest_beam.hpp"

#include <algorithm>
#include <cstddef>
#include <limits>
#include <stdexcept>

#include "physics/beam_gain.hpp"

namespace walkersim {

NearestBeam::NearestBeam(std::span<const double> u_center, std::span<const double> v_center) {
  for (std::size_t beam = 0; beam < u_center.size(); ++beam) {
    centers_by_v_.push_back({u_center[beam], v_center[beam], static_cast<std::int32_t>(beam)});
  }
  std::ranges::sort(centers_by_v_, {}, &Center::v);
}

/// Starts at the direction's own v in the sorted list and moves away from it on both sides, until the
/// difference in v alone is larger than the smallest distance found.
std::int32_t NearestBeam::find(const Direction& direction) const {
  std::int32_t nearest = NO_BEAM;
  double smallest_distance_squared = std::numeric_limits<double>::infinity();
  // Looks at one beam, and returns whether beams further away in v can still be nearer.
  const auto compare = [&](const Center& center) {
    const double du = direction.u - center.u;
    const double dv = direction.v - center.v;
    if (dv * dv > smallest_distance_squared) return false;
    const double distance_squared = du * du + dv * dv;
    const bool is_tie = distance_squared == smallest_distance_squared;
    if (distance_squared < smallest_distance_squared || (is_tie && center.beam < nearest)) {
      nearest = center.beam;
      smallest_distance_squared = distance_squared;
    }
    return true;
  };

  const auto first_above = std::ranges::lower_bound(centers_by_v_, direction.v, {}, &Center::v);
  std::size_t above = first_above - centers_by_v_.begin();
  std::size_t below = above;
  while (above < centers_by_v_.size() && compare(centers_by_v_[above])) ++above;
  while (below > 0 && compare(centers_by_v_[below - 1])) --below;
  if (nearest == NO_BEAM) throw std::invalid_argument("the direction to a user is not finite");
  return nearest;
}

}  // namespace walkersim
