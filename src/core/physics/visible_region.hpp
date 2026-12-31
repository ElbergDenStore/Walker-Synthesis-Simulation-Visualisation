#pragma once

#include <span>

#include "physics/visibility.hpp"

/// Where in space a satellite must be for at least one of a group of users to see it.
///
/// Users who stand close together see the same few satellites. All satellites that any of them can see are
/// above one plane, which cuts off the part of space over the group like the lid of a sphere. Whoever wants
/// to know what each user sees need only ask about the satellites above the plane. Some of those are visible
/// to no user of the group, but one below the plane never is visible to any.
namespace walkersim {

/// The points whose component along `up` is at least `height_m`, all in Earth-fixed coordinates.
struct SpaceAbovePlane {
  Vector3 up;       ///< unit vector from the Earth's centre
  double height_m;  ///< above the Earth's centre; negative if the plane passes on its other side
};

/// How far satellites are from the Earth's centre.
struct DistanceRange {
  double smallest_m;
  double largest_m;
};

/// The space in which satellites can be visible to these users, who stand on the ground.
///
/// It is a little too large on purpose. How much depends on the elevation limit: about 1 km at 20 degrees,
/// 100 m at 80 degrees, and only centimetres at 90 degrees. Rounding moves things by nanometres, so it cannot
/// put a visible satellite below the plane.
///
/// Users far apart have a large space: with users all over the Earth, everything is in it.
SpaceAbovePlane space_visible_from(std::span<const GroundUser> users, double min_elevation_deg,
                                   const DistanceRange& satellite_distance);

}  // namespace walkersim
