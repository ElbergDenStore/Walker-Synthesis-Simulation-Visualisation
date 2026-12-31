#pragma once

#include <cstdint>
#include <span>
#include <vector>

#include "physics/satellite_frame.hpp"

namespace walkersim {

/// Finds the beam whose centre is nearest to a direction, without comparing all of them.
class NearestBeam {
 public:
  /// The centres in (u, v), each [beam].
  NearestBeam(std::span<const double> u_center, std::span<const double> v_center);

  /// The nearest beam, however far away it is; of equally near ones, the first. Throws std::invalid_argument
  /// if the direction is not finite, which happens if a position, a time or an orbit is not.
  std::int32_t find(const Direction& direction) const;

 private:
  struct Center {
    double u;
    double v;
    std::int32_t beam;
  };

  std::vector<Center> centers_by_v_;  ///< by rising v
};

}  // namespace walkersim
