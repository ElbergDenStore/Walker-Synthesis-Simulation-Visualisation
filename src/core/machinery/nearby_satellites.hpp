#pragma once

#include <cstdint>
#include <span>
#include <vector>

#include "machinery/usable_satellites.hpp"
#include "physics/visible_region.hpp"

namespace walkersim {

/// The usable satellites that a group of users has a chance of seeing (physics/visible_region.hpp), listed
/// without the others. Asking only about these saves time and changes no result.
///
/// The lists are short if the users of the group stand close together.
class NearbySatellites {
 public:
  NearbySatellites(const UsableSatellites& usable, std::span<const GroundUser> users,
                   double min_elevation_deg);

  /// Goes to a time step, counted from the start of the simulation, and returns its list. The list lasts
  /// until the next call.
  SatellitePositions at(std::size_t step);
  /// The index in the constellation of a satellite of the present list. NO_SATELLITE stays as it is.
  std::int32_t number_of(std::int32_t place) const;

 private:
  const UsableSatellites& usable_;
  SpaceAbovePlane space_;
  std::size_t step_;

  std::vector<double> x_m_, y_m_, z_m_;
  std::vector<std::int32_t> place_among_usable_;
};

}  // namespace walkersim
