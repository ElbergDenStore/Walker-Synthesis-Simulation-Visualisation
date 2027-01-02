#pragma once

#include <cstddef>
#include <cstdint>
#include <span>
#include <vector>

#include "machinery/usable_satellites.hpp"
#include "physics/visible_region.hpp"

namespace walkersim {

/// Some of the usable satellites at one moment, in a list without the others.
///
/// So each has three numbers: its place in this list, with which a kernel names it; its place in the longer
/// list of the usable satellites; and its index in the constellation, with which results name it.
struct NearbyList {
  SatellitePositions positions;                      ///< each [place]
  std::span<const std::int32_t> place_among_usable;  ///< [place]
  SatelliteList usable;                              ///< the longer list

  /// From the first number to the third. NO_SATELLITE stays as it is. Only few satellites are ever asked for,
  /// so this is not worked out for the whole list, which would make counting a fifth slower.
  std::int32_t constellation_index_of(std::int32_t place) const;
};

/// The usable satellites that a group of users has a chance of seeing (physics/visible_region.hpp), listed
/// without the others. Asking only about these saves time and changes no result.
///
/// The lists are short if the users of the group stand close together.
class NearbySatellites {
 public:
  NearbySatellites(const UsableSatellites& usable, std::span<const GroundUser> users,
                   double min_elevation_deg);

  /// The list for a time step, counted from the start of the simulation. It is held in this object and lasts
  /// until the next call.
  NearbyList at(std::size_t step);

 private:
  const UsableSatellites& usable_;
  SpaceAbovePlane space_;

  /// The present list, each [place], with room for all satellites.
  std::vector<double> x_m_, y_m_, z_m_;
  std::vector<std::int32_t> place_among_usable_;
};

}  // namespace walkersim
